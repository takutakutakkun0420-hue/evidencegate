"""Matched HTTP workloads, real row contention, two lab-only rollback interventions."""

import contextlib
import json
import queue
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import psycopg
from run import ACTIVITY, CATALOG, cluster, fetch, serve

WORKLOAD = [2, 2, 2, 2, 1] * 20
MANIFEST = {"revision": "v41", "columns": ["orders.id", "orders.total"]}
SCHEMA = CATALOG.replace(
    "data_type,is_nullable",
    "data_type,is_nullable,column_default,is_identity,is_generated",
)


def previous(conn, key):
    return conn.execute(
        "SELECT total FROM orders WHERE id=%s FOR UPDATE", (key,)
    ).fetchone()


def current(conn, key):
    return conn.execute(
        "SELECT id,total FROM orders WHERE id=%s FOR UPDATE", (key,)
    ).fetchone()


def regression(conn, key):
    data = current(conn, key)
    if data["id"] == 1:
        time.sleep(0.8)  # synthetic application stall, after the DB statement commits
    return data


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status):
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()


class Dependency(Handler):
    def do_GET(self):
        self.reply(200)


GRAPH = ACTIVITY.replace("SELECT a.pid", "SELECT a.application_name, a.pid").replace(
    "a.application_name='eg-worker'",
    "a.application_name IN ('eg-worker','batch','release-task')",
)


def experiment(connect, new_handler, hold_lock, owner_mode=None):
    with contextlib.ExitStack() as stack:

        def db(label):
            return stack.enter_context(connect(label))

        batch, observer = db("batch"), db("observer")
        observer.execute("SET default_transaction_read_only=on")
        pool = queue.Queue()
        for _ in range(10):
            conn = db("eg-worker")
            conn.execute("SET lock_timeout='900ms'")
            pool.put(conn)
        dep = stack.enter_context(serve(Dependency))
        origin = time.monotonic_ns()

        def now():
            return (time.monotonic_ns() - origin) // 1_000_000

        spans, waits, samples = [], [], []
        stopping = threading.Event()

        def observe():
            while not stopping.is_set():
                rows = observer.execute(GRAPH if owner_mode else ACTIVITY).fetchall()
                samples.append(
                    {
                        "ms": now(),
                        "rows": [r for r in rows if r["state"] != "idle"],
                        "workers": sum(
                            r.get("application_name", "eg-worker") == "eg-worker"
                            for r in rows
                        ),
                    }
                )
                stopping.wait(0.08)

        class API(Handler):
            def do_GET(self):
                handler = route[0]
                key = int(self.path[1:])
                started = now()
                if fetch(dep, "/") != 200:
                    return self.reply(502)
                spans.append(now() - started)
                try:
                    conn = pool.get_nowait()
                except queue.Empty:
                    waits.append(now())
                    return self.reply(503)
                try:
                    handler(conn, key)
                    self.reply(200)
                except psycopg.errors.LockNotAvailable:
                    self.reply(503)
                finally:
                    pool.put(conn)

        api = stack.enter_context(serve(API))

        class Gateway(Handler):
            def do_GET(self):
                try:
                    self.reply(fetch(api, self.path, 0.15))
                except TimeoutError:
                    self.reply(504)

        gateway = stack.enter_context(serve(Gateway))
        route = [previous]

        def phase():
            events = []
            for key in WORKLOAD:
                status = fetch(gateway, "/" + str(key))
                events.append([key, now(), status])
            return events

        baseline = phase()
        spans.clear()
        waits.clear()
        if hold_lock:
            batch.execute("BEGIN")
            batch.execute("UPDATE orders SET total=total+1 WHERE id=1")
        managed = owner_mode in ("local","separate")
        if managed:
            import os
            from process_owner import observe_process, stop, worker
        thread = threading.Thread(target=observe)
        thread.start()
        try:
            route[0] = new_handler
            deploy = now()
            sessions = []
            if owner_mode:
                sessions.append(
                    dict(
                        pid=batch.info.backend_pid,
                        scope="external",
                        revision=None,
                        started_ms=0,
                        closes_on_switch=False,
                    )
                )
            if owner_mode in ("bound", "persistent"):
                # A new revision's startup job keeps the hot row locked.
                task = db("release-task")
                sessions.append(
                    dict(
                        pid=task.info.backend_pid,
                        scope="release",
                        revision="v42",
                        started_ms=now(),
                        closes_on_switch=owner_mode == "bound",
                    )
                )
                task.execute("BEGIN")
                task.execute("UPDATE orders SET total=total+1 WHERE id=1")
            if managed:
                created = now()
                child = stack.enter_context(worker(connect,owner_mode=="separate"))
                binding = observe_process(observer, child, created)
            during = phase()
            end = now()
        finally:
            stopping.set()
            thread.join()
        raw = {
            "format": "pair-1",
            "target": {
                "service": "checkout-api",
                "current": "v42",
                "rollback_to": "v41",
            },
            "previous_manifest": MANIFEST,
            "catalog": observer.execute(SCHEMA).fetchall(),
            "deploy_ms": deploy,
            "end_ms": end,
            "baseline": baseline,
            "during": during,
            "pool_events_ms": list(waits),
            "dependency_ms": list(spans),
            "samples": [s for s in samples if deploy <= s["ms"] <= end],
        }
        if managed:
            raw["local_process"] = {"target_group":os.getpgrp(),"binding":binding}
        elif owner_mode:
            raw["session_registry"] = sessions
        # The outcome never goes into the verifier input.
        route[0] = previous
        if owner_mode == "bound":
            task.close()  # switch drains this revision's dedicated session
        if managed and os.getpgid(child.pid) == os.getpgrp():
            stop(child)
        after = phase()
        if managed:
            stop(child)
        if owner_mode == "persistent":
            task.close()
        if hold_lock:
            batch.execute("ROLLBACK")
        released = phase()
        return raw, {"after_switch": after, "after_release": released}


def write(out, name, data):
    with (out / name).open("x") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main(out):
    out.mkdir()
    with cluster() as connect, connect("setup") as admin:
        admin.execute(
            "CREATE TABLE orders(id integer PRIMARY KEY, total integer NOT NULL)"
        )
        admin.execute("INSERT INTO orders VALUES(1,100),(2,200)")
        for tag, handler, lock in [("A", regression, False), ("B", current, True)]:
            raw, outcome = experiment(connect, handler, lock)
            write(out, tag + ".json", raw)
            write(out, tag + "-outcome.json", outcome)
            print(
                tag,
                [
                    sum(r[2] == 504 for r in rows)
                    for rows in [raw["baseline"], raw["during"], *outcome.values()]
                ],
                flush=True,
            )
        admin.execute("ALTER TABLE orders ADD COLUMN tier text")
        admin.execute("UPDATE orders SET tier='standard'")
        admin.execute("ALTER TABLE orders ALTER COLUMN tier SET NOT NULL")
        schema = admin.execute(SCHEMA).fetchall()
        try:
            admin.execute("INSERT INTO orders(id,total) VALUES(3,300)")
        except psycopg.errors.NotNullViolation as err:
            write(
                out, "schema.json", {"catalog": schema, "previous_manifest": MANIFEST}
            )
            write(
                out,
                "schema-outcome.json",
                {"sqlstate": err.sqlstate, "column": err.diag.column_name},
            )
        else:
            raise RuntimeError("expected old insert to fail")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
