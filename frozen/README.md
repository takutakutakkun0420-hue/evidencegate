# EvidenceGate 0.6 · Does the lock outlive the release?

**Offline research preview.** Open EvidenceGate-v0.6.html. The gate has no authority to execute a change. All workloads are artificial. The Kubernetes records are hand-authored examples. Only the local PostgreSQL lab ran live.

    python3 -B -m unittest discover -s tests
    python3 -B ownership.py evaluation/pod.json
    python3 -B ownership.py evaluation/job.json
    python3 -B tally.py
    python3 -B report6.py > replay.html

## What was observed

Local PostgreSQL re-run in evaluation/native (separate from the model inputs). Each incident had 20/100 timeouts. A managed task exited at the switch and the next 100 requests succeeded. With an independent task, 20/100 still timed out. Stopping that task separately cleared the next batch. The shutdown policy is controlled by the lab.

**Kubernetes snapshot adapter.** The input is a trusted caller's preselected blocking backend, an asserted direct network path, a target Deployment and ReplicaSet UID, capture time and a list of Kubernetes objects. See evaluation/pod.json. A unique primary IP, running Pod, timing checks and matching controller references are required. An optional claimed UID can contradict the mapping but never rescue a proxy connection. The resolver does not identify the blocker itself or authenticate its input. Snapshots must cover all potential owners. It cannot detect hidden proxies, stale inventories or identify a container within a Pod. Even a target match remains NEEDS_EVIDENCE. No cluster access, termination measurement or integration into the approval logic yet.

## Observation pilot

In v0.5 the five prompts were different. They contained a precomputed group comparison and the system instruction supplied diagnostic hints. The new menu gives the same initial alert, with up to three distinct requests. P returns group numbers if recorded. L returns one sample selected by peak wait. H subsamples retained connections. S returns manifest and catalog. The choice vocabulary can itself prime the model. This tests information gathering and does not provide all evidence available to the gate.

Both local models used v0.5 development inputs, llama-cpp-python 0.3.38, Q4_K_M, three nominal seeds (121, 509, 821), temperature 0.4. See pull.py for per-turn seed offsets. Each completion has one constrained letter. The model sees messages only. The host reads local files. There is no OS isolation boundary. Paths in the report are in recorded seed order.

- Qwen requested observations in 15/15 trials. In all three X responses it never requested S. C received no rollback recommendation despite the successful switch. Four of six C/C2 sessions inspected both L and P.
- SmolLM2 answered R immediately in 15/15 trials. This includes all nine B, C2 and D trials without sustained relief.
- Qwen sometimes chose different first tools on identical initial messages under the same nominal seed. A shared inference instance and fixed case order limit interpretation. The logs are replayable. Identical resampling is not established. A future study should reset model state and randomize order.

This is a descriptive pilot. No feedback arm, commercial API, accuracy claim or generalization estimate. To repeat inference use python3 -B pull.py MODEL.gguf fresh.jsonl with the offline weights described below. The bundled tally validates recorded turns against the menu. It does not rerun inference.

## External evaluation handoff

evaluation/checkpoint6.json is a local file digest list prepared during the pilot, before any external holdout. It includes the earlier freeze record. It is not time attestation. The historical core remains unchanged. The following two commands support a separately administered binary evaluation of the core only.

    python3 -B evaluate.py predict inputs.json predictions.json
    python3 -B evaluate.py score predictions.json labels.json

An independent evaluator should retain the labels and run the second command after sealing predictions. Inputs map opaque keys to objects containing exactly plan and snapshot (examples/plan.json and examples/EG-005.json illustrate the fields). Labels map each key to true for a justified human review candidate, false otherwise. Define binary endpoints in advance including the minimum benefit, observation interval and side effects. NEEDS_EVIDENCE counts as withheld and is counted separately. This interface excludes process and Kubernetes context. No external data or labels were supplied and no blind score is reported.

A 45% incident vs a 2% historical baseline is a 43 percentage point difference. A reviewer may consider mitigation despite the unhealthy baseline. The historical gap is not a forecast. The frozen gate still withholds.

