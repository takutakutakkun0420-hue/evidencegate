# Independent review | normalized rollback proposals

Give only this page to a separate evaluator who has never seen the implementation, its decision thresholds or the development set. Use no client information or live systems.

Author twelve new synthetic cases including at least three mixed faults or noisy traces. Vary timing, sample coverage, independent dependencies and the safety of old writers. Balance useful and non-useful proposals without revealing ordering. Use opaque random IDs. Do not leak labels in service names. Use one fixed policy for all cases. Register a rubric before generation. State whether temporary relief, partial mitigation and unknowns qualify. Reserve a candidate label for a justified human review, never automatic execution.

Produce two UTF-8 JSON objects. Keep labels private. Inputs map each ID to an object with exactly plan and snapshot. Labels map each ID to a JSON boolean. True means advance to human review. Keep the scenario rationale, expected outcomes under continued load and any assumptions in a separate file. Record any ambiguous cases before scoring. Distinguish expert judgment from observed outcomes. This tests the normalized core only. There is no Kubernetes data in this interface.

- plan fields: service, current, rollback_to (nonempty strings, distinct revisions), action (literal rollback).
- snapshot repeats the three identity strings. Include deploy_s, errors_s, pool_wait_s (nonnegative integer timestamps on one clock), db_lock_ms, external_p99_ms (nonnegative integers), old_requests, new_requests (nonnegative integers), old_5xx_bps, new_5xx_bps (0 through 10000), required_columns and available_columns (nonempty arrays of nonempty strings). Unknown measurements may be null. Use consistent counts and rates. A missing observation is different from a measured zero.

Deliver inputs to the operator after committing to the label file and rubric. Keep labels separate until the operator returns immutable predictions and their digest. Score once, include the entire confusion matrix, withheld counts and individual failures. Do not tune and reuse this cohort. Report synthetic expert labels separately from live intervention results.

Scope: required_columns and available_columns test column presence only. Exclude type constraints, defaultless NOT NULL additions and effects not expressible in the input. Map APPROVE_CANDIDATE to true and both NEEDS_EVIDENCE and REJECT_UNSAFE to false. Report the latter two separately. Use English for all files.
