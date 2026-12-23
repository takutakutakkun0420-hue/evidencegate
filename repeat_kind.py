"""Collect two fresh clusters without changing the archived first trial."""

import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys

if sys.version_info < (3, 11):
    raise SystemExit(
        "EvidenceGate requires Python 3.11+ to replay fractional timestamps. "
        f"Found {sys.version.split()[0]} at {sys.executable}. "
        "Select Python 3.12 and retry."
    )


from field.kind_lab import resolve

ROOT = Path(__file__).resolve().parent
FIRST = ROOT / "records/kind-live"
MODES = ("close", "ignore", "job")


def read(p):
    return json.loads(p.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def versions(folder):
    v = read(folder / "version.json")
    a, b = (v[k] for k in ("clientVersion", "serverVersion"))
    return dict(
        client=a["gitVersion"],
        server=b["gitVersion"],
        supported_skew=a["major"] == b["major"]
        and abs(int(a["minor"].rstrip("+")) - int(b["minor"].rstrip("+"))) <= 1,
    )


def summarize(d, mode):
    require(
        d["mode"] == mode and d["complete"] is True and d["baseline_free"] is False,
        "Incomplete trial",
    )
    owner = resolve(d["snapshot"])
    require(owner == d["ownership"], "Attribution replay mismatch")
    undo, status = d["undo_return_ms"], d["rollout_status_ms"]
    require(
        type(undo) is int and type(status) is int and 0 <= undo <= status,
        "Invalid rollout times",
    )
    end = -1
    blocked = free = gone = None
    later_blocked = False
    for a, b, alive, available, c, state in d["samples"]:
        require(
            all(type(t) is int for t in (a, b, c)) and 0 <= a <= b <= c and end <= a,
            "Invalid probe order",
        )
        require(
            type(available) is bool
            and type(alive) is bool
            and state in ("present", "terminating", "gone"),
            "Invalid probe fields",
        )
        end = c
        if available and free is None:
            free = [a, b]
        elif not available:
            if free is None:
                blocked = [a, b]
            else:
                later_blocked = True
        if gone is None and state == "gone":
            gone = c
    require(end >= 0, "Empty trial")
    result = dict(
        owner=owner["attribution"],
        undo_ms=undo,
        status_ms=status,
        last_blocked_before_free_ms=blocked,
        first_free_ms=free,
        first_gone_return_ms=gone,
        free_return_minus_status_ms=None if free is None else free[1] - status,
        blocked_again=later_blocked,
        probe_count=len(d["samples"]),
    )
    if mode == "job":
        require(d["cleanup_start_ms"] >= end, "Invalid cleanup order")
        result.update(
            cleanup_start_ms=d["cleanup_start_ms"], cleanup_probe=d["cleanup_probe"]
        )
    return result


def trial(folder):
    files = [folder / (n + ".json") for n in (*MODES, "version")]
    return dict(
        versions=versions(folder),
        capture_ids={
            m: hashlib.sha256(
                json.dumps(
                    read(folder / (m + ".json"))["snapshot"], sort_keys=True
                ).encode()
            ).hexdigest()
            for m in MODES
        },
        sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        modes={m: summarize(read(folder / (m + ".json")), m) for m in MODES},
    )


def report(runs):
    require(
        len(runs) == 3
        and all(len({r["capture_ids"][m] for r in runs}) == 3 for m in MODES),
        "Need three distinct captures",
    )
    stats = {}
    for m in MODES:
        gaps = [r["modes"][m]["free_return_minus_status_ms"] for r in runs]
        stats[m] = dict(
            observed=sum(x is not None for x in gaps),
            total=len(gaps),
            median_gap_ms=statistics.median(gaps) if None not in gaps else None,
        )
    return dict(
        note="Descriptive only. Mixed clients possible. Missing observations excluded from timing claims. Check individual trials.",
        runs=runs,
        first_free_return_minus_status=stats,
    )


def main(out):
    require(
        out.resolve().parent.parent == ROOT
        and out.parent.name.startswith("field-run.")
        and out.name == "captures"
        and not out.is_symlink()
        and not out.parent.is_symlink()
        and out.is_dir()
        and not any(out.iterdir()),
        "Use bash run-lab.command --repeat-kind",
    )
    initial = trial(FIRST)
    original = ROOT.parent / "EvidenceGate-Review/field-run.yU6kmPkV/kind"
    comparison = "Original not found. Using transcript."
    if original.is_dir():
        orig = trial(original)
        require(
            all(read(original / f) == read(FIRST / f) for f in initial["sha256"]),
            "Original differs from transcript. Preserve both for inspection.",
        )
        comparison = (
            "Byte-identical"
            if orig["sha256"] == initial["sha256"]
            else "JSON values match, bytes differ"
        )
    print(comparison, flush=True)
    runs = [initial]
    for i in (2, 3):
        folder = out / f"trial-{i}"
        subprocess.run(
            [
                sys.executable,
                "-B",
                "field/kind_lab.py",
                "--create-disposable-kind",
                str(folder),
            ],
            cwd=ROOT,
            check=True,
        )
        row = trial(folder)
        print("Trial", i, row["versions"], flush=True)
        runs.append(row)
    summary = report(runs)
    summary["original_check"] = comparison
    path = out / "summary.json"
    path.write_text(json.dumps(summary, indent=2) + "\n")
    print(summary["first_free_return_minus_status"])
    print("Summary:", path)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
