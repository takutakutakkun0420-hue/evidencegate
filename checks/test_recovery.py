import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from recovery.review import assess, load, render
from recovery.study import SAMPLE, archived, report


def evaluate(rows, **changes):
    case = dict(rollout_ms=10, old_pod_gone_ms=15, path="direct", probes=rows)
    return assess({**case, **changes})


class Recovery(unittest.TestCase):
    def test_archive(self):
        results = list(archived())
        self.assertEqual(len(results), 9)
        for mode, _, _, r in results:
            if mode == "ignore":
                self.assertGreaterEqual(r["last_post_rollout_blocked_start_ms"], 29503)
            if mode == "close":
                lo, hi = r["first_free_window_ms"]
                self.assertLess(lo, 0)
                self.assertGreater(hi, 0)
            if mode == "job":
                self.assertTrue(r["blocked_after_observed_pod_exit"])
                self.assertIsNone(r["first_free_window_ms"])

    def test_report_is_current(self):
        self.assertEqual(SAMPLE.read_text(encoding="utf8"), report())

    def test_no_post_sample(self):
        for p in ([], [[1, 11, "free"]], [[10, 12, "blocked"]], [[1, 9, "free"]]):
            self.assertEqual(evaluate(p)["decision"], "INSUFFICIENT")

    def test_block_then_free(self):
        result = evaluate([[11, 12, "blocked"], [13, 14, "free"]])
        self.assertEqual(result["decision"], "ROW_FREE_AT_LAST_SAMPLE")
        self.assertEqual(result["business_recovery"], "UNVERIFIED")
        self.assertEqual(result["last_post_rollout_blocked_start_ms"], 1)

    def test_recurrence(self):
        rows = [[11, 12, "free"], [18, 19, "blocked"]]
        self.assertTrue(evaluate(rows)["post_rollout_reblocked"])
        self.assertEqual(evaluate(rows + [[20, 21, "free"]])["decision"], "RECHECK")

    def test_gap(self):
        rows = [[11, 12, "unknown"]]
        self.assertEqual(evaluate(rows)["decision"], "INSUFFICIENT")
        self.assertEqual(evaluate(rows + [[13, 14, "free"]])["decision"], "RECHECK")

    def test_exit_overlap(self):
        for gone in (None, 15, 16):
            self.assertFalse(evaluate([[15, 17, "blocked"]], old_pod_gone_ms=gone)
                             ["blocked_after_observed_pod_exit"])

    def test_pool(self):
        for path in ("managed", "pgbouncer-session", "pgbouncer-transaction", "unknown"):
            r = evaluate([[16, 17, "blocked"]], path=path)
            self.assertEqual(r["owner"], "UNVERIFIED")
            self.assertIn("Peer IP", render(r, "Observation"))

    def test_forbidden(self):
        for changes in ({"sql": "x"}, {"path": "secret"}, {"rollout_ms": True},
                        {"old_pod_gone_ms": -1}, {"path": []}):
            with self.assertRaises(ValueError):
                evaluate([], **changes)

    def test_bad_intervals(self):
        for rows in ([[2, 1, "free"]], [[1, 3, "free"], [2, 4, "blocked"]],
                     [[1, 2, "ok"]], [[0, 1, "unknown"]] * 513):
            with self.assertRaises(ValueError):
                evaluate(rows)

    def test_bad_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            for data in (b'{"a":1,"a":2}', b' ' * 65537, b'\xff'):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    load(path)

    def test_no_echo(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            path.write_text('{"extra":"PRIVATE_SENTINEL"}')
            run = subprocess.run([sys.executable, "-B", str(SAMPLE.parent / "review.py"),
                                  str(path)], capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, b"")
            self.assertNotIn(b"PRIVATE_SENTINEL", run.stderr)

    def test_brief_matches_probes(self):
        brief = SAMPLE.with_name("EvidenceGate-Rollback-Brief.html").read_text(encoding="utf8")
        self.assertEqual(brief.count("<details"), 3)
        self.assertNotIn("<script", brief)
        for _, _, _, r in archived():
            if r["first_free_window_ms"]:
                lo, hi = r["first_free_window_ms"]
                self.assertIn(f"{lo:+,} → {hi:+,}", brief)
            if r["last_post_rollout_blocked_start_ms"]:
                self.assertIn(f"{r['last_post_rollout_blocked_start_ms']:+,}", brief)

    def test_free_before_or_ending_at_boundary(self):
        r = evaluate([[0, 4, "free"], [5, 10, "free"], [12, 13, "blocked"]])
        self.assertIsNone(r["first_free_window_ms"])
        self.assertFalse(r["possible_reblock"])

    def test_crossing_free_then_blocked(self):
        r = evaluate([[8, 12, "free"], [16, 18, "blocked"]])
        self.assertTrue(r["possible_reblock"])
        self.assertFalse(r["post_rollout_reblocked"])
        self.assertEqual(r["decision"], "BLOCKED_AT_LAST_SAMPLE")
        self.assertEqual(r["first_free_window_ms"], [-2, 2])

    def test_crossing_block_is_not_persistence(self):
        r = evaluate([[8, 20, "blocked"]])
        self.assertEqual(r["boundary_observation"], "blocked")
        self.assertTrue(r["block_overlaps_exit"])
        self.assertFalse(r["blocked_after_observed_pod_exit"])
        self.assertEqual(r["decision"], "INSUFFICIENT")
        self.assertIn("Boundary probe", render(r, "Example"))

    def test_examples_use_direct_path(self):
        for name in ("before.json", "after.json"):
            self.assertEqual(load(SAMPLE.with_name(name))["path"], "direct")
