"""Verify archived model turns and display descriptive counts."""

from collections import Counter
import json
from pilot import BASE, CASES
from pull import session
from evaluate import check


def tally(m):
    check()
    rows = [
        json.loads(x)
        for x in (BASE / "evaluation" / ("pull-" + m + ".jsonl"))
        .read_text()
        .splitlines()
    ]
    if Counter((r["case"], r["seed"]) for r in rows) != Counter(
        (k, s) for k in CASES for s in (121, 509, 821)
    ):
        raise ValueError("bad cohort")
    traces = {k: [] for k in CASES}
    for r in rows:
        turns = [t["content"] for t in r["history"] if t["role"] == "assistant"]
        it = iter(turns)
        if session(r["case"], lambda h, c: next(it)) != r["history"]:
            raise ValueError("transcript mismatch")
        traces[r["case"]].append("".join(turns))
    return traces


if __name__ == "__main__":
    for m in ("q", "s"):
        print(m, tally(m))
