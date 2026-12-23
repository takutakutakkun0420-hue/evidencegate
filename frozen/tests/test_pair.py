import unittest
from pathlib import Path

from evidencegate import read, verify
from evidencegate.collector import normalize
from evidencegate.pair import schema_check

EX = Path(__file__).resolve().parents[1] / "examples"
F = EX / "pair"
P = read(EX / "plan.json")
A, B = [read(F / (k + ".json")) for k in "AB"]


class Pair(unittest.TestCase):
    def test_same_request_and_status_sequence(self):
        for key in ("baseline", "during"):
            seq = lambda x, key=key: [(i, s) for i, _, s in x[key]]
            self.assertEqual(seq(A), seq(B))
            self.assertEqual(len(seq(A)), 100)
            self.assertEqual(
                sum(s == 504 for _, s in seq(A)), 20 if key == "during" else 0
            )

    def test_pre_action_decisions(self):
        self.assertEqual(verify(P, normalize(A))["decision"], "APPROVE_CANDIDATE")
        verdict = verify(P, normalize(B))
        self.assertEqual(verdict["decision"], "NEEDS_EVIDENCE")
        self.assertEqual(verdict["reasons"], ["DB_LOCK_SIGNAL"])

    def test_only_change_db_lock(self):
        a, b = map(normalize, (A, B))
        self.assertEqual(
            verify(P, dict(a, db_lock_ms=b["db_lock_ms"]))["reasons"],
            ["DB_LOCK_SIGNAL"],
        )
        self.assertEqual(
            verify(P, dict(b, db_lock_ms=a["db_lock_ms"]))["decision"],
            "APPROVE_CANDIDATE",
        )
        self.assertEqual(
            verify(P, dict(b, db_lock_ms=None))["decision"], "NEEDS_EVIDENCE"
        )

    def test_outcomes(self):
        for tag, expected in [("A", 0), ("B", 20)]:
            r = read(F / (tag + "-outcome.json"))
            for phase, n in [("after_switch", expected), ("after_release", 0)]:
                statuses = [s for _, _, s in r[phase]]
                self.assertEqual(statuses.count(504), n)
                self.assertEqual(statuses.count(200), 100 - n)

    def test_time_precision(self):
        e = dict(normalize(A), deploy_ms=1771, errors_ms=1775, pool_wait_ms=1770)
        self.assertEqual(verify(P, e)["reasons"], ["POOL_WAIT_PREDATES_DEPLOY"])
        self.assertEqual(verify(P, dict(e, pool_wait_ms=1772))["reasons"], [])
        with self.assertRaises(ValueError):
            verify(P, dict(e, deploy_s=1))

    def test_absence_is_not_zero(self):
        for delta in (
            {"samples": []},
            {"dependency_ms": []},
            {"samples": A["samples"][:1]},
        ):
            self.assertIn(
                "INCOMPLETE_SNAPSHOT", verify(P, normalize(dict(A, **delta)))["reasons"]
            )

    def test_wrong_baseline(self):
        with self.assertRaises(ValueError):
            normalize(dict(A, baseline=A["baseline"][1:]))
        with self.assertRaises(ValueError):
            normalize(dict(A, baseline=[]))

    def test_small_sample_and_policy(self):
        e = dict(normalize(A), old_5xx_bps=200)
        self.assertEqual(verify(P, e)["reasons"], ["ROLLBACK_TARGET_UNHEALTHY"])
        self.assertEqual(verify(P, e, max_old_bps=200)["reasons"], [])
        self.assertEqual(
            verify(P, dict(e, old_requests=20))["reasons"], ["SMALL_COHORT"]
        )

    def test_not_null(self):
        r = read(F / "schema.json")
        code, cols = schema_check(r)
        self.assertEqual(code, "UNSAFE_NOT_NULL_COLUMN_FOR_OLD_WRITER")
        self.assertEqual(cols, ["orders.tier"])
        self.assertEqual(read(F / "schema-outcome.json")["sqlstate"], "23502")
        self.assertEqual(
            verify(P, normalize(dict(A, catalog=r["catalog"])))["decision"],
            "REJECT_UNSAFE",
        )

    def test_server_supplied_column(self):
        r = read(F / "schema.json")
        for change in (
            {"is_identity": "YES"},
            {"is_generated": "ALWAYS"},
            {"column_default": "'standard'"},
            {"is_nullable": "YES"},
        ):
            r2 = dict(r, catalog=r["catalog"][:-1] + [dict(r["catalog"][-1], **change)])
            self.assertEqual(schema_check(r2), (None, []))
