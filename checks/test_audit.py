import unittest, io, tempfile
from unittest.mock import patch
from pathlib import Path
from collections import Counter
import audit
from audit import ROOT, D, read
from evidencegate import verify
from evidencegate.pair import schema_check
from field import hosted


class Evidence(unittest.TestCase):
    def test_review(self):
        self.assertEqual(
            audit.render(), (ROOT / "EvidenceGate-Review.html").read_text()
        )

    def test_counts(self):
        p = read(D / "predictions.json")
        y = read(D / "labels.json")
        self.assertEqual(
            Counter(p.values()),
            dict(NEEDS_EVIDENCE=9, APPROVE_CANDIDATE=2, REJECT_UNSAFE=1),
        )
        self.assertEqual(
            Counter((p[k], y[k]) for k in p),
            {
                ("NEEDS_EVIDENCE", True): 4,
                ("NEEDS_EVIDENCE", False): 5,
                ("REJECT_UNSAFE", False): 1,
                ("APPROVE_CANDIDATE", True): 2,
            },
        )

    def test_writer(self):
        base = ROOT / "frozen/examples"
        reason, cols = schema_check(read(base / "pair/schema.json"))
        v = verify(
            read(base / "plan.json"),
            dict(read(base / "EG-005.json"), omitted_mandatory_columns=cols),
        )
        self.assertEqual(v["decision"], "REJECT_UNSAFE")
        self.assertEqual(v["reasons"], [reason])

    def test_budget(self):
        self.assertTrue(hosted.allowed(hosted.LIMIT - hosted.RESERVE))
        self.assertFalse(hosted.allowed(hosted.LIMIT - hosted.RESERVE + 1))

    def test_dry(self):
        with (
            patch.object(hosted, "request", side_effect=AssertionError),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            hosted.dry()

    def test_mock(self):
        def ask(m, h, key):
            return dict(
                model=m,
                usage=dict(prompt_tokens=300, completion_tokens=1),
                choices=[
                    dict(
                        finish_reason="stop",
                        message=dict(content=["L", "P", "H", "U"][len(h) // 2 - 1]),
                    )
                ],
            )

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(hosted, "ROOT", Path(tmp)),
            patch.dict("os.environ", OPENAI_API_KEY="offline-test"),
            patch.object(hosted, "request", side_effect=ask) as post,
        ):
            hosted.live()
            self.assertEqual(post.call_count, 120)
            with self.assertRaises(FileExistsError):
                hosted.live()
            self.assertEqual(post.call_count, 120)

    def test_no_funds(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(hosted, "ROOT", Path(tmp)),
            patch.dict("os.environ", OPENAI_API_KEY="offline-test"),
            patch.object(hosted, "LIMIT", 1),
            patch.object(hosted, "request", side_effect=AssertionError),
        ):
            with self.assertRaises(RuntimeError):
                hosted.live()
