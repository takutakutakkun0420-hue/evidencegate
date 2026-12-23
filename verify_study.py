"""Verify all twelve capture files and rebuild the three-trial study."""

import sys

if sys.version_info < (3, 11):
    raise SystemExit(
        "EvidenceGate requires Python 3.11+ to replay fractional timestamps. "
        f"Found {sys.version.split()[0]} at {sys.executable}. "
        "Select Python 3.12 and retry."
    )

from pathlib import Path
from repeat_kind import FIRST, ROOT, read, require, trial, report, MODES


def verify(directory=None):
    summary = read(ROOT / "records/summary.json")
    rows = summary["runs"]
    parent = FIRST if directory is None else directory
    rebuilt = [trial(FIRST)] + [trial(parent / f"trial-{i}") for i in (2, 3)]
    for i, (actual, expected) in enumerate(zip(rebuilt, rows, strict=True), 1):
        require(actual["sha256"] == expected["sha256"], f"Trial {i} file hash mismatch")
        require(actual == expected, f"Trial {i} capture mismatch")
    require(
        report(rebuilt)["first_free_return_minus_status"]
        == summary["first_free_return_minus_status"],
        "Median mismatch",
    )
    rows = rebuilt
    for mode in MODES:
        gaps = []
        for r in rows:
            m = r["modes"][mode]
            free = m["first_free_ms"]
            gap = None if free is None else free[1] - m["status_ms"]
            require(gap == m["free_return_minus_status_ms"], "Inconsistent timing")
            gaps.append(gap)
        print(mode, "response gaps (ms)", gaps)
    print("Verified 12 files, 9 scenarios and 3 trial summaries.")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("Expected optional parent of trial-2 and trial-3")
    verify(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