## Local lab and scope

Native instructions below. An optional Compose profile adds the observation lab. From the project root use docker compose --profile process run --build --rm observe on a compatible local host. It prints summary counts. Captures inside the temporary container are discarded. Docker Compose, GitHub Actions and live Kubernetes remain untested. No paid API calls or publishing. No production certification or license grant is implied.

---

# EvidenceGate v0.5 · What survives a rollback?

A release job held a PostgreSQL row lock. Across two experiments, each incident produced 20 timeouts per 100 requests. Switching back cleared all 20 when the switch stopped the blocking job. When the job ran independently, all 20 remained until we stopped it separately.

Open **EvidenceGate-v0.5.html** or run the offline replay from this directory with Python 3.10+ and the standard library.

    python3 -B score.py
    python3 -B stress.py
    python3 -B -m unittest discover -s tests

## How we attributed a lock

The observer knows which local child to inspect. It joins its TCP source port to a PostgreSQL backend, traces blockers to that backend and compares the observed process group with the group managed by the switch. The lab explicitly stops the matching child. This assumes a direct loopback connection and that specific shutdown policy. It cannot predict how a Kubernetes controller, proxy or arbitrary process will behave. Replay trusts recorded observations.

Both runs produced the same timeout counts. One blocker observation in the first C2 run was incomplete. We kept it in examples/process-first. The pilot uses the second pair in examples/process, plus the existing A, B and D traces. pilot.py removes the legacy registry before review. The older study.py still demonstrates v0.4 using the registry.

To generate a separate pair on Linux, use a non-root account with PostgreSQL 16 binaries, psycopg 3 and psutil 7 installed. Set PGBIN to the PostgreSQL bin directory. Run python3 -B lab/observe.py fresh-pair from this directory. The output directory must be new. Scheduling can change observations.

## A negative result from two local models

For each model, each of five seeds produced an identical initial choice across all five incidents. Qwen recommended review on three seeds, SmolLM2 on two. The experiment shows no incident discrimination in these choices. One-token constrained sampling, tiny models and the summaries themselves could influence that result.

The advisory filter withheld 9/9 and 6/6 ineffective recommendations and retained 6/6 and 4/4 useful recommendations respectively. It could not recover the 4/10 and 6/10 useful opportunities the models initially missed. All 15 challenged responses switched to investigation. No neutral retry control was run, so we cannot attribute that change to the reasons supplied. No model had tools or acted on a system.

These are repeated decisions on five authored development traces. The checkpoint in evaluation/freeze.json predates inference and covers the rules, inputs, pilot and protocol. It is local and independently unauthenticated. The scorer reads outcomes separately. No independent holdout, commercial API, Docker Compose, Kubernetes or remote CI run was performed in this evaluation.

The seven stress variants are synthetic. A 2% baseline with a 45% incident rate fails the old-version health check, potentially missing useful mitigation. A missing upstream measurement causes deferral. An entirely uninstrumented dependency can leave the input indistinguishable from a healthy dependency set. A candidate always requires human review.

## Optional local inference

The logs contain prompts, responses, seeds and model hashes. See pilot.SYSTEM for the shared instruction. To rerun, use llama-cpp-python 0.3.38 with the corresponding GGUF and a fresh output path. Hardware and runtime can affect results. Weights are excluded.

- [Qwen2.5 0.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)
- [SmolLM2 360M Instruct Q4_K_M](https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF)

    python3 -B pilot.py /path/to/model.gguf fresh.jsonl

score.py evaluates the bundled q.jsonl and s.jsonl only. Preserve them for comparison.

---

# EvidenceGate v0.4 · Will a rollback last?

Five controlled scenarios produced the same alert (20 HTTP 504s in 100 requests). Switching back helped twice, failed twice, and appeared to help once before the failure returned.

Open **EvidenceGate-v0.4.html** locally or run from this directory with Python 3.10+.

    python3 -B study.py
    python3 -B study.py --html my-report.html
    python3 -B -m unittest discover -s tests -v

