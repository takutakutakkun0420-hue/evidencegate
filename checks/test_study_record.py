import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from repeat_kind import ROOT, FIRST, read, report, trial, MODES


class Study(unittest.TestCase):
    def test_first_and_summary(self):
        data = read(ROOT / "records/summary.json")
        runs = data["runs"]
        self.assertEqual(trial(FIRST), runs[0])
        self.assertEqual(
            report(runs)["first_free_return_minus_status"],
            data["first_free_return_minus_status"],
        )
        self.assertEqual(data["original_check"], "Byte-identical")
        for r in runs:
            for m in MODES:
                d = r["modes"][m]
                self.assertEqual(
                    d["owner"], "JOB" if m == "job" else "TARGET_REPLICA_SET"
                )
                self.assertLessEqual(d["undo_ms"], d["status_ms"])
                a, b = d["last_blocked_before_free_ms"]
                self.assertLessEqual(a, b)
                if m == "job":
                    self.assertIsNone(d["first_free_ms"])
                    self.assertIsNone(d["free_return_minus_status_ms"])
                    self.assertLess(d["first_gone_return_ms"], a)
                    self.assertLess(b, d["cleanup_start_ms"])
                    self.assertEqual(d["cleanup_probe"], [False, True])
                else:
                    start, end = d["first_free_ms"]
                    self.assertTrue(b <= start <= end)
                    self.assertEqual(
                        end - d["status_ms"], d["free_return_minus_status_ms"]
                    )
                    if m == "close":
                        self.assertTrue(start <= d["status_ms"] <= end)
                    else:
                        self.assertGreater(a, 30000)

    def test_tee_and_launcher(self):
        # Use real bash/tee with a delayed collector and no Docker access.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "run-lab.command").write_bytes(
                (ROOT / "run-lab.command").read_bytes()
            )
            for name in ["docker", "kind", "kubectl", "python3"]:
                p = root / name
                p.write_text("""#!/bin/bash
case "$1" in
 context) echo unix:///test ;;
 -B) if [ "$2" = repeat_kind.py ]; then
     sleep 0.1
     test -d "$3" && test -z "$(ls -A "$3")" || exit 12
     echo verified
     fi ;;
esac
""")
                p.chmod(0o700)
            subprocess.run(
                ["bash", "run-lab.command", "--repeat-kind"],
                cwd=root,
                env=dict(
                    os.environ,
                    PATH=tmp + ":" + os.environ["PATH"],
                    DOCKER_HOST="unix:///test",
                ),
                capture_output=True,
                check=True,
            )
            (log,) = root.glob("field-run.*/repeat.log")
            self.assertEqual(log.read_text().strip(), "verified")
            self.assertTrue((log.parent / "captures").is_dir())

    def test_all_raw_records(self):
        data = read(ROOT / "records/summary.json")
        for i in (2, 3):
            self.assertEqual(trial(FIRST / f"trial-{i}"), data["runs"][i-1])

    def test_fractional_backend_time(self):
        from ownership import moment, resolve
        d = read(FIRST / "trial-2/job.json")
        value = d["snapshot"]["backend"]["backend_start"]
        self.assertEqual(moment(value).microsecond, 3230)
        self.assertEqual(resolve(d["snapshot"])["attribution"], "JOB")
