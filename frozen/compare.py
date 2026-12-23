"""Offline paired demonstration. Read outcomes only after making decisions."""

import argparse
from pathlib import Path

from evidencegate import read, verify
from evidencegate.collector import normalize
from evidencegate.pair import schema_check

HERE = Path(__file__).resolve().parent


def summarize(folder):
    plan = read(HERE / "examples/plan.json")
    raw = [read(folder / (key + ".json")) for key in "AB"]
    snapshots = list(map(normalize, raw))
    decisions = [verify(plan, snap) for snap in snapshots]
    schema, fields = schema_check(read(folder / "schema.json"))
    print(
        "case  baseline   incident   switch back   release   lock ms   prior decision"
    )
    for tag, r, e, v in zip("AB", raw, snapshots, decisions):
        actual = read(folder / (tag + "-outcome.json"))
        groups = [
            r["baseline"],
            r["during"],
            actual["after_switch"],
            actual["after_release"],
        ]

        def count(rows):
            return f"{sum(row[2] == 504 for row in rows)}/{len(rows)}"

        print(
            f"{tag:6}{count(groups[0]):11}{count(groups[1]):11}{count(groups[2]):14}"
            f"{count(groups[3]):10}{e['db_lock_ms']!s:10}{v['decision']}",
            *v["reasons"],
        )
    print("Swap DB lock measurement only (synthetic sensitivity test)")
    for tag, e, other in zip("AB", snapshots, reversed(snapshots)):
        print(
            tag, "=>", verify(plan, dict(e, db_lock_ms=other["db_lock_ms"]))["decision"]
        )
    outcome = read(folder / "schema-outcome.json")
    print("Writer check:", schema, fields, "observed SQLSTATE", outcome["sqlstate"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=HERE / "examples/pair")
    summarize(parser.parse_args().folder)
