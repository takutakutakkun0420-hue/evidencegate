"""Trusted lab replay. Outcomes are deliberately in separate files."""

import itertools
from math import ceil


def uint(x):
    if type(x) is not int or x < 0:
        raise ValueError("expected nonnegative integer")
    return x


def schema_check(raw):
    manifest = raw["previous_manifest"]
    fields = manifest["columns"]
    if not fields or not raw["catalog"]:
        raise ValueError("incomplete writer or catalog")
    tables = {name.split(".")[0] for name in fields}
    present = set()
    mandatory = []
    for col in raw["catalog"]:
        key = col["table_name"] + "." + col["column_name"]
        if key in present:
            raise ValueError("duplicate column")
        present.add(key)
        if (
            col["table_name"] in tables
            and key not in fields
            and (
                col["is_nullable"] == "NO"
                and col["column_default"] is None
                and col["is_identity"] == "NO"
                and col["is_generated"] == "NEVER"
            )
        ):
            mandatory.append(key)
    if set(fields) - present:
        return "TARGET_REQUIRES_MISSING_COLUMNS", sorted(set(fields) - present)
    if mandatory:
        return "UNSAFE_NOT_NULL_COLUMN_FOR_OLD_WRITER", sorted(mandatory)
    return None, []


def extract(raw):
    target = raw["target"]
    if set(target) != {"service", "current", "rollback_to"}:
        raise ValueError("wrong target")
    if raw["previous_manifest"]["revision"] != target["rollback_to"]:
        raise ValueError("wrong previous revision")
    start, end = uint(raw["deploy_ms"]), uint(raw["end_ms"])
    if end <= start:
        raise ValueError("invalid observation window")
    out = dict(target, deploy_ms=start)
    mixes = []
    for name, key, lower, upper in [
        ("old", "baseline", 0, start),
        ("new", "during", start, end),
    ]:
        rows = raw[key]
        times, ids, errors = [], [], []
        for item, t, status in rows:
            if not lower <= uint(t) <= upper or uint(status) not in (200, 504):
                raise ValueError("invalid lab event")
            ids.append(uint(item))
            times.append(t)
            if status == 504:
                errors.append(t)
        if not rows or sorted(times) != times:
            raise ValueError("empty or unordered cohort")
        mixes.append(ids)
        out[name + "_requests"] = len(rows)
        out[name + "_5xx_bps"] = ceil(len(errors) * 10000 / len(rows))
    if mixes[0] != mixes[1] or start - raw["baseline"][-1][1] > 1000:
        raise ValueError("unmatched or stale baseline")
    out["errors_ms"] = min(errors, default=None)
    spans = sorted(uint(t) for t in raw["dependency_ms"])
    out["external_p99_ms"] = (
        spans[ceil(0.99 * len(spans)) - 1] if len(spans) == len(raw["during"]) else None
    )
    waits = raw["pool_events_ms"]
    if not isinstance(waits, list) or any(uint(t) > end for t in waits):
        raise ValueError("invalid pool capture")
    out["pool_wait_ms"] = min(waits) if waits else []
    points = [start]
    peak = 0
    complete = bool(raw["samples"])
    for sample in raw["samples"]:
        t = uint(sample["ms"])
        if not points[-1] <= t <= end:
            raise ValueError("invalid sample order")
        points.append(t)
        if sample["workers"] != 10 or not isinstance(sample["rows"], list):
            complete = False
            continue
        for row in sample["rows"]:
            if row["wait_event_type"] == "Lock":
                if not row["blocking_pids"] or row["wait_ms"] is None:
                    complete = False
                else:
                    peak = max(peak, uint(row["wait_ms"]))
    points.append(end)
    out["db_lock_ms"] = (
        peak
        if complete and max(b - a for a, b in itertools.pairwise(points)) <= 250
        else None
    )
    out["required_columns"] = raw["previous_manifest"]["columns"]
    out["available_columns"] = [
        r["table_name"] + "." + r["column_name"] for r in raw["catalog"]
    ]
    code, cols = schema_check(raw)
    if code == "UNSAFE_NOT_NULL_COLUMN_FOR_OLD_WRITER":
        out["omitted_mandatory_columns"] = cols
    return out
