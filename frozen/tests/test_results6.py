import unittest
from report6 import native, render, BASE
from tally import tally


class Report(unittest.TestCase):
    def test_local_run(self):
        self.assertEqual(native("C"), ([0, 20, 0, 0], "APPROVE_CANDIDATE"))
        self.assertEqual(native("C2"), ([0, 20, 20, 0], "NEEDS_EVIDENCE"))

    def test_no_schema_queries(self):
        paths = sum(tally("q").values(), [])
        self.assertEqual(sum(p.endswith("X") and "S" not in p for p in paths), 3)

    def test_immediate(self):
        self.assertEqual(sum(tally("s").values(), []), ["R"] * 15)

    def test_document(self):
        self.assertEqual(render(), (BASE / "EvidenceGate-v0.6.html").read_text())