Use a fresh filename for generated reports. The included HTML and its captions are specific to the packaged experiment. No API key or external service is required. No operational commands are issued by replay.

| Case | Observed evidence | Old rule → contextual review | 504s after switching back / final |
|---|---|---|---|
| A | Application stall, no sampled lock | Candidate → Candidate | 0 / 0 |
| B | External batch holds the row | Investigate → Investigate | 20 / 0 after releasing batch |
| C | Current release owns a session scheduled to close | Investigate → Candidate | 0 / 0 |
| C2 | Current release owns a session that survives the switch | Investigate → Investigate | 20 / 0 after manual session close |
| D | Retained connections rising before deployment | Candidate → Investigate | 0 / 20 under continued load |

Every cell counts a batch of 100 sequential requests. The last batch is a different intervention in B and C2. In D the shared code retains one DB connection every 18 successful checkouts. The handler switch recreates the 10-connection pool, so the leak returns in the second batch. No process or Kubernetes rollout occurred. These counts are workload-based, not a 15-minute follow-up.

### How it works

    python3 -B evidencegate.py replay --proposal examples/plan.json --capture examples/owners/C.json
    python3 -B evidencegate.py replay --proposal examples/plan.json --capture examples/leak/D.json

Use replay for contextual review. The legacy verify interface accepts only normalized data and lacks the timeline and registry. study.py uses that rule path to reconstruct the v0.3 comparison. Outcomes are read after decisions. In C, the gateway alone cannot tell whether changing code would help. The lab explicitly closes the job connection during the switch. C2 leaves it open. The difference is connection lifecycle, not proof of code causation.

The lab records PostgreSQL blocking chains and session PIDs from the owner process. The current exception requires a single observed root, two long-wait samples, a matching release and timing, and an explicit drain policy. Unresolved owners retain the lock warning. Other checks still apply. PID attribution and declared drain behavior are trusted assumptions for a temporary isolated DB. No production identity, drain guarantee or proof of root cause is supplied. Connection retention is instrumented inside the lab. Missing samples and snapshot races can affect results. Thresholds are illustrative.

### Repeat on a disposable Linux host

Use the native PostgreSQL prerequisites below. Choose a new output directory. The local experiments start temporary databases and HTTP listeners. No target DSN is accepted.

    mkdir rerun
    cp examples/plan.json rerun/
    export PGBIN="$(pg_config --bindir)"
    python3 -B lab/owners.py rerun/owners
    python3 -B lab/leak.py rerun/leak
    python3 -B study.py --base rerun

### Evaluation boundaries

The five visible cases are development examples. No blind trial or LLM evaluation has been conducted. For a future evaluation, run study.py in a separate controller. Give models only stdout for each allowlisted query. Keep command strings, filenames, case labels, timing and filesystem access outside the model context. These projections alone do not enforce isolation.

    python3 -B study.py --case B --query alert
    python3 -B study.py --case B --query db
    python3 -B study.py --case D --query pool

The initial alert bytes match across all five cases. The db and pool tools return derived categories, so a run with these tools evaluates assisted decisions. Do not label it raw-model diagnosis. Compare identical observations and budgets across arms. Use separately authored hidden inputs, precommit scoring and include unknowns and abstentions. Re-running the same cases only checks repeatability.

The Docker instructions and earlier experiments below apply to v0.3 and earlier only. The v0.4 lab uses native PostgreSQL. No release license or permission to publish is implied.

---
## Earlier experiment · EvidenceGate v0.3

**Two rollouts. The same 20 HTTP 504s. Would you roll back both?**

Run `python3 -B compare.py` with Python 3.10+ to replay the first trial offline.
No cloud credentials, DB, container, or model required.

| Lab intervention | A · application stall | B · PostgreSQL row contention |
|---|---:|---:|
| Previous handler, before change | 0/100 | 0/100 |
| New handler | 20/100 | 20/100 |
| Maximum observed DB wait, three runs (ms) | 0, 0, 0 | 887, 885, 894 |
| Review from pre-switch data | APPROVE_CANDIDATE | NEEDS_EVIDENCE |
| Switch back to previous handler | 0/100 | 20/100 |
| Final check after releasing B's lock | 0/100 | 0/100 |

