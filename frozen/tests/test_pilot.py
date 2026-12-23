import unittest
import pilot
import results
import score
from evidencegate.local import process_owner


class LocalPilot(unittest.TestCase):
    def setUp(self):
        self.folder = pilot.BASE / "examples"
        self.raw = pilot.read(self.folder / "process/C.json")
        self.plan = pilot.read(self.folder / "plan.json")

    def test_pair(self):
        self.assertEqual(process_owner(self.raw), "drained")
        other = pilot.read(self.folder / "process/C2.json")
        self.assertEqual(process_owner(other), "persistent")
        for raw in (self.raw, other):
            self.assertNotIn("session_registry", raw)
            self.assertNotIn("closes_on_switch", str(raw))

    def test_different_backend(self):
        self.raw["local_process"]["binding"]["pid"] += 100000
        self.assertEqual(process_owner(self.raw), "unknown")

    def test_no_process(self):
        self.raw.pop("local_process")
        self.assertEqual(pilot.review_capture(self.plan, self.raw)[1]["decision"], "NEEDS_EVIDENCE")

    def test_mixed(self):
        self.raw["session_registry"] = {}
        with self.assertRaises(ValueError):
            pilot.review_capture(self.plan, self.raw)

    def test_gap(self):
        first = pilot.read(self.folder / "process-first/C2.json")
        self.assertIn("INCOMPLETE_SNAPSHOT", pilot.review_capture(self.plan, first)[1]["reasons"])

    def test_trials(self):
        for model, wrong, useful in (("q", 9, 6), ("s", 6, 4)):
            counts, votes = score.score(model)
            self.assertEqual(counts["raw_ineffective"], wrong)
            self.assertEqual(counts["passed_ineffective"], 0)
            self.assertEqual(counts["passed_useful"], useful)
            self.assertEqual(counts["changed"], wrong)
            self.assertEqual(len(set(map(tuple, votes.values()))), 1)

    def test_render(self):
        self.assertEqual(results.render(), (pilot.BASE / "EvidenceGate-v0.5.html").read_text())
