"""Offline, local development study. Separate agent inputs and scoring."""

import argparse
import json
from pathlib import Path
from evidencegate import read, verify
from evidencegate.collector import review_capture

HERE = Path(__file__).resolve().parent
CASES = ("A", "B", "C", "C2", "D")


def path(base, key):
    return base / ("leak" if key == "D" else "owners") / (key + ".json")


def probe(raw, query):
    """Allowlisted projections. Keep labels, paths, raw lengths and outcomes out."""
    from evidencegate.collector import normalize
    from evidencegate.context import pool_trend, ownership

    e = normalize(raw)
    if query == "alert":
        return {
            k: e[k]
            for k in ("new_requests", "new_5xx_bps", "old_requests", "old_5xx_bps")
        }
    if query == "db":
        return {"peak_ms": e["db_lock_ms"], "root_session": ownership(raw)}
    if query == "pool":
        return {"trend": pool_trend(raw)}
    if query == "dependency":
        return {"p99_ms": e["external_p99_ms"]}
    raise ValueError("unknown probe")


def run(base):
    plan = read(base / "plan.json")
    records = []
    for key in CASES:
        raw = read(path(base, key))
        snap, v = review_capture(plan, raw)
        old = verify(plan, snap)
        records.append(
            dict(
                case=key,
                baseline=old["decision"],
                gate=v["decision"],
                owner=v["lock_owner_policy"],
                peak=snap["db_lock_ms"],
                reason=v["reasons"],
                stages=[raw["baseline"], raw["during"]],
            )
        )
    for row in records:
        key = row["case"]
        post = read(
            path(base, key + "-outcome") if key != "D" else base / "leak/D-outcome.json"
        )
        keys = (
            ("immediate", "sustained")
            if key == "D"
            else ("after_switch", "after_release")
        )
        stages = row.pop("stages") + [post[k] for k in keys]
        if any(
            len(stage) != 100 or any(r[2] not in (200, 504) for r in stage)
            for stage in stages
        ):
            raise ValueError("unexpected lab status or sample size")
        row["timeouts"] = [sum(r[2] == 504 for r in stage) for stage in stages]
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=HERE / "examples")
    parser.add_argument("--html", type=Path)
    parser.add_argument("--case", choices=CASES)
    parser.add_argument(
        "--query", choices=["alert", "db", "pool", "dependency"], default="alert"
    )
    args = parser.parse_args()
    if args.case:
        print(
            json.dumps(
                probe(read(path(args.base, args.case)), args.query), sort_keys=True
            )
        )
    else:
        records = run(args.base)
        for r in records:
            print(
                r["case"], r["timeouts"], r["baseline"], "->", r["gate"], *r["reason"]
            )
        if args.html:
            from report import render

            with args.html.open("x", encoding="utf-8") as f:
                f.write(render(records))
