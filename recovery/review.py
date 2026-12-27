"""Offline decision support for one contested operation. Python 3.11+, stdlib."""
import argparse
import json
from pathlib import Path

MAX_MS = 86_400_000
PATHS = {"direct", "pgbouncer-session", "pgbouncer-transaction", "managed", "unknown"}
OUTCOMES = {"free", "blocked", "unknown"}


def require(ok):
    if not ok:
        raise ValueError("Invalid review input")


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def load(path):
    with path.open("rb") as f:
        raw = f.read(65537)
    require(len(raw) <= 65536)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def valid_ms(value):
    return type(value) is int and 0 <= value <= MAX_MS


def assess(case):
    """All times share one client clock. Successful samples never close an incident."""
    require(type(case) is dict and set(case) == {
        "path", "rollout_ms", "old_pod_gone_ms", "probes"
    })
    path = case["path"]
    require(type(path) is str and path in PATHS)
    rollout, gone = case["rollout_ms"], case["old_pod_gone_ms"]
    require(valid_ms(rollout) and (gone is None or valid_ms(gone)))
    probes = case["probes"]
    require(type(probes) is list and len(probes) <= 512)
    first_free = None
    overlap = None
    possible_reblock = False
    spans_exit = False
    last_block = None
    after_gone = False
    previous = -1
    seen_free = False
    relapse = False
    uncertain = False
    last = None
    for row in probes:
        require(type(row) is list and len(row) == 3)
        start, end, result = row
        require(valid_ms(start) and valid_ms(end) and previous <= start <= end)
        require(type(result) is str and result in OUTCOMES)
        previous = end
        if end <= rollout:
            continue
        if result == "free" and first_free is None:
            first_free = [start - rollout, end - rollout]
        if result == "blocked" and gone is not None and start > gone:
            after_gone = True
        if result == "blocked" and gone is not None and start <= gone < end:
            spans_exit = True
        if start <= rollout:
            overlap = result
            continue  # Clock ties and overlapping intervals cannot establish order.
        last = result
        if result == "blocked":
            last_block = start - rollout
            relapse |= seen_free
            possible_reblock |= overlap == "free" and not seen_free
        seen_free |= result == "free"
        uncertain |= result == "unknown"

    if last == "blocked":
        decision = "BLOCKED_AT_LAST_SAMPLE"
    elif last is None or last == "unknown":
        decision = "INSUFFICIENT"
    elif relapse or uncertain or possible_reblock:
        decision = "RECHECK"
    else:
        decision = "ROW_FREE_AT_LAST_SAMPLE"
    return {
        "boundary_observation": overlap,
        "possible_reblock": possible_reblock,
        "block_overlaps_exit": spans_exit,
        "path": path,
        "decision": decision,
        "first_free_window_ms": first_free,
        "last_post_rollout_blocked_start_ms": last_block,
        "blocked_after_observed_pod_exit": after_gone,
        "post_rollout_reblocked": relapse,
        "unknown_post_rollout_probe": uncertain,
        "owner": "UNVERIFIED",
        "business_recovery": "UNVERIFIED",
    }


def render(result, label):
    first = result["first_free_window_ms"]
    window = "unobserved" if first is None else f"[{first[0]:+}, {first[1]:+}] ms"
    lines = [
        f"## {label} · {result['path']}",
        "",
        f"**{result['decision']}** · Workload owner and business recovery remain unverified.",
        "",
        f"- First free probe window ending after rollout acknowledgement: {window}.",
    ]
    if first and first[0] <= 0 <= first[1]:
        lines.append("- That probe overlaps acknowledgement. Event order is unresolved.")
    if result["boundary_observation"] in ("blocked", "unknown"):
        lines.append(f"- Boundary probe returned {result['boundary_observation']}. "
                     "Its timing cannot establish the state after acknowledgement.")
    if result["possible_reblock"]:
        lines.append("- A blocked sample followed a boundary success. Post-rollout recurrence is possible, unconfirmed.")
    if result["block_overlaps_exit"]:
        lines.append("- A blocked sample crossed the pod absence timestamp. The order is unresolved.")
    blocked = result["last_post_rollout_blocked_start_ms"]
    if blocked is not None:
        lines.append(f"- Last observed post-rollout blocked probe began at +{blocked:,} ms.")
    if result["blocked_after_observed_pod_exit"]:
        lines.append("- A blocked probe began after the old pod was observed gone. "
                     "Check independent workers and new transactions before repeating rollback.")
    if result["post_rollout_reblocked"]:
        lines.append("- Blocking recurred after a free probe. Check for a new holder.")
    if result["unknown_post_rollout_probe"]:
        lines.append("- Missing or inconclusive probe. Retain the gap in the incident record.")
    if result["path"] != "direct":
        lines.append("- Peer IP cannot establish pod identity on this path. "
                     "Correlate a transaction interval with pool and workload evidence locally.")
    lines.append("- Next: " + {
        "BLOCKED_AT_LAST_SAMPLE": "DB owner checks the wait chain during contention.",
        "INSUFFICIENT": "SRE obtains a fresh, strictly post-rollout sample.",
        "RECHECK": "SRE repeats the check over an agreed observation window.",
        "ROW_FREE_AT_LAST_SAMPLE": "Application owner verifies the affected operation and its persisted outcome.",
    }[result["decision"]])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        reports = [assess(load(p)) for p in (args.before, args.after) if p]
    except (OSError, ValueError, RecursionError):
        parser.error("Cannot read review. Check the allowlisted fields, size and probe order.")
    print("# Recovery review\n")
    print(render(reports[0], "Before" if args.after else "Observation"))
    if args.after:
        print("\n" + render(reports[1], "After"))
        print("\nCompare only matching operations, load and sampling schedules. "
              "A missing blocked sample is not a zero-duration outage.")
    print("\nTimes bound individual observations. No continuous duration, root cause or release approval is inferred.")


if __name__ == "__main__":
    main()
