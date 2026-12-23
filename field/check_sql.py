"""Exercise kind lab SQL against the local, ephemeral native database."""

from pathlib import Path
import sys, json, ast
from kind_lab import SQL, HERE

sys.path.insert(0, str(HERE.parent / "frozen/lab"))
from run import cluster


def run():
    # Retrieve actual SQL literals to avoid maintaining a second copy.
    nodes = ast.walk(ast.parse((HERE / "kind_lab.py").read_text()))
    (query,) = [
        n.value
        for n in nodes
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and n.value.startswith("SELECT json_build_object('time'")
    ]
    with cluster() as connect, connect("eg-holder") as actor, connect("observer") as db:
        db.execute(SQL)
        actor.execute("BEGIN")
        actor.execute("UPDATE eg_probe SET n=n+1 WHERE id=1")

        def state():
            s = db.execute(query).fetchone()["json_build_object"]
            return dict(
                free=s["free"],
                idle_in_transaction=len(s["rows"] or []),
                connected=db.execute(
                    "select exists(select from pg_stat_activity where pid=%s) as alive",
                    (pid,),
                ).fetchone()["alive"],
            )

        pid = actor.info.backend_pid
        before = state()
        actor.execute("ROLLBACK")
        after = state()
        actor.close()
        import time

        for _ in range(100):
            end = state()
            if not end["connected"]:
                break
            time.sleep(0.01)
        if [list(x.values()) for x in [before, after, end]] != [
            [False, 1, True],
            [True, 0, True],
            [True, 0, False],
        ]:
            raise RuntimeError([before, after, end])
        print(
            json.dumps(
                dict(
                    server=db.info.server_version,
                    locked=before,
                    rollback=after,
                    closed=end,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    run()
