"""One offline entry point, no external calls."""

import sys

if sys.version_info < (3, 11):
    raise SystemExit(
        "EvidenceGate requires Python 3.11+ to replay fractional timestamps. "
        f"Found {sys.version.split()[0]} at {sys.executable}. "
        "Select Python 3.12 and retry."
    )


from pathlib import Path
import hashlib, json, statistics, subprocess

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "frozen"))
from tally import tally
from evaluate import check
from evidencegate import read

MODES = ["close", "ignore", "job", "retain"]
NAMES = [
    "Graceful exit",
    "Ignored signal",
    "Independent job",
    "Transaction rollback only",
]


def observe(data):
    rows = {}
    for record in data:
        k = (record["mode"], record["trial"])
        if k in rows:
            raise ValueError("duplicate run")
        series = record["samples"]
        previous = 0
        for a, b, alive, free in series:
            if (
                not previous <= a <= b < 15000
                or type(alive) != bool
                or type(free) != bool
            ):
                raise ValueError("sample")
            previous = b
        if not series:
            raise ValueError("missing samples")
        free = next((r[1] for r in series if r[3]), None)
        gone = next((r[1] for r in series if not r[2]), None)
        rows[k] = [free, gone, previous, record["kill_ms"]]
    if set(rows) != {(m, n) for m in MODES for n in (1, 2, 3)}:
        raise ValueError("incomplete series")
    return [[rows[m, n] for n in (1, 2, 3)] for m in MODES]


def data():
    check()
    return observe(
        map(json.loads, (ROOT / "records/local.jsonl").read_text().splitlines())
    )


def render():
    series = data()
    table = ""
    for name, runs in zip(NAMES, series):

        def value(pos):
            xs = [r[pos] for r in runs if r[pos] != None]
            if len(xs) != 3:
                return "Not seen" if not xs else "Partial"
            return f"{statistics.median(xs):,.1f} ms"

        table += f"<tr><th>{name}</th><td>{value(0)}</td><td>{value(1)}</td></tr>"
    page = (ROOT / "field/template.html").read_text()
    q = sum(tally("q").values(), [])
    s = sum(tally("s").values(), [])
    return (
        page.replace("@@TABLE@@", table)
        .replace("@@DATA@@", json.dumps(series))
        .replace("@@X@@", str(sum(p.endswith("X") and "S" not in p for p in q)))
        .replace("@@R@@", str(s.count("R")))
    )


def main():
    for p, h in read(ROOT / "checksums.json").items():
        if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != h:
            raise ValueError("changed file " + p)
    if render() != (ROOT / "EvidenceGate-Field.html").read_text():
        raise ValueError("HTML mismatch")
    for name, rs in zip(NAMES, data()):
        print(
            name,
            "first successful probe / backend absent (ms)",
            [r[:2] for r in rs],
            flush=True,
        )
    for cwd, folder in [(ROOT / "frozen", "tests"), (ROOT, "checks")]:
        subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", folder],
            cwd=cwd,
            check=True,
        )
    print("Offline replay passed. No live cluster or hosted model was used.")


if __name__ == "__main__":
    main()
