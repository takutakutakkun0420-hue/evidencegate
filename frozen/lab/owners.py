"""Collect A, B, C and C-control under identical sequential HTTP loads."""

from pathlib import Path
import sys
from pair import cluster, current, experiment, regression, write


def main(folder):
    folder.mkdir()
    with cluster() as connect, connect("setup") as admin:
        admin.execute(
            "CREATE TABLE orders(id integer PRIMARY KEY, total integer NOT NULL)"
        )
        admin.execute("INSERT INTO orders VALUES(1,100),(2,200)")
        for label, mode in [
            ("C", "bound"),
            ("B", "external"),
            ("C2", "persistent"),
            ("A", "none"),
        ]:
            before, after = experiment(
                connect,
                regression if label == "A" else current,
                mode == "external",
                mode,
            )
            write(folder, label + ".json", before)
            write(folder, label + "-outcome.json", after)
            print(
                label,
                [
                    sum(s == 504 for _, _, s in rows)
                    for rows in (before["baseline"], before["during"], *after.values())
                ],
                flush=True,
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
