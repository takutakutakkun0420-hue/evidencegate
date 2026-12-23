"""Isolated process for a local PostgreSQL lab. Credentials travel on stdin."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import psycopg


@contextlib.contextmanager
def worker(connect, own_session):
    with connect("bootstrap") as seed:
        settings = {k:getattr(seed.info,k) for k in ("host","port","user","password","dbname")}
    with subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve())],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
            start_new_session=own_session) as child:
        try:
            print(json.dumps(settings), file=child.stdin, flush=True)
            if child.stdout.readline().strip()!="ready":
                raise RuntimeError("owner startup failed")
            yield child
        finally:
            stop(child)


def stop(child):
    if child.poll() is None:
        child.stdin.close()
        child.wait(timeout=10)
    if child.returncode:
        raise RuntimeError("worker failed")


def observe_process(observer, child, start_ms):
    import psutil
    links=psutil.Process(child.pid).net_connections(kind="tcp")
    ports=[s.laddr.port for s in links if s.status=="ESTABLISHED" and s.raddr.port==observer.info.port]
    if len(ports)!=1:
        raise RuntimeError("ambiguous socket owner")
    rows=observer.execute("SELECT pid,client_port FROM pg_stat_activity WHERE client_port=%s AND datname=current_database()",ports).fetchall()
    if len(rows)!=1:
        raise RuntimeError("ambiguous backend")
    return dict(**rows[0],process=child.pid,group=os.getpgid(child.pid),started_ms=start_ms)


if __name__=="__main__":
    settings=json.loads(sys.stdin.readline())
    with psycopg.connect(**settings,application_name="release-task") as conn:
        conn.execute("UPDATE orders SET total=total+1 WHERE id=1")
        print("ready",flush=True)
        sys.stdin.read()
        conn.rollback()
