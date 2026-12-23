"""Lab fixture. Only holds a row in the throwaway database."""

import json, os, signal, sys, time
import psycopg


def main():
    mode = sys.argv[1]
    if mode == "idle":
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        while True:
            signal.pause()
    settings = json.loads(sys.stdin.readline()) if os.getenv("LAB_PIPE") else {}
    with psycopg.connect(**settings, application_name="eg-holder") as c:
        c.execute("UPDATE eg_probe SET n=n+1 WHERE id=1")

        def finish(*_):
            if mode == "ignore":
                return
            c.rollback()
            if mode != "retain":
                sys.exit(0)

        signal.signal(signal.SIGTERM, finish)
        print(c.info.backend_pid, flush=True)
        while True:
            signal.pause()


if __name__ == "__main__":
    main()
