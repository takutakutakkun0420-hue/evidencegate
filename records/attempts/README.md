# Run log • 2026-12-23 JST

Operator transcript excerpts, summarized to omit local paths, credentials and unrelated containers. Preserve original logs on the Mac.

1. Apple Python 3.9 raised 18 errors during 64 frozen tests. Missing itertools.pairwise was wrapped as malformed capture. Python 3.12.16 passed 64 + 18 checks.
2. The local Docker daemon was unavailable. Starting Docker resolved the connection error.
3. The first cluster rejected the second Deployment apply with “spec.selector: field is immutable”. A shared dictionary made build=next appear in both the template and the selector. The temporary cluster was removed.
4. Before the 10:00 run, the operator copied the template labels when adding build=next and updated the associated manifest entry. The second cluster completed three modes. The operator reported both automatic deletions in the log. There was no separate audit of other workloads.

The initial manifest and the patched script identify two distinct harness versions. See harness-change.json. The later Repeat package adds a Python guard and a separate collection path. The trial worker, selector fix, frozen rules and holdout records remain unchanged from Live. Local manifests detect differences relative to a trusted copy. They cannot attest publication time or authorship.

## Repeat collection • 2026-12-23 JST

The operator reported a second integration failure. Bash piped output through tee into repeat.log in the same directory that repeat_kind.py required to be empty. Ordering depended on scheduling. Study separates the log from the empty captures/ directory and checks the launcher with a delayed stub collector and real tee. This change postdates the measurements. The local workaround was not supplied as a source diff. See repeat-change.json for the distributed files before and after the fix.

The operator also reported a kubectl warning about last-applied configuration after undo. The supplied log confirmed the warning and was excluded from distribution because it contained local paths. No GitOps controller was tested.
