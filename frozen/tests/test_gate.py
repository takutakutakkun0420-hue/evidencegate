import json
import subprocess
import sys
import unittest
from pathlib import Path

from evidencegate import OBS, read, verify

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
P = read(EX / "plan.json")
GOOD = read(EX / "EG-005.json")


class Review(unittest.TestCase):
    def test_cli_cases(self):
        for case, code, decision in [
            ("EG-001", 10, "NEEDS_EVIDENCE"), ("EG-004", 20, "REJECT_UNSAFE"),
            ("EG-005", 0, "APPROVE_CANDIDATE")]:
            with self.subTest(case=case):
                proc = subprocess.run([sys.executable, "-B", str(ROOT / "evidencegate.py"),
                    "verify", "--proposal", "-", "--evidence", str(EX / (case+".json"))],
                    input=json.dumps(P), text=True, capture_output=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["decision"], decision)

    def test_missing(self):
        for field in OBS:
            with self.subTest(field=field):
                partial = GOOD.copy()
                del partial[field]
                self.assertEqual(verify(P, partial)["decision"], "NEEDS_EVIDENCE")
                self.assertIn(field, verify(P, dict(GOOD, **{field: None}))["missing_fields"])

    def test_conflicts_one_at_a_time(self):
        for field, value in dict(pool_wait_s=599, errors_s=599, db_lock_ms=500,
            external_p99_ms=1000, old_requests=99, new_requests=99,
            new_5xx_bps=509).items():
            with self.subTest(field=field):
                self.assertEqual(verify(P, dict(GOOD, **{field:value}))["decision"], "NEEDS_EVIDENCE")

    def test_thresholds(self):
        edge = dict(GOOD, pool_wait_s=600, errors_s=900, db_lock_ms=499,
                    external_p99_ms=999, old_requests=100, new_requests=100, new_5xx_bps=510)
        self.assertEqual(verify(P, edge)["decision"], "APPROVE_CANDIDATE")

    def test_schema_precedence(self):
        result = verify(P, dict(read(EX / "EG-004.json"), db_lock_ms=None))
        self.assertEqual(result["decision"], "REJECT_UNSAFE")
        self.assertEqual(result["absent_columns"], ["orders.total"])

    def test_mismatched_target(self):
        for key in ("current", "rollback_to", "service"):
            with self.assertRaises(ValueError):
                verify(P, dict(GOOD, **{key:"different"}))

    def test_relabel(self):
        self.assertEqual(verify(P, GOOD), verify(dict(P,service="other"), dict(GOOD,service="other")))

    def test_bad_values(self):
        for invalid in [dict(db_lock_ms=False), dict(old_requests=-1), dict(new_5xx_bps=10001),
                        dict(required_columns=[]), dict(expected_result="pass")]:
            with self.assertRaises(ValueError):
                verify(P, dict(GOOD, **invalid))

    def test_proposal_cannot_supply_observations(self):
        with self.assertRaises(ValueError):
            verify(dict(P, db_lock_ms=0), GOOD)

    def test_duplicate_key(self):
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "evidencegate.py"), "verify",
            "--proposal", "-", "--evidence", str(EX / "EG-005.json")],
            input='{"action":"wrong","action":"rollback"}', text=True, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("duplicate field", proc.stderr)
