"""Stateless rules for a single normalized snapshot."""

TARGET = {"service", "current", "rollback_to"}
OBS = {
    "deploy_s",
    "errors_s",
    "pool_wait_s",
    "db_lock_ms",
    "external_p99_ms",
    "old_5xx_bps",
    "new_5xx_bps",
    "old_requests",
    "new_requests",
    "required_columns",
    "available_columns",
}
COLUMNS = {"required_columns", "available_columns"}
EXIT = {"APPROVE_CANDIDATE": 0, "NEEDS_EVIDENCE": 10, "REJECT_UNSAFE": 20}


TIMES = {"deploy_s", "errors_s", "pool_wait_s"}
MS = {"deploy_ms", "errors_ms", "pool_wait_ms"}


def validate(p, e):
    if (
        not isinstance(p, dict)
        or set(p) != TARGET | {"action"}
        or p["action"] != "rollback"
    ):
        raise ValueError("expected a rollback proposal")
    if not isinstance(e, dict) or set(e) - TARGET - OBS - MS or not TARGET <= e.keys():
        raise ValueError("invalid evidence fields")
    for k in TARGET:
        if not isinstance(p[k], str) or not p[k].strip() or p[k] != e[k]:
            raise ValueError("invalid or mismatched " + k)
    if p["current"] == p["rollback_to"]:
        raise ValueError("same revision")
    if MS & e.keys() and TIMES & e.keys():
        raise ValueError("mixed clock units")
    for k in (OBS | MS) & e.keys():
        v = e[k]
        if v is None:
            continue
        if k in COLUMNS:
            if (
                not isinstance(v, list)
                or not v
                or not all(isinstance(c, str) and c.strip() for c in v)
            ):
                raise ValueError("invalid " + k)
        elif k == "pool_wait_ms" and v == []:
            continue
        elif type(v) is not int or v < 0 or (k.endswith("_bps") and v > 10000):
            raise ValueError("invalid " + k)


MAX_OLD_BPS = 100  # Illustrative policy: up to and including 1%.


def verify(p, e, *, max_old_bps=MAX_OLD_BPS):
    return _review(p, e, max_old_bps, "unknown", "unobserved")


def _review(p, e, max_old_bps, owner, trend):
    if isinstance(e, dict) and "omitted_mandatory_columns" in e:
        e = e.copy()
        omitted = e.pop("omitted_mandatory_columns")
        if not isinstance(omitted, list) or not all(
            isinstance(c, str) and c.strip() for c in omitted
        ):
            raise ValueError("invalid omitted columns")
    else:
        omitted = []
    validate(p, e)
    if type(max_old_bps) is not int or not 0 <= max_old_bps <= 10000:
        raise ValueError("invalid target threshold")
    millis = bool(MS & e.keys())
    fields = (OBS - TIMES) | MS if millis else OBS
    missing = sorted(k for k in fields if e.get(k) is None)
    reasons = []
    required = []

    def verdict(d):
        return {
            "decision": d,
            "reasons": reasons,
            "required_evidence": required,
            "missing_fields": missing,
            "production_mutations_executed": 0,
        }

    if omitted:
        reasons.append("UNSAFE_NOT_NULL_COLUMN_FOR_OLD_WRITER")
        return dict(verdict("REJECT_UNSAFE"), omitted_columns=omitted)
    if all(e.get(k) for k in COLUMNS):
        absent = sorted(set(e["required_columns"]) - set(e["available_columns"]))
        if absent:
            reasons.append("TARGET_REQUIRES_MISSING_COLUMNS")
            return dict(verdict("REJECT_UNSAFE"), absent_columns=absent)

    if missing:
        reasons.append("INCOMPLETE_SNAPSHOT")
        required.extend(missing)

    def known(*keys):
        return all(e.get(k) is not None for k in keys)

    pool, deploy, errors = (
        ("pool_wait_ms", "deploy_ms", "errors_ms")
        if millis
        else ("pool_wait_s", "deploy_s", "errors_s")
    )
    if known(pool, deploy) and e[pool] != [] and e[pool] < e[deploy]:
        reasons.append("POOL_WAIT_PREDATES_DEPLOY")
        required.append("pre_deploy_pool_history")
    if known(deploy, errors) and not 0 <= e[errors] - e[deploy] <= (
        300000 if millis else 300
    ):
        reasons.append("ONSET_OUTSIDE_WINDOW")
        required.append("revision_exposure_timeline")
    if trend == "preexisting_growth":
        reasons.append("POOL_GROWTH_PREDATES_DEPLOY")
        required.append("connection_return_history")
    elif trend == "incomplete":
        reasons.append("INCOMPLETE_POOL_HISTORY")
        required.append("pool_history")
    if known("db_lock_ms") and e["db_lock_ms"] >= 500 and owner != "drained":
        reasons.append("DB_LOCK_SIGNAL")
        required.append("database_blocking_chain")
    if known("external_p99_ms") and e["external_p99_ms"] >= 1000:
        reasons.append("UPSTREAM_DELAY_SIGNAL")
        required.append("dependency_traces")
    if (
        known("old_requests", "new_requests")
        and min(e["old_requests"], e["new_requests"]) < 100
    ):
        reasons.append("SMALL_COHORT")
        required.append("larger_matched_cohorts")
    if (
        known("old_5xx_bps", "old_requests")
        and e["old_requests"] >= 100
        and e["old_5xx_bps"] > max_old_bps
    ):
        reasons.append("ROLLBACK_TARGET_UNHEALTHY")
        required.append("healthy_target_cohort")
    if (
        known("old_5xx_bps", "new_5xx_bps")
        and e["new_5xx_bps"] - e["old_5xx_bps"] < 500
    ):
        reasons.append("WEAK_REVISION_DIFFERENCE")
        required.append("revision_specific_regression")
    return verdict("NEEDS_EVIDENCE" if reasons else "APPROVE_CANDIDATE")
