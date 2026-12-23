from evaluate import matrix, predict, check
from pilot import BASE, read, CASES
from pull import session
import unittest


class Eval(unittest.TestCase):
    def test_check(self):
        check()

    def test_matrix(self):
        self.assertEqual(
            matrix(
                dict(a="NEEDS_EVIDENCE", b="APPROVE_CANDIDATE"), dict(a=True, b=False)
            ),
            dict(TP=0, TN=0, FP=1, FN=1, additional_evidence=1),
        )

    def test_bad(self):
        with self.assertRaises(ValueError):
            matrix({"a": "NO"}, {"a": True})

    def test_no_label(self):
        with self.assertRaises(ValueError):
            predict({"a": dict(plan={}, snapshot={}, label=True)})

    def test_predict(self):
        r = read(BASE / "examples/EG-005.json")
        self.assertEqual(
            predict({"a": dict(plan=read(BASE / "examples/plan.json"), snapshot=r)}),
            {"a": "APPROVE_CANDIDATE"},
        )

    def test_prompt(self):
        prompts = []
        for k in CASES:
            moves = iter("LPHU")
            h = session(k, lambda h, c: next(moves))
            prompts.append(h[:2])
            for hint in [
                "session_registry",
                "closes_on_switch",
                "APPROVE_CANDIDATE",
                "lock_owner_policy",
                "after_release",
            ]:
                self.assertNotIn(hint, str(h))
        self.assertTrue(all(p == prompts[0] for p in prompts))

    def test_limit(self):
        with self.assertRaises(ValueError):
            session("A", lambda h, c: "P")
