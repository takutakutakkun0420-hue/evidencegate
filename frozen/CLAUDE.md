# Local development boundaries

Keep the tool offline and advisory. Do not add credentials, cluster access, external calls, publishing or automated rollback. Use synthetic inputs only. Keep verdicts independent of case IDs, service names and fixture paths. Never tune thresholds against held-out cases. Keep private evaluation inputs and labels outside this repository and outside developer access. Keep the human review step explicit.

Run python3 -B -m unittest discover -s tests -v and python3 -B evidencegate.py demo after changes. Report failed checks and assumptions. No external posting or remote operations.

Implementation conventions for v0.2
Keep core.py pure and CLI/replay standard-library only. Put experimental dependencies in lab/ only. The sole networking exception is the local lab with fresh loopback-only processes and a disposable database. Never accept a remote DSN. Add one-factor counterexamples for new rules and keep the original tests intact.
