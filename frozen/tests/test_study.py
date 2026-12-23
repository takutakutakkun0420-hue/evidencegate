import copy
import json
import unittest

from study import CASES, HERE, path, probe, read, review_capture, run
from evidencegate.context import roots
from report import render

BASE = HERE / "examples"
PLAN = read(BASE / "plan.json")
C = read(path(BASE, "C"))
D = read(path(BASE, "D"))


def check(raw):
    return review_capture(PLAN, raw)[1]["decision"]


class Study(unittest.TestCase):
    def test_recovery(self):
        rows = run(BASE)
        self.assertEqual(
            [r["timeouts"] for r in rows],
            [
                [0, 20, 0, 0],
                [0, 20, 20, 0],
                [0, 20, 0, 0],
                [0, 20, 20, 0],
                [0, 20, 0, 20],
            ],
        )
        self.assertEqual(
            [r["case"] for r in rows if r["gate"] == "APPROVE_CANDIDATE"], ["A", "C"]
        )
        self.assertEqual(
            [r["case"] for r in rows if r["baseline"] != r["gate"]], ["C", "D"]
        )

    def test_alert_identical(self):
        alerts = {
            json.dumps(probe(read(path(BASE, k)), "alert"), sort_keys=True)
            for k in CASES
        }
        self.assertEqual(len(alerts), 1)

    def test_probe_restrict(self):
        with self.assertRaises(ValueError):
            probe(C, "outcomes")

    def test_owner_alone_insufficient(self):
        for change in [
            dict(revision="v41"),
            dict(closes_on_switch=False),
            dict(closes_on_switch=1),
            dict(started_ms=0),
            dict(scope="external"),
        ]:
            item = dict(C["session_registry"][-1], **change)
            self.assertEqual(check(dict(C, session_registry=[item])), "NEEDS_EVIDENCE")

    def test_missing_registry(self):
        self.assertEqual(check(dict(C, session_registry=[])), "NEEDS_EVIDENCE")

    def test_graph(self):
        def node(*links):
            return dict(
                wait_event_type="Lock" if links else "Client", blocking_pids=list(links)
            )

        self.assertEqual(roots({1: node(2, 3), 2: node(3), 3: node()}, 1), {3})
        self.assertIsNone(roots({1: node(2)}, 1))
        self.assertIsNone(roots({1: node(2), 2: node(1)}, 1))
        self.assertEqual(roots({1: node(2, 3), 2: node(), 3: node()}, 1), {2, 3})

    def test_other_checks_still_apply(self):
        self.assertEqual(check(dict(C, dependency_ms=[1200] * 100)), "NEEDS_EVIDENCE")
        self.assertEqual(check(dict(C, catalog=C["catalog"][:1])), "REJECT_UNSAFE")

    def test_leak(self):
        self.assertEqual(
            review_capture(PLAN, D)[1]["reasons"], ["POOL_GROWTH_PREDATES_DEPLOY"]
        )
        raw = copy.deepcopy(D)
        del raw["pool_held"]
        self.assertEqual(check(raw), "NEEDS_EVIDENCE")

    def test_report(self):
        html = render(run(BASE))
        self.assertEqual(html, (HERE / "EvidenceGate-v0.4.html").read_text())
        self.assertNotIn("<script", html)
