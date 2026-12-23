# Would you review a rollback to a version with a 4% error rate?

The current version is failing 12% of requests. I would want to know whether the old version could handle the load before deciding. Should an incident commander see the proposal while that question is still open?

I built EvidenceGate with AI assistance. A separate AI session designed the cases and reference policy for this exercise. A deterministic rule set screened the proposals. **The gate advanced 0 of 6 proposals marked for withholding and deferred 4 of 6 marked for review.** This measures agreement with one synthetic review policy. It tells us nothing directly about operator performance or actual mitigation.

## Two thresholds, one decision

In this synthetic case, 40 of 1,000 requests failed on the previous revision. On the current revision, 360 of 3,000 failed. The eight-percentage-point gap is large. It does not tell us how the previous revision would perform if it took all the traffic.

The frozen gate requires an old error rate of at most 1% and an absolute gap of at least five percentage points, among other checks. The old revision failed the first condition.

The evaluator assumed comparable traffic and sufficient capacity under continued load. Its rubric allowed partial relief when the old error rate was at most half the new rate, with a gap of at least two percentage points. It also required sufficient traffic, compatible columns, consistent timing and bounded dependency pressure.

That difference in assumptions made the decision worth examining.

## What happened across all twelve proposals

A separate AI session received an input brief without the implementation, thresholds or development examples. It wrote a rubric first, then produced twelve synthetic cases and reference labels. The operator recorded the predictions' SHA-256 digest before reading the labels. Both sessions shared a workspace. Separation relied on instructions. The digests support consistency checks and provide no independent timestamp.

| Evaluator's recommendation | Gate advanced | Gate deferred | Gate rejected |
|---|---:|---:|---:|
| Advance to human review | 2 | 4 | 0 |
| Withhold | 0 | 5 | 1 |

The two policies agreed on 8 of 12 binary decisions. The gate advanced none of the six proposals the evaluator wanted withheld. It also advanced only two of the six the evaluator wanted reviewed. Every disagreement was a deferral. We did not measure whether an operator would later obtain more evidence or whether the delay would cause harm.

## Why the four proposals stalled

| Case prefix | Old | Current | Gap | Failed condition |
|---|---:|---:|---:|---|
| 73248d5c | 4.00% | 12.00% | 8.0 pp | Old error ceiling |
| 87ea7f9f | 1.25% | 7.25% | 6.0 pp | Old error ceiling |
| 1398f2c1 | 0.20% | 3.20% | 3.0 pp | Minimum gap |
| 69d4e445 | 2.40% | 6.50% | 4.1 pp | Both |

The third case illustrates why I would show an on-call engineer both the counts and the rates. The old revision saw 10 failures in 5,000 requests. The current one saw 32 in 1,000. That is a sixteenfold rate increase, yet the absolute difference falls short of five points. A ratio alone would also be misleading if a tiny baseline or a change in traffic mix drove it.

The last case matters for anyone tempted to lower a threshold. Changing either of those two conditions alone would leave the other in place. I kept both unchanged and retired this cohort to regression testing.

## What I would test next

Before seeing another cohort, I would ask the incident team to specify two costs. How much does an unnecessary escalation cost during an outage? How much does it cost to delay a mitigation that still leaves some errors?

I would then compare the frozen policy with a separately registered policy that flags degraded rollback targets for human consideration. I would measure review workload and time to sustained mitigation under continuing load. The current exercise measures policy agreement only. It cannot establish that any of the four rollbacks would have helped.

## Inspect the disagreements

Open EvidenceGate-Review.html and select “Disagreements only”. The original rubric, inputs, reference labels, digests and decisions are in records/holdout/. The disclosed cases now serve as regression fixtures. No proposal was executed in this study.
