"""Restricted to the local lab's explicit process-group shutdown policy."""

from .context import roots


def process_owner(raw):
    obs = raw["local_process"]
    b = obs["binding"]
    if any(
        type(n) is not int or n <= 0
        for n in (
            b["pid"],
            b["process"],
            b["client_port"],
            b["group"],
            obs["target_group"],
        )
    ):
        return "unknown"
    if (
        type(b["started_ms"]) is not int
        or not raw["deploy_ms"] <= b["started_ms"] <= raw["end_ms"]
    ):
        return "unknown"
    points = set()
    for sample in raw["samples"]:
        rows = {r["pid"]: r for r in sample["rows"]}
        if len(rows) != len(sample["rows"]):
            return "unknown"
        for row in rows.values():
            if row["wait_event_type"] != "Lock":
                continue
            if roots(rows, row["pid"]) != {b["pid"]}:
                return "unknown"
            if (
                sample["ms"] < b["started_ms"]
                or rows[b["pid"]]["state"] != "idle in transaction"
            ):
                return "unknown"
            if (row["wait_ms"] or 0) >= 500:
                points.add(sample["ms"])
    if len(points) < 2:
        return "unknown"
    return "drained" if obs["target_group"] == b["group"] else "persistent"
