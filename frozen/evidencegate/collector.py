"""Normalize the local lab's recorded responses and SQL rows without a database."""

from math import ceil


def normalize(raw):
    try:
        if raw.get("format") == "pair-1":
            from .pair import extract

            return extract(raw)
        return _extract(raw)
    except (KeyError, TypeError, AttributeError, IndexError, ArithmeticError) as err:
        raise ValueError("malformed capture") from err


def _extract(raw):
    if raw["format"] != "eg-lab-1":
        raise ValueError("unsupported format")
    target = raw["target"]
    if set(target) != {"service", "current", "rollback_to"}:
        raise ValueError("invalid target")
    deploy = raw["first_new_ms"]
    end = raw["end_ms"]
    if not all(type(x) is int and x >= 0 for x in (deploy, end)) or end < deploy:
        raise ValueError("invalid window")
    cohorts = {target["current"]: [], target["rollback_to"]: []}
    errors = []
    for event in raw["http"]:
        t, rev, code = event["ms"], event["revision"], event["status"]
        if type(t) is not int or not deploy <= t <= end or rev not in cohorts:
            raise ValueError("event outside matched window")
        if type(code) is not int or not 100 <= code <= 599:
            raise ValueError("invalid status")
        cohorts[rev].append(code)
        if code >= 500:
            errors.append(t)
    out = dict(target, deploy_ms=deploy, errors_ms=min(errors) if errors else None)
    for label, rev in (("old", target["rollback_to"]), ("new", target["current"])):
        codes = cohorts[rev]
        out[label + "_requests"] = len(codes)
        out[label + "_5xx_bps"] = (
            ceil(10000 * sum(c >= 500 for c in codes) / len(codes)) if codes else None
        )
    waits = raw["pool_wait_ms"]
    if not all(type(t) is int and 0 <= t <= end for t in waits):
        raise ValueError("invalid wait time")
    out["pool_wait_ms"] = min(waits) if waits else None
    rows = raw["activity"]
    lock_times = []
    for r in rows:
        if r["wait_event_type"] == "Lock" and r["blocking_pids"]:
            lock_times.append(r["wait_ms"])
    out["db_lock_ms"] = max(lock_times, default=None)
    out["required_columns"] = raw["previous_manifest"]["columns"]
    if raw["previous_manifest"]["revision"] != target["rollback_to"]:
        raise ValueError("manifest revision mismatch")
    out["available_columns"] = [
        r["table_name"] + "." + r["column_name"] for r in raw["catalog"]
    ] or None
    # No outbound dependency is instrumented in this lab. Do not invent a healthy value.
    out["external_p99_ms"] = None
    return out


def review_capture(plan, raw):
    from .context import ownership, pool_trend
    from .core import _review, MAX_OLD_BPS

    snapshot = normalize(raw)
    owner, trend = "unknown", "unobserved"
    try:
        if raw["format"] == "pair-1":
            if (snapshot["db_lock_ms"] or 0) >= 500 and "session_registry" in raw:
                owner = ownership(raw)
            if (snapshot["db_lock_ms"] or 0) >= 500 and "local_process" in raw:
                from .local import process_owner

                if "session_registry" in raw:
                    raise ValueError("mixed attribution modes")
                owner = process_owner(raw)
            trend = pool_trend(raw)
            if raw["pool_events_ms"] and trend == "unobserved":
                trend = "incomplete"
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("invalid context") from exc
    v = _review(plan, snapshot, MAX_OLD_BPS, owner, trend)
    v.update(lock_owner_policy=owner, pool_trend=trend)
    return snapshot, v