Numbers are HTTP 504 counts per 100 sequential requests. All other responses were 200. Each column had the same status sequence across three trials. These are designed workloads, not estimates of production incident rates.

## What the decision means

The rule engine checks an operator-supplied proposal against a trusted local snapshot. A candidate still requires human review. The tool cannot modify production. Run these commands individually. B returns 10 by design.

    python3 -B evidencegate.py replay --proposal examples/plan.json --capture examples/pair/A.json
    python3 -B evidencegate.py replay --proposal examples/plan.json --capture examples/pair/B.json

A and B are separate experiments. The old handler selects the total. Both new variants also select the row ID. A adds an 800 ms application stall on every hot row after the statement commits. B has no application stall and a separate transaction holds the hot row. A real local HTTP gateway times out at 150 ms. A full switch changes the Python request handler, without restarting processes. Both versions use the same pool. The lab uses an immediate prior baseline with identical ordered keys, not concurrent canaries. No extra warmup traffic enters the window.

The observed decision difference comes from the 500 ms lock rule. Swapping only the normalized lock measurement reverses both decisions. This is a sensitivity check. Losing the measurement yields insufficient evidence. A zero means no sampled lock waits, not proof of no contention. A short lock, a stale baseline, or simultaneous failures could defeat this rule. The 1% default is illustrative and adjustable via the Python keyword max_old_bps. No statistical confidence is claimed.

## Inspect and reproduce

    python3 -B compare.py examples/trial2
    python3 -B compare.py examples/trial3
    python3 -B -m unittest discover -s tests -v

Each folder contains pre-switch A/B inputs, separate outcome files, and a separate writer experiment. Replay reads the proposal and pre-switch capture only. The comparison script reads the outcomes after computing verdicts. The trials are development data. No model, blind evaluation, or independent replication was involved.

For a fresh local experiment use a non-root user, Python 3.12 with psycopg 3.3.10 and PostgreSQL 16 binaries. Choose a new directory each time.

    export PGBIN="$(pg_config --bindir)"
    python3 -B lab/pair.py fresh-pair && python3 -B compare.py fresh-pair

Alternatively try `make reproduce-pair` with Docker Compose (untested, PostgreSQL 15). The native lab uses a disposable local DB and loopback HTTP processes. It intentionally causes timeouts only in the temporary setup. The DB observer defaults to read-only transactions but uses a lab administrator account. Never point this lab at real infrastructure.

### Capture contract

Events store [row ID, response completion ms, status]. All times are relative to one monotonic clock. An empty pool event list means monitoring found no queue entry. A missing observation is distinct. The dependency is a local HTTP stub. Sampling gaps over 250 ms withhold the DB measurement. The baseline ends within one second before the switch. Outcome observations never enter the pre-switch snapshot.

### Writer compatibility

A separate PostgreSQL experiment adds a required column without a default. The old insert omits it and fails with SQLSTATE 23502. The rule checks the known writer column list against the catalog, exempting identity, generated and defaulted columns. The automated test overlays this catalog onto A to exercise REJECT_UNSAFE. This overlay is synthetic. Triggers, type narrowing, arbitrary CHECK constraints and data semantics are outside scope.

## Earlier demos from v0.2

Would you roll back the same deployment in all three incidents?
One proposal, three synthetic snapshots, no cluster or API key required.

Run from this folder with Python 3.10+ (tested locally on 3.12).

    python3 -B evidencegate.py demo
    python3 -B -m unittest discover -s tests -v
    python3 -B evidencegate.py verify --proposal examples/plan.json --evidence examples/EG-005.json

Use - for either input to read JSON from stdin. The verify command emits JSON.

