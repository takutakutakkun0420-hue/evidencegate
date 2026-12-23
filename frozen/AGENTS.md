# Local development boundaries

Keep the tool offline and advisory. Do not add credentials, cluster access, external calls, publishing or automated rollback. Use synthetic inputs only. Keep verdicts independent of case IDs, service names and fixture paths. Never tune thresholds against held-out cases. Keep private evaluation inputs and labels outside this repository and outside developer access. Keep the human review step explicit.

Run python3 -B -m unittest discover -s tests -v and python3 -B evidencegate.py demo after changes. Report failed checks and assumptions. No external posting or remote operations.

Review focus for v0.2
Test single-field changes, equality boundaries, missing or conflicting observations, wrong revision and incomplete windows. Check for hardcoded verdicts. Distinguish a lab route label from a deployed build. Offline replay by default. The lab is separate and starts ephemeral loopback-only processes. Do not use external databases or private evaluation labels.
