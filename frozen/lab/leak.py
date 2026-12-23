"""EG-002. Shared checkout leak. Only the pool is reset when switching back."""

import contextlib
import queue
import sys
import threading
import time
from pathlib import Path
from pair import (
    ACTIVITY,
    SCHEMA,
    WORKLOAD,
    MANIFEST,
    Handler,
    Dependency,
    cluster,
    fetch,
    serve,
    write,
    previous,
    current,
)


def experiment(connect):
    with contextlib.ExitStack() as stack:

        def db(label):
            return stack.enter_context(connect(label))

        observer = db("observer")
        observer.execute("SET default_transaction_read_only=on")
        pool = queue.Queue()
        retained = []
        occupancy = []
        count = 0

        def reset():
            nonlocal count
            count = 0
            while retained:
                retained.pop().close()
            while not pool.empty():
                pool.get().close()
            for _ in range(10):
                pool.put(db("eg-worker"))

        reset()
        dep = stack.enter_context(serve(Dependency))
        origin = time.monotonic_ns()

        def now():
            return (time.monotonic_ns() - origin) // 1_000_000

        spans, waits, samples = [], [], []
        stopping = threading.Event()

        def observe():
            while not stopping.is_set():
                rows = observer.execute(ACTIVITY).fetchall()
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
                nonlocal count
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
                    time.sleep(0.23)
                    return self.reply(503)
                try:
                    handler(conn, key)
                    count += 1
                    if count % 18 == 0:
                        retained.append(conn)
                        conn = None
                    occupancy.append([now(), len(retained)])
                    self.reply(200)
                except psycopg.errors.LockNotAvailable:
                    self.reply(503)
                finally:
                    if conn is not None:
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
        thread = threading.Thread(target=observe)
        thread.start()
        try:
            route[0] = current
            deploy = now()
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
        raw["pool_held"] = occupancy.copy()
        route[0] = previous
        reset()
        immediate = phase()
        sustained = phase()
        return raw, dict(immediate=immediate, sustained=sustained)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir()
    with cluster() as connect, connect("setup") as admin:
        admin.execute(
            "CREATE TABLE orders(id integer PRIMARY KEY, total integer NOT NULL)"
        )
        admin.execute("INSERT INTO orders VALUES(1,100),(2,200)")
        raw, outcome = experiment(connect)
        write(out, "D.json", raw)
        write(out, "D-outcome.json", outcome)
        print(
            [
                sum(r[2] == 504 for r in rows)
                for rows in [raw["baseline"], raw["during"], *outcome.values()]
            ]
        )
