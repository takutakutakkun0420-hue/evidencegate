import json, unittest, sys, tempfile
from pathlib import Path
from unittest.mock import patch
from replay import ROOT, data, observe, render
from field import kind_lab as kl
from evaluate import check


class Field(unittest.TestCase):
    def test_freeze(self):
        check()

    def test_grace(self):
        for a, b, end, kill in data()[1]:
            self.assertGreaterEqual(kill, 3000)
            self.assertGreaterEqual(a, kill)
            self.assertGreaterEqual(b, kill)

    def test_job(self):
        for a, b, end, kill in data()[2]:
            self.assertGreaterEqual(end, 3000)
            self.assertEqual((a, b, kill), (None, None, None))

    def test_retained(self):
        for a, b, end, kill in data()[3]:
            self.assertLess(a, end)
            self.assertIsNone(b)
            self.assertGreaterEqual(end, 3000)

    def test_duplicate(self):
        rows = list(
            map(json.loads, (ROOT / "records/local.jsonl").read_text().splitlines())
        )
        with self.assertRaises(ValueError):
            observe(rows + rows)

    def test_html(self):
        self.assertEqual(render(), (ROOT / "EvidenceGate-Field.html").read_text())
        self.assertNotIn("\u3000", render())

    def test_job_template(self):
        spec = kl.job("image")["spec"]["template"]["spec"]
        self.assertFalse(spec["automountServiceAccountToken"])
        self.assertEqual(spec["restartPolicy"], "Never")

    def test_kind_fixture(self):
        self.assertEqual(kl.pod("ignore", "image")["terminationGracePeriodSeconds"], 30)

    def test_no_tools(self):
        with patch("shutil.which", return_value=None), patch.object(kl, "run") as run:
            with self.assertRaises(SystemExit):
                kl.main(Path("unused"))
            run.assert_not_called()

    def test_remote_engine(self):
        with (
            patch("shutil.which", return_value="found"),
            patch.dict("os.environ", DOCKER_HOST="ssh://remote"),
            patch.object(kl, "run") as run,
        ):
            with self.assertRaises(SystemExit):
                kl.main(Path("unused"))
            run.assert_not_called()

    @patch("builtins.print", lambda *args, **kwargs: None)
    def test_isolation(self):
        calls = []

        def fake(args, *rest, **kwargs):
            calls.append(args)
            return "unix:///local" if args[1] == "context" else "{}"

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("shutil.which", return_value="found"),
            patch.dict("os.environ", DOCKER_HOST=""),
            patch.object(kl, "run", side_effect=fake),
            patch.object(kl, "experiment", side_effect=RuntimeError),
        ):
            with self.assertRaises(RuntimeError):
                kl.main(Path(tmp) / "out")
        name = next(a for a in calls if a[:3] == ["kind", "create", "cluster"])[4]
        self.assertIn(["kind", "delete", "cluster", "--name", name], calls)
        for a in calls:
            if a[0] == "kubectl":
                self.assertIn("--kubeconfig", a)
                self.assertEqual(a[a.index("--context") + 1], "kind-" + name)
