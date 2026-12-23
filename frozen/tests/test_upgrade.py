import unittest
from pathlib import Path
from evidencegate import read, verify
from evidencegate.collector import normalize

EX = Path(__file__).resolve().parents[1] / "examples"
P = read(EX / "plan.json")
GOOD = read(EX / "EG-005.json")
RAW = read(EX / "lock-capture.json")


class Upgrade(unittest.TestCase):
    def test_both_broken(self):
        v = verify(P, dict(GOOD, old_5xx_bps=9000, new_5xx_bps=9600))
        self.assertEqual(v["decision"], "NEEDS_EVIDENCE")
        self.assertEqual(v["reasons"], ["ROLLBACK_TARGET_UNHEALTHY"])

    def test_target_boundary(self):
        for rate, expected in [(100,"APPROVE_CANDIDATE"),(101,"NEEDS_EVIDENCE")]:
            self.assertEqual(verify(P,dict(GOOD,old_5xx_bps=rate))["decision"], expected)

    def test_replay(self):
        e = normalize(RAW)
        self.assertEqual((e["old_requests"],e["new_requests"]), (100,100))
        self.assertTrue(all(r["status"] == 504 for r in RAW["http"]))
        self.assertEqual((RAW["baseline_status"],RAW["recovery_status"]), (200,200))
        self.assertGreater(e["db_lock_ms"], 500)
        self.assertIsNone(e["external_p99_ms"])
        v = verify(P,e)
        self.assertEqual(v["decision"], "NEEDS_EVIDENCE")
        self.assertIn("DB_LOCK_SIGNAL", v["reasons"])
        self.assertIn("ROLLBACK_TARGET_UNHEALTHY", v["reasons"])
        self.assertIn("POOL_WAIT_PREDATES_DEPLOY", v["reasons"])

    def test_catalog_diff(self):
        v = verify(P, normalize(dict(RAW,catalog=RAW["catalog"][:1])))
        self.assertEqual(v["decision"], "REJECT_UNSAFE")
        self.assertEqual(v["absent_columns"], ["orders.total"])

    def test_missing_db_sample(self):
        self.assertIsNone(normalize(dict(RAW,activity=[]))["db_lock_ms"])

    def test_invalid_capture(self):
        for change in (dict(http=[dict(ms=-5,revision="v41",status=200)]),
                       dict(previous_manifest=dict(revision="wrong",columns=["x"]))):
            with self.assertRaises(ValueError):
                normalize(dict(RAW,**change))
