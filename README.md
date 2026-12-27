# EvidenceGate | Does rollout success mean the row is free?

In **3 of 3** ignored-SIGTERM trials, a SQL probe started at least **29.503 seconds after rollout success** still found the row blocked. Only the direct database check could answer that question in this lab.

**Planning a rollback or reviewing an incident?** [See the decision table for nine trials](recovery/sample.md) · [Verification method and offline comparison](recovery/README.md)

[01 · Kubernetes experiment](docs/rollback.md) · [02 · Human review policy](docs/review.md) · [Nine measurements](records/summary.json)

![Response gaps in milliseconds](docs/comparison.svg)

Open EvidenceGate-Rollback-Study.html or EvidenceGate-Review-Study.html offline. Run the following from the project root with Python 3.11+.

    python3 -B replay.py
    python3 -B verify_study.py

The first command verifies the archive and runs both test suites. The second recomputes ownership, probe windows, counts and medians from all twelve files in [records/kind-live](records/kind-live/README.md) and checks them against the recorded summary. No external files or cluster are required. A matching digest checks consistency with the supplied record. It does not independently authenticate the capture.

Use Python 3.12 for parity with CI. The current study requires 3.11 or later because a PostgreSQL timestamp in trial 2 contains five fractional digits. The historical frozen directory retains its original documentation. No hosted model or remote CI run is claimed.

## Optional replication with two new clusters



