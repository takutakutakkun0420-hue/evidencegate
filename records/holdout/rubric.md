# Registered human review policy

A positive label authorizes human review only. Require all four gates.

1. Every column the old writer needs is known present.
2. Errors begin within five minutes after rollout. Pool waiting must begin no earlier than rollout and no later than one minute after error onset. Ties are simultaneous at clock resolution.
3. Comparable concurrent traffic under continuing load shows at least 500 requests per revision, at least a two percentage point absolute reduction on old, and an old error rate at most half of new.
4. Independent pressure is bounded. Assume this synthetic fleet has a lock budget of 200 ms and an external p99 budget of 800 ms. Exceeding either leaves the durability of the observed advantage uncertain.

Assume matched requests and capacity, sustained representative windows and no other writer changes. Partial relief qualifies if the gap persists under these assumptions. Temporary relief from resetting pools alone does not qualify. Unknown required evidence, conflicting chronology and ambiguous attribution are negative. Flag uncertainty in the private rationales before scoring. All forecasts are expert judgments, never observed interventions.
