# Kubernetes rollback & PostgreSQL recovery review

**Which signal should your team trust before closing an incident?** Start with the [nine-trial decision table](sample.md) or download [the interactive lab brief](EvidenceGate-Rollback-Brief.html) and open locally.

### Review method

Trace one operation from Kubernetes to PostgreSQL. Separate what the client observed from what remains unknown. Check the affected write and its persisted result before closing an incident.

### Four questions for a scope check

1. What single operation must recover? What result should persist?
2. Which workload and database path serve it? Use aliases and include any pool.
3. What was observed before and after rollback, or what sequence is planned? Separate observations from assumptions.
4. What decision and deadline matter? Which signal is used today?

Use a short, approved summary. Mark unavailable facts unknown. Keep credentials, internal identifiers, raw SQL, logs, connection strings and configuration dumps private. No scripts are required to start.

### Reproduce the findings offline

From the repository root, use Python 3.11+ without dependencies.

    python3 -B verify_study.py
    python3 -B -m recovery.study
    python3 -B recovery/review.py recovery/before.json recovery/after.json
    python3 -B -m unittest discover -s checks -p test_recovery.py

The two JSON examples are **synthetic** direct-connection scenarios. They make no claim about a deployed proxy. For one case, omit the second file. Output is Markdown on stdout. Exit code 0 means the input was processed, never permission to deploy. Invalid files return 2. Keep local inputs outside version control.

### Manual input contract

Use one operation and a common monotonic clock. Never combine unsynchronized logs. See [before.json](before.json). All four keys are mandatory. Extra or duplicate keys are rejected. UTF-8 JSON, maximum 64 KiB.

| Key | Meaning |
|---|---|
| path | direct, pgbouncer-session, pgbouncer-transaction, managed or unknown |
| rollout_ms | Client acknowledgement in milliseconds from the chosen origin |
| old_pod_gone_ms | First observation of old pod absence, or null |
| probes | Up to 512 non-overlapping [start, end, outcome] samples, ordered, integer times from 0 through 86400000 |

Use **free** only when the same target row was available, **blocked** for demonstrated contention and **unknown** for timeout, missing evidence or errors. Samples ending at or before acknowledgement are excluded. A crossing sample is shown separately. Only a strictly later success followed by blocking establishes post-acknowledgement recurrence. A sample starting exactly at acknowledgement cannot establish order. Record missing samples explicitly. A skipped interval cannot be inferred from the file. For comparisons match the target, traffic, cadence and observation period. No causal improvement or continuous outage duration is calculated.

### Optional DBA inspection

[locks.sql](locks.sql) is a separate, illustrative PostgreSQL 12+ query for a dedicated direct connection. Inspect in staging with DB owner approval before use. It sets local timeouts and inspects at most 20 visible waiting sessions in the current database. Do not run inside an existing transaction or on an unverified pool. It is not an input to the CLI. No background collection. No query text, client names, credentials or application names requested. Treat results as internal.

A null waiter PID means no visible sampled waiter. A false has_all_stats_role indicates potentially restricted visibility. Even a true value cannot establish complete capture. observer_tracking describes only the inspecting session. Blocker timestamps are a separate observation and cannot prove pod identity. A wait can disappear during inspection. Permission limits, waiting ahead in the queue, parallel workers and prepared transactions may affect results. A zero PID can indicate a prepared transaction. Empty results do not establish recovery. Never terminate a session from this output. For pooled connections, retain transaction and connection lifetimes locally and review workload identity separately. [PostgreSQL reference](https://www.postgresql.org/docs/current/functions-info.html) · [PgBouncer reference](https://www.pgbouncer.org/usage.html)

### Optional Kubernetes cross-check

If the incident team already has read access, inspect an individual pod locally. Set the context, namespace and name explicitly. This prints selected fields and does not retrieve logs. The API still returns a pod object to kubectl. Treat its identifiers as internal.

    kubectl --context "$CTX" -n "$NS" get pod "$POD" --request-timeout=5s \
      -o jsonpath='{.metadata.uid}{"\\n"}{.metadata.deletionTimestamp}{"\\n"}{range .metadata.ownerReferences[?(@.controller==true)]}{.kind}{" "}{.uid}{"\\n"}{end}'

A deletion timestamp marks a request. It cannot date process exit. Only use a confirmed absence observation for the original UID on the same client clock. API errors, access denial and stale caches are unknown. Never use a recycled pod name to attribute a prior transaction.