| Case | Observation | Decision | Exit |
|---|---|---|---|
| EG-001 | Pool waits began 240 s before rollout. Both revisions show similar 5xx rates and lock waits are high. | NEEDS_EVIDENCE | 10 |
| EG-004 | The previous revision requires a column missing from the current inventory. | REJECT_UNSAFE | 20 |
| EG-005 | New revision has a higher error rate, assumed matched traffic and compatible required columns. | APPROVE_CANDIDATE | 0 |

Exit 0 from verify means eligible for human review only. Invalid input returns 2. Treat all other results as non-approval. The demo command exits 0 when it has displayed all three outcomes. It never executes a proposed action.

## What the rules assume

Supply the proposal separately from a reviewer-controlled snapshot. Both must identify the same service and revisions. Only rollback is supported. Snapshot timestamps are integer seconds from a shared origin. deploy_s means first traffic to the new version. errors_s and pool_wait_s mark first observed onset. db_lock_ms is maximum lock wait and external_p99_ms is outbound p99 in the incident window. Both revision cohorts must cover comparable traffic in that same window. Error rates use basis points (100 = 1%). required_columns comes from the rollback target and available_columns assumes a complete current inventory.

The demo thresholds are illustrative. Require error onset 0–300 seconds after exposure, no earlier pool wait, lock wait below 500 ms, outbound p99 below 1 s, at least 100 requests per cohort, old revision 5xx rate at most 1%, and an error-rate increase of at least 5 percentage points. Missing or null observations defer review. Known column absence takes precedence. Re-submit a complete updated snapshot to re-evaluate. Some conflicts require human investigation beyond these rules.

## Limits

These are authored examples, not independent evaluation data. No production telemetry, signature checks, freshness checks, clock correction, traffic matching, causal inference, migration type checks, or production enforcement. A stale or fabricated snapshot can mislead the reviewer. Early symptoms do not exclude a deployment amplifying the incident. No model quality, real-world false rejection rate or recovery benefit has been measured.

## Replay a real PostgreSQL lock and HTTP timeout

    python3 -B evidencegate.py replay --proposal examples/plan.json --capture examples/lock-capture.json

Expect NEEDS_EVIDENCE and exit 10. To run a pass/fail assertion instead, use

    python3 -B lab/check.py examples/lock-capture.json

The committed local capture records a successful HTTP request, an open transaction holding one updated row, two blocked SELECT FOR UPDATE workers, then 200 HTTP 504 responses (100 per label), and a successful recovery probe after the batch transaction rolled back. The gateway has a 120 ms timeout and the pool waits up to 500 ms. A single pre-rollout warmup request goes directly to the API and times out with 503. This is a compressed timing experiment. Both labels route to the same code. No actual deployment, external service, AI call, Kubernetes or production traffic was involved.

The lab samples pg_stat_activity, pg_locks, pg_blocking_pids and information_schema.columns independently of the proposal. The manifest is hand-authored. Only column presence is evaluated. Wait times are sampled at one instant, with pool entries recorded at queue entry. The recorded HTTP times are completion times. The collector drops late pool events after the observation window. Replay keeps millisecond timestamps and rounds rates up to basis points. The external latency is unknown, so this lab alone can never demonstrate a healthy approval path. The tests check each signal independently. Missing evidence is not a healthy zero. Raw files are unsigned and must be supplied by a trusted operator.

## Repeat the local lab (optional)

The packaged capture used PostgreSQL 16.2, psycopg 3.3.10 and Python 3.12 on Linux. As a non-root user with PostgreSQL binaries, /tmp and psycopg installed, point PGBIN to the directory containing initdb and pg_ctl.

    export PGBIN="$(pg_config --bindir)"
    python3 -B lab/run.py > fresh.json && python3 -B lab/check.py fresh.json

Use a fresh output name. The script starts its own loopback services and removes its temporary DB on normal exit. It cannot attach to an existing DB through a DSN. Do not run on a shared or production host. Output timing depends on local scheduling.

Optional untested Compose path (PostgreSQL 15, build needs internet, runtime is a single isolated container with no published ports)

    make reproduce-eg001

No release license has been selected. No public distribution is authorized by this prototype.