Start local Docker. Use the same kind installation and choose a compatible kubectl. The first trial used client 1.35 and server 1.37, outside the [supported range](https://kubernetes.io/releases/version-skew-policy/). Record any change in client version and compare trials individually. This is a replication with a potential environment change.

    bash run-lab.command --repeat-kind

The command replays offline checks, skips Compose workloads and runs two disposable kind clusters sequentially. It requires the Compose plugin for the launcher's version check. It does not update software, push code or call a model. It keeps prior runs. If the original EvidenceGate-Review/field-run.yU6kmPkV/kind directory is adjacent to this project, the script compares the archived JSON with those four originals before starting. Otherwise the first trial is marked transcript-only.

Keep the new field-run directory private. Inspect captures/summary.json in the path printed at the end. The summary contains version strings, hashes and observations without workload identifiers. Check supported_skew in each trial. Only report a median response gap if all three trials returned a successful probe. Cleanup is excluded. Failed collections leave partial files for diagnosis. A second launch collects a new pair. Keep every attempt and disclose unsuccessful runs.

[Earlier failures and selector change](records/attempts/README.md) · [Measurement provenance](records/kind-live/README.md)

## Policy review

Six of twelve synthetic proposals qualified for human review under an independently authored policy. The frozen gate advanced two. All six negatives were withheld. Four potentially useful mitigations were deferred. This is agreement with a second AI's policy, not operational accuracy.

## How much partial relief is enough?

A proposed rollback would return to a revision showing 4% errors during matched traffic, while the current revision showed 12%. The evaluator wanted a person to consider the eight-point difference. The filter required a healthy target with at most 1% errors. The evaluator was willing to consider residual errors. The two policies answer different operational questions.

Three misses exceeded the target health ceiling. Two missed the required five-point gap. One failed both checks. No thresholds were changed. A useful next test would predefine an escalation policy for mitigation and measure it on a fresh cohort.

| Reference | Advance | Defer | Reject |
|---|---:|---:|---:|
| Advance | 2 | 4 | 0 |
| Withhold | 0 | 5 | 1 |

The case author used a separate AI context with only Reviewer-brief.md as project input. The context had the same workspace and was instructed to avoid other files. No OS-level separation or third-party human validation. The rubric and labels were committed by digest before prediction. The operator wrote predictions and their digest before reading the label file. See records/holdout for all inputs, outputs, digests and rationales. The one-shot result is stored in matrix.json. The cases are now disclosed. Never present them as unseen again.

Column absence was tested in the review. The mandatory column with no default uses omitted_mandatory_columns from the catalog adapter and was tested separately. No Kubernetes attribution or model accuracy is graded here.

## Optional experiments

- The local PostgreSQL report below and the policy comparison are separate studies. field/check_sql.py also exercised the kind SQL against native PostgreSQL 16.2. records/sql.json shows a free row while the backend remained present after transaction rollback.
- The cluster trials and the two offline studies use distinct clocks. See records/kind-live/README.md for versions, version skew and transcription limits.
- python3 -B field/hosted.py performs a network-free budget check for two OpenAI snapshots on five public development traces. The twelve normalized cases have no tool observations and are excluded. No commercial result is included. No strict equivalence to local grammar-constrained generation is claimed.

**Paid mode is separate.** Only after approving external transmission of the synthetic menu, verifying model availability, rates and billing, setting a provider-side limit where available and configuring OPENAI_API_KEY locally, use python3 -B field/hosted.py --paid-confirm-rates-and-budget. The script sends only the model conversations to api.openai.com. It attempts 30 sessions, at most 120 turns. No retries. A failed run may incur charges. Preserve hosted-private/ledger.jsonl and never publish it unreviewed. python3 -B field/hosted.py --summary reports recorded choices locally. Existing output blocks another run in the same directory.

The default reservation uses 10,000 input and 64 output tokens per call at USD 2 and 8 per million respectively for both models, counting the full reservation even if usage is lower. At an assumed all-in JPY 220 per USD, this yields JPY 541.52 for the planned maximum. It rejects the next turn if the reserved total would exceed the smaller of USD 15 or JPY 3,000 at that assumed rate. This is a local per-run estimate, not a provider billing cap. Prices, tax, exchange rates, additional charges and other runs can change actual spending. Verify before running. Source pages: https://developers.openai.com/api/docs/models/gpt-4.1 and https://developers.openai.com/api/docs/models/gpt-4.1-mini.

---
## Can a lock disappear while the connection stays open?

**Yes.** In three local PostgreSQL trials the session survived for the full observation window after rolling back its transaction. The same row became available within 22 ms in all three. Testing the row directly answered a question that checking session presence alone could not.

Open **EvidenceGate-Field.html** offline, or run the single verification command with Python 3.11+.

    python3 -B replay.py

This checks the delivered files, rebuilds the report in memory, validates the original protocol checkpoint and runs both test suites. No package install, credentials or network required. The unchanged v0.6 project, its historical reports and legacy protocols live in frozen/. No deployment authorization, release clearance or external adoption is claimed.

## How we measured it

A fresh PostgreSQL 16.2 server listened on loopback. A child held an uncommitted update to a disposable row. A second connection confirmed contention and then repeatedly checked backend presence followed by SELECT FOR UPDATE NOWAIT under autocommit. A successful probe immediately releases its own lock. Each sample records [start_ms, end_ms, backend_present, row_available]. Detection times use the sample end. Both checks have scheduling and sampling error. Cases rotated across three repetitions. These are nominal scenarios with short observation windows. No HTTP recovery time, exact unlock instant, full production safety, or Kubernetes timing can be inferred.

The children either handled TERM and exited, ignored it until an explicit kill after three seconds, received no signal, or rolled back the transaction and kept the connection. Only the lab's own processes are signalled. Independent and retained workers are cleaned up after observation. To collect fresh data as a non-root Linux user with psycopg 3 installed and PGBIN set to the PostgreSQL binary directory, run python3 -B field/native.py fresh.jsonl. The native lab does not accept existing DB credentials as arguments. Keep the bundled captures unchanged.

## Optional Mac lab

Use a local Docker engine with Compose, Python 3.11+, kind and kubectl. Use a kubectl version matching the server where possible. If the default Python is too old the launcher looks for Homebrew Python 3.12. Start Docker first, then run the following from the extracted project.

    bash run-lab.command

This opt-in command uses network access to download images and install dependencies during builds. It runs a Compose process experiment, builds a disposable image and creates a new, randomly named local kind cluster with a temporary kubeconfig. It changes only lab workloads and rolls back the lab Deployment. It attempts to delete that cluster and its temporary task image on exit. Docker build cache, dependency images, Compose resources and local logs may remain. On interruption inspect the printed cluster name and verify cleanup. Do not use a production engine. No push, model request or billing operation is included.

The lab uses one PostgreSQL Pod and ClusterIP Service per namespace. The Deployment is a test worker, with no business traffic. Two revisions enable undo. One case handles TERM, another ignores it, and the third holds the row in a separate Job. A 30 s grace period is configured, not a prediction. Ownership is evaluated on a pre-switch snapshot only. The test already knows which backend to observe. IP comparison is a lab cross-check, not proof against proxies or source address reuse.

Read field-run.*/kind/{close,ignore,job}.json. Require complete=true. Compare undo_return_ms, rollout_status_ms and the first free-row sample. Each sample contains [start_ms, SQL_end_ms, backend_present, row_available, pod_check_end_ms, original_pod_state]. All times start just before submitting undo. These are client-side polling bounds including kubectl transport, not TERM receipt times. The job cleanup probe is separate. A failed run or an unobserved event is not a pass. Inspect timestamps and states before drawing a conclusion. No measurement here permits automatic approval.

## Independent scoring and paid studies

Share only Reviewer-brief.md with an independent evaluator. Keep private cases outside this folder. With inputs prepared externally:

    python3 -B frozen/evaluate.py predict /path/to/inputs.json predictions.json
    python3 -B frozen/evaluate.py score predictions.json /path/to/labels.json

The current comparison is local and exploratory. X without S means a schema-stop selection without a schema request. No textual rationale was collected. The two cases C and C2 have different raw L responses. An L-only guess cannot establish ownership. No independent holdout accuracy or commercial model results are reported.


References: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/ and https://www.postgresql.org/docs/16/sql-select.html

## License

[MIT](LICENSE) · Copyright 2026 Takuma Ishii.
