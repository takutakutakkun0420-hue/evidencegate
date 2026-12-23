"""Local lab only. Always initializes a new temporary PostgreSQL cluster."""
import contextlib
import http.client
import json
import os
from pathlib import Path
import queue
import socket
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg
from psycopg.rows import dict_row

BIN = Path(os.environ["PGBIN"])
ACTIVITY = """
SELECT a.pid, a.state, a.wait_event_type, a.wait_event,
       pg_blocking_pids(a.pid) AS blocking_pids,
       (SELECT floor(extract(epoch FROM (clock_timestamp()-min(l.waitstart)))*1000)::int
          FROM pg_locks l WHERE l.pid=a.pid AND NOT l.granted) AS wait_ms
FROM pg_stat_activity a WHERE a.application_name='eg-worker' ORDER BY a.pid
"""
CATALOG = """SELECT table_name,column_name,data_type,is_nullable
 FROM information_schema.columns WHERE table_schema='public' AND table_name='orders'
 ORDER BY ordinal_position"""


@contextlib.contextmanager
def cluster():
    with tempfile.TemporaryDirectory(prefix="eg-", dir="/tmp") as tmp:
        data = tmp + "/data"
        def run(exe, *args):
            subprocess.run([BIN/exe, "-D", data, *args], check=True, stdout=sys.stderr)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        password = secrets.token_hex(24)
        pw = Path(tmp)/"pw"
        pw.write_text(password+"\n")
        run("initdb", "-U", "lab", "-A", "scram-sha-256", "--pwfile", str(pw), "--no-locale", "-E", "UTF8")
        pw.unlink()
        run("pg_ctl", "-o",
            f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories=''", "-w", "start")
        try:
            def connect(name):
                return psycopg.connect(host="127.0.0.1", port=port, password=password, dbname="postgres", user="lab",
                    application_name=name, autocommit=True, row_factory=dict_row,
                    options="-c statement_timeout=30000")
            yield connect
        finally:
            run("pg_ctl", "-m", "fast", "-w", "stop")


@contextlib.contextmanager
def serve(handler):
    class Server(ThreadingHTTPServer):
        daemon_threads = False
        request_queue_size = 64
    with Server(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def fetch(port, path, timeout=5):
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)) as c:
        c.request("GET", path)
        return c.getresponse().status


def capture():
    with cluster() as connect, contextlib.ExitStack() as stack:
        def db(name):
            return stack.enter_context(connect(name))
        batch, observer = db("eg-batch"), db("eg-observer")
        batch.execute("CREATE TABLE orders(id integer PRIMARY KEY, total integer NOT NULL)")
        batch.execute("INSERT INTO orders VALUES(1,100)")
        observer.execute("SET default_transaction_read_only=on")
        pool = queue.Queue()
        for _ in range(2):
            pool.put(db("eg-worker"))
        start = time.monotonic()
        waits = []
        def ms():
            return int((time.monotonic()-start)*1000)

        class Base(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, code):
                with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                    self.send_response(code)
                    self.send_header("Content-Length", "0")
                    self.end_headers()

        class API(Base):
            def do_GET(self):
                try:
                    conn = pool.get_nowait()
                except queue.Empty:
                    waits.append(ms())
                    try:
                        conn = pool.get(timeout=0.5)
                    except queue.Empty:
                        return self.reply(503)
                try:
                    conn.execute("SELECT id FROM orders WHERE id=1 FOR UPDATE").fetchone()
                    self.reply(200)
                finally:
                    pool.put(conn)

        api = stack.enter_context(serve(API))
        class Gateway(Base):
            def do_GET(self):
                try:
                    code = fetch(api, self.path, 0.12)
                except TimeoutError:
                    code = 504
                self.reply(code)

        gw = stack.enter_context(serve(Gateway))
        if fetch(gw, "/v41") != 200:
            raise RuntimeError("baseline failed")
        batch.execute("BEGIN")
        batch.execute("UPDATE orders SET total=total+1 WHERE id=1")
        with ThreadPoolExecutor(max_workers=10) as workers:
            try:
                parked = [workers.submit(fetch, api, "/v41", 25) for _ in range(2)]
                until = time.monotonic()+4
                while True:
                    rows = observer.execute(ACTIVITY).fetchall()
                    if len(rows)==2 and all(r["blocking_pids"] for r in rows):
                        break
                    if time.monotonic() > until:
                        raise RuntimeError("missing blocking chain")
                    time.sleep(0.02)
                warm = workers.submit(fetch, api, "/v41", 25)
                while not waits:
                    if time.monotonic() > until:
                        raise RuntimeError("missing pool wait")
                    time.sleep(0.01)
                time.sleep(1.1)
                # Route marker only. Both cohorts intentionally share identical code.
                deploy = ms()
                def sample(rev):
                    return dict(revision=rev, status=fetch(gw, "/"+rev), ms=ms())
                http = list(workers.map(sample, ["v42","v41"]*100))
                activity = observer.execute(ACTIVITY).fetchall()
                catalog = observer.execute(CATALOG).fetchall()
                end = ms()
            finally:
                batch.execute("ROLLBACK")
            if [p.result() for p in parked] != [200, 200] or warm.result() != 503:
                raise RuntimeError("inconsistent worker results")
        if fetch(gw, "/v41") != 200 or not all(r["status"]==504 for r in http):
            raise RuntimeError("expected timeouts followed by recovery")
        return dict(format="eg-lab-1", target=dict(service="checkout-api",current="v42",rollback_to="v41"),
            postgres=observer.execute("SHOW server_version").fetchone()["server_version"],
            previous_manifest=dict(revision="v41",columns=["orders.id","orders.total"]),
            first_new_ms=deploy, end_ms=end, http=http, pool_wait_ms=sorted(t for t in waits if t <= end),
            activity=activity, catalog=catalog, baseline_status=200, recovery_status=200)


if __name__ == "__main__":
    print(json.dumps(capture(), indent=2))
