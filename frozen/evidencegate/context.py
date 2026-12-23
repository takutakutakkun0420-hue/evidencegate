"""Derive advisory findings from the lab observer, never from a proposal."""


def roots(rows, pid):
    """Fail closed on missing links, cycles and inconsistent waits."""
    pending = [pid]
    visited = set()
    terminal = set()
    while pending:
        node = pending.pop()
        if node in visited:
            continue
        visited.add(node)
        row = rows.get(node)
        if row is None:
            return None
        parents = row["blocking_pids"]
        if not isinstance(parents, list) or any(type(p) is not int for p in parents):
            return None
        if parents:
            if row["wait_event_type"] != "Lock":
                return None
            pending.extend(parents)
        elif row["wait_event_type"] == "Lock":
            return None
        else:
            terminal.add(node)
    # Peel resolved nodes. Any residual subgraph contains a cycle.
    resolved = terminal.copy()
    while visited - resolved:
        ready = {
            p for p in visited - resolved if set(rows[p]["blocking_pids"]) <= resolved
        }
        if not ready:
            return None
        resolved.update(ready)
    return terminal


def ownership(raw):
    registry = raw.get("session_registry", [])
    index = {entry["pid"]: entry for entry in registry}
    if len(index) != len(registry):
        return "unknown"
    seen = set()
    times = set()
    for sample in raw["samples"]:
        rows = {r["pid"]: r for r in sample["rows"]}
        if len(rows) != len(sample["rows"]):
            return "unknown"
        for r in rows.values():
            if r["wait_event_type"] != "Lock":
                continue
            ends = roots(rows, r["pid"])
            if not ends or len(ends) != 1:
                return "unknown"
            owner = next(iter(ends))
            seen.add(owner)
            entry = index.get(owner)
            if not entry or rows[owner]["state"] != "idle in transaction":
                return "unknown"
            if (
                type(entry["started_ms"]) is not int
                or entry["started_ms"] > sample["ms"]
            ):
                return "unknown"
            if (r["wait_ms"] or 0) >= 500:
                times.add(sample["ms"])
    if len(seen) != 1 or len(times) < 2:
        return "unknown"
    entry = index[next(iter(seen))]
    if entry["scope"] == "external":
        return "external"
    if (
        entry["scope"] != "release"
        or entry["revision"] != raw["target"]["current"]
        or entry["started_ms"] < raw["deploy_ms"]
    ):
        return "unknown"
    return "drained" if entry.get("closes_on_switch") is True else "persistent"


def pool_trend(raw):
    if "pool_held" not in raw:
        return "unobserved"
    prior, later = [], []
    last = -1
    for t, held in raw["pool_held"]:
        if (
            type(t) is not int
            or type(held) is not int
            or not 0 <= held <= 10
            or not last <= t <= raw["end_ms"]
        ):
            raise ValueError("invalid pool history")
        last = t
        (prior if t < raw["deploy_ms"] else later).append(held)
    if len(prior) < 2 or len(later) < 2:
        return "incomplete"
    if prior[-1] > prior[0] and later[-1] > prior[-1] and raw["pool_events_ms"]:
        return "preexisting_growth"
    return "no_growth"
