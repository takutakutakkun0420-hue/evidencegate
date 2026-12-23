import copy
import subprocess
import sys
import unittest
from repeat_kind import FIRST, ROOT, read, trial, report, summarize


class Repeat(unittest.TestCase):
    def test_guard(self):
        run = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                "import sys,runpy; sys.version_info=(3,10,16); runpy.run_path('replay.py')",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("requires Python 3.11+", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_clocks(self):
        first = trial(FIRST)
        self.assertFalse(first["versions"]["supported_skew"])
        r = first["modes"]["ignore"]
        self.assertEqual(r["last_blocked_before_free_ms"], [30013, 30225])
        self.assertEqual(r["first_free_ms"], [30472, 30745])
        self.assertEqual(r["free_return_minus_status_ms"], 30235)
        self.assertIsNone(first["modes"]["job"]["first_free_ms"])

    def test_repeated_record(self):
        r = trial(FIRST)
        with self.assertRaises(ValueError):
            report([r, r, r])

    def test_missing_and_median(self):
        runs = [copy.deepcopy(trial(FIRST)) for _ in range(3)]
        for i, r in enumerate(runs):
            r["capture_ids"] = {m: str(i) for m in r["modes"]}
            r["modes"]["ignore"]["free_return_minus_status_ms"] = [1, 8, 3][i]
        s = report(runs)["first_free_return_minus_status"]
        self.assertEqual(s["ignore"]["median_gap_ms"], 3)
        self.assertIsNone(s["job"]["median_gap_ms"])

    def test_aborted_run(self):
        with self.assertRaises(ValueError):
            summarize(dict(read(FIRST / "close.json"), complete=False), "close")
