"""Render a buyer-facing review from the original kind records, without cluster access."""
from hashlib import sha256
import json
from pathlib import Path
from recovery.review import assess

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "recovery" / "sample.md"


def archived():
    summary = json.loads((ROOT / "records/summary.json").read_bytes())
    for mode in ("close", "ignore", "job"):
        for i, run in enumerate(summary["runs"], 1):
            sub = "" if i == 1 else f"trial-{i}/"
            rel = f"records/kind-live/{sub}{mode}.json"
            raw = (ROOT / rel).read_bytes()
            if sha256(raw).hexdigest() != run["sha256"][mode + ".json"]:
                raise ValueError("Capture digest mismatch")
            d = json.loads(raw)
            if d["mode"] != mode or d["complete"] is not True:
                raise ValueError("Incomplete capture")
            case = {
                "path": "direct",
                "rollout_ms": d["rollout_status_ms"],
                "old_pod_gone_ms": next((s[4] for s in d["samples"] if s[5] == "gone"), None),
                "probes": [[s[0], s[1], {True: "free", False: "blocked"}[s[3]]]
                           for s in d["samples"]],
            }
            yield mode, i, rel, assess(case)


def report():
    rows = []
    names = {"ignore": "TERM ignored", "job": "Independent Job", "close": "Graceful exit"}
    for mode, index, rel, outcome in archived():
        first = outcome["first_free_window_ms"]
        window = "Unobserved" if not first else f"{first[0]:+,} to {first[1]:+,}"
        block = outcome["last_post_rollout_blocked_start_ms"]
        start = "Unobserved" if block is None else f"+{block:,}"
        exit_block = "Yes" if outcome["blocked_after_observed_pod_exit"] else "Unobserved"
        rows.append(f"| [{names[mode]} · {index}](../{rel}) | {start} | {window} | {exit_block} |")
    return """# Can we close the incident when rollback succeeds?

**Decision: keep the affected operation open for verification.** The Kubernetes signal alone would miss a blocked row in two of the three lab scenarios. Check the operation before ordering another rollback.

*Sample recovery review · one workload · one PostgreSQL row · direct connections · three trials per scenario*

## What changes the decision?

| Observation | What the evidence supports | Who acts next |
|---|---|---|
| Graceful exit | Each first successful probe spans rollout acknowledgement. The order of events is unresolved. | SRE obtains an entirely post-rollout sample. |
| TERM ignored | In every trial a blocked probe began at least 29.503 s after acknowledgement. | Application owner tests transaction cleanup on shutdown in staging. |
| Independent Job | Even after the old pod was observed gone, later probes still found contention. | DB owner traces the wait chain and checks independent workers before further rollback. |

## Evidence ledger

All values are milliseconds relative to rollout acknowledgement. Follow a trial link to inspect its original capture.

| Scenario · trial | Last blocked probe start after rollout | First free probe window | Blocked probe started after pod disappearance? |
|---|---:|---:|---|
""" + "\n".join(rows) + """

Intervals include client transport. A successful response at +141 ms in graceful trial 1 came from a probe **started at −3 ms**. Its return time cannot date lock release. Unobserved means no such sample was captured. Job cleanup is outside the observation window.

## Verification runbook

1. **SRE** records the revision, rollback acknowledgement and customer-visible operation on one timeline. Preserve observation windows. Escalate mismatched clocks or missing records.
2. **DB owner** checks whether the affected operation is waiting on a lock. During contention, confirm the blocking chain and transaction lifetime locally. Never infer ownership from a pooled peer address alone.
3. **Application owner** checks the intended persisted result using an approved test path. Escalate a missing or duplicate result even if HTTP is healthy.
4. **Incident lead** requires the agreed operation to pass throughout the team's observation window, with no recurrence and no unresolved integrity check. Otherwise keep the incident open and record the next owner.

## Staging acceptance plan

Use an isolated test record. Repeat under matched workload, release settings and probe cadence. Stop on unexpected writes or resource pressure.

| Test | Expected evidence | Escalate if |
|---|---|---|
| Graceful shutdown | The transaction ends and a fresh request completes within the agreed deadline. | Only the rollout signal is available. |
| Delayed shutdown | The recovery check stays open while the operation is blocked. | A healthy pod alone triggers closure. |
| Independent worker | The check stays open after the old pod disappears. | A second rollback is recommended solely from pod status. |
| Pool reuse, proposed test | Record two successive transactions on a reused backend. Ambiguous mapping remains unverified. | An old blocker is attributed to the next client. |

**Limits.** The original lab used a known session and no business traffic. The Job was a controlled fixture. No production incident, PgBouncer deployment, application recovery, or measured improvement is claimed. Trial 1 used an unsupported kubectl version skew. See [provenance](../records/kind-live/README.md) and [method](../docs/rollback.md).

[Verification method and four questions](README.md) · [Rebuild the table](study.py)
"""


if __name__ == "__main__":
    print(report(), end="")
