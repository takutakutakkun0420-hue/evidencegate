"""Only signals a child spawned by this experiment."""

import os, sys, json, subprocess, time, selectors
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "frozen/lab"))
import psycopg
from run import cluster

GRACE = 3


def probe(db, pid):
    alive = db.execute(
        "SELECT EXISTS (SELECT FROM pg_stat_activity WHERE pid=%s) AS alive", (pid,)
    ).fetchone()["alive"]
    try:
        if not db.execute(
            "SELECT id FROM eg_probe WHERE id=1 FOR UPDATE NOWAIT"
        ).fetchone():
            raise RuntimeError("missing row")
        return alive, True
    except psycopg.errors.LockNotAvailable:
        return alive, False


def trial(db, mode):
    with subprocess.Popen(
        [sys.executable, "-B", str(HERE / "holder.py"), mode],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=dict(os.environ, LAB_PIPE="1"),
        start_new_session=mode == "job",
    ) as p:
        try:
            print(
                json.dumps(
                    {
                        k: getattr(db.info, k)
                        for k in ("host", "port", "user", "password", "dbname")
                    }
                ),
                file=p.stdin,
                flush=True,
            )
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout, selectors.EVENT_READ)
                if not sel.select(15):
                    raise TimeoutError("startup")
            pid = int(p.stdout.readline())
            if probe(db, pid) != (True, False):
                raise RuntimeError("missing locked baseline")
            start = time.monotonic_ns()

            def ms():
                return round((time.monotonic_ns() - start) / 1e6, 3)

            if mode != "job":
                p.terminate()
            events = []
            kill = None
            while True:
                if (
                    mode == "ignore"
                    and ms() >= GRACE * 1000
                    and kill is None
                    and p.poll() is None
                ):
                    kill = ms()
                    p.kill()
                t = ms()
                alive, free = probe(db, pid)
                events.append([t, ms(), alive, free])
                if (not alive and free) or (
                    mode in ("job", "retain") and ms() >= GRACE * 1000
                ):
                    break
                if ms() > GRACE * 1000 + 5000:
                    raise TimeoutError("probe")
                time.sleep(0.02)
            return dict(mode=mode, kill_ms=kill, samples=events)
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)


def main(out):
    with open(out, "x") as f, cluster() as conn, conn("probe") as db:
        db.execute("CREATE TABLE eg_probe(id int PRIMARY KEY,n int)")
        db.execute("INSERT INTO eg_probe VALUES(1,0)")
        version = db.execute("SHOW server_version").fetchone()["server_version"]
        for i in range(3):
            modes = ["close", "ignore", "job", "retain"]
            for m in modes[i:] + modes[:i]:
                result = trial(db, m)
                print(
                    json.dumps(dict(result, trial=i + 1, postgres=version)),
                    file=f,
                    flush=True,
                )


if __name__ == "__main__":
    main(sys.argv[1])
