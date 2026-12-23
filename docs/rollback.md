# The rollout succeeded. The row was still locked 29.5 seconds later.

In three local Kubernetes trials, rollout status returned success in under 600 ms. A SQL probe **started more than 29.5 seconds after that success** still failed to acquire the row in every trial where the worker ignored SIGTERM.

This is consistent with [Kubernetes Deployment semantics](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#terminating-pods). Terminating Pods can still exist when the replacement replicas are available. The lab explicitly configured a 30-second grace period. The risk arises when automation treats Deployment status as proof that a database operation can proceed.

As an SRE, I want a recovery agent to tell me what changed for the request that was stuck. In this lab I reduced that question to one row, one competing transaction and a second client trying to acquire the same row.

![Three trials per condition showing the interval between rollout status and the first successful SQL response](comparison.svg)

## Same ownership, different result

I used a disposable kind cluster for each run. A worker held an uncommitted update in PostgreSQL. After confirming contention, the harness submitted a Deployment rollback. It timed the two kubectl calls while a second thread probed the row with `FOR UPDATE NOWAIT` and then checked the outgoing API Pod.

- **Close.** The worker rolled back its transaction and exited on SIGTERM. In all three runs the first successful SQL call straddled the rollout status response. We cannot tell which underlying event happened first.
- **Ignore.** The same owner type, a different signal handler. The worker ignored SIGTERM with a 30-second termination grace period. The first successful SQL response came **30.145–30.310 seconds after status**. The experiment did not timestamp signal delivery or process death.
- **Job.** A separate Job held the row. The outgoing API Pod disappeared from the list in 0.980–1.914 seconds. Probes started several seconds later still encountered contention. All three post-deletion checks found the tracked backend absent and the row available. Those cleanup checks had no timestamps.

## Read all nine observations

Times are client milliseconds since just before undo submission. SQL columns show request–response windows. Status and Pod absence are response times. The gap subtracts status from the first successful SQL response. A dash means we saw no success before cleanup.

| Case | Run | Status | Last blocked | First free | Gap | Pod absent |
|---|---:|---:|---:|---:|---:|---:|
| Close | 1 | 551 | 1–322 | 548–692 | 141 | 1,467 |
| Close | 2 | 403 | 1–185 | 393–661 | 258 | 1,126 |
| Close | 3 | 595 | 1–196 | 426–624 | 29 | 1,025 |
| Ignore | 1 | 510 | 30,013–30,225 | 30,472–30,745 | 30,235 | 31,388 |
| Ignore | 2 | 552 | 30,359–30,499 | 30,720–30,862 | 30,310 | 31,236 |
| Ignore | 3 | 471 | 30,164–30,291 | 30,496–30,616 | 30,145 | 31,372 |
| Job | 1 | 554 | 5,603–5,758 | — | — | 1,065 |
| Job | 2 | 450 | 5,472–5,626 | — | — | 1,914 |
| Job | 3 | 448 | 5,416–5,584 | — | — | 980 |

The strongest evidence comes from the last failed probes. Subtracting status from their **start** times gives 29,503, 29,807 and 29,693 ms in the ignore trials. Even a slow response to an earlier request cannot explain these observations. We did not continuously monitor the lock between probes.

## Where automation can go wrong

A controller that closes the incident on rollout success would have missed every late conflict in the ignore trials. A controller that treats a still-blocked row as a reason to roll back again would also need to distinguish a terminating worker from an independent Job.

EvidenceGate linked the database peer to the expected workload in all nine snapshots. The attribution check returned `NEEDS_EVIDENCE` every time. The harness performed the rollbacks separately. The lab used direct connections and a known test session. A shared proxy could invalidate the IP mapping. No AI agent made changes, and this worker served no HTTP traffic.

## Reproduction and limits

I built the harness with AI assistance. Kubernetes was v1.37.0 throughout. Trial 1 used kubectl v1.35.0, outside the supported range. Trials 2 and 3 used v1.38.0. The pattern repeated in both later runs. This small series cannot isolate client-version effects or predict production recovery times.

Run `python3 -B verify_study.py` with Python 3.11 or later. It checks all twelve files and recomputes nine observations. The collector confirmed that trial 1 matched the Mac originals byte for byte. Trials 2 and 3 use the supplied JSON files directly.

## How I would change the recovery runbook

The experiment tested worker shutdown and row acquisition. These operational recommendations need validation against your own workload.

1. **Drain work deliberately.** On SIGTERM, stop accepting work. Give in-flight requests a bounded opportunity to finish. Roll back unfinished transactions before returning connections to the pool. Test the shutdown path with a blocked request and verify that the deadline fits inside the Pod grace period.
2. **Limit abandoned transactions.** Evaluate PostgreSQL’s [idle_in_transaction_session_timeout](https://www.postgresql.org/docs/16/runtime-config-client.html#GUC-IDLE-IN-TRANSACTION-SESSION-TIMEOUT) for the affected application role. It terminates sessions left idle in a transaction. An actively executing statement needs a different control. Test pool reconnection and legitimate pauses before choosing a value.
3. **Check the affected operation.** For a known waiting backend, inspect [pg_blocking_pids()](https://www.postgresql.org/docs/16/functions-info.html) while it waits. An empty list after the waiter times out proves little. In this lab NOWAIT failed immediately. In production, prefer existing request telemetry or a bounded, approved canary. Confirm sustained recovery before closing the incident.
4. **Reconcile the desired revision.** The client warned that undo left the last-applied annotation unchanged. Separately, a GitOps controller with [self-healing enabled](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) may reapply the revision in Git. Coordinate the emergency change with the owner of that configuration and verify the next reconciliation. This lab had no GitOps controller.

## Three questions for the next incident

1. **Who owns the blocker?** Trace the waiting operation to the blocking session and its workload. Mark uncertain links.
2. **What will this change stop?** Check whether the holder belongs to the affected revision, how it terminates and what can outlive it.
3. **What would demonstrate recovery?** Choose a bounded resource check, a user-facing signal under sustained load and a deadline for escalation before taking another action.
