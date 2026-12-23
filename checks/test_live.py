import json
import unittest
from pathlib import Path
from field import kind_lab as lab

ROOT = Path(__file__).resolve().parents[1]


class StopAfterApply(Exception):
    pass


class LiveRecord(unittest.TestCase):
    def test_real_apply_payloads_keep_selector(self):
        for mode in ("close", "ignore", "job"):
            with self.subTest(mode=mode):
                specs = []

                def client(*args, body=None):
                    if "get" in args:
                        return json.dumps(
                            {
                                "metadata": {
                                    "annotations": {
                                        "deployment.kubernetes.io/revision": "1"
                                    }
                                }
                            }
                        )
                    if "apply" in args:
                        obj = json.loads(body)
                        if obj["kind"] == "Deployment":
                            specs.append(obj["spec"])
                            if len(specs) == 2:
                                raise StopAfterApply
                    return ""

                with self.assertRaises(StopAfterApply):
                    lab.experiment(client, "local:test", None, mode)
                for spec in specs:
                    self.assertEqual(spec["selector"], {"matchLabels": {"app": "api"}})
                self.assertNotEqual(specs[0]["template"], specs[1]["template"])
                self.assertEqual(
                    specs[1]["template"]["metadata"]["labels"]["build"], "next"
                )

    def test_recorded_probes(self):
        for name, expected in {
            "close": (165, 551, 322, 692, 1467),
            "ignore": (96, 510, 30225, 30745, 31388),
            "job": (99, 554, 5758, None, 1065),
        }.items():
            d = json.loads((ROOT / "records/kind-live" / (name + ".json")).read_text())
            self.assertIs(d["complete"], True)
            self.assertIs(d["baseline_free"], False)
            self.assertEqual(d["ownership"], lab.resolve(d["snapshot"]))
            rows = d["samples"]
            last = -1
            for start, end, present, free, checked, state in rows:
                self.assertTrue(last <= start <= end <= checked)
                last = checked
            self.assertEqual(
                (
                    d["undo_return_ms"],
                    d["rollout_status_ms"],
                    max(r[1] for r in rows if not r[3]),
                    next((r[1] for r in rows if r[3]), None),
                    next(r[4] for r in rows if r[5] == "gone"),
                ),
                expected,
            )
            if name == "job":
                self.assertEqual(d["cleanup_probe"], [False, True])
                self.assertGreater(d["cleanup_start_ms"], last)
            if name == "ignore":
                self.assertTrue(any(r[0] > 30000 and not r[3] for r in rows))
