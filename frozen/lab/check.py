"""Verify the specific signals in a fresh lab run, beyond checking the exit code."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evidencegate import read, verify
from evidencegate.collector import normalize

raw = read(sys.argv[1])
v = verify(read("examples/plan.json"), normalize(raw))
expected = {"DB_LOCK_SIGNAL", "POOL_WAIT_PREDATES_DEPLOY", "ROLLBACK_TARGET_UNHEALTHY"}
if v["decision"] != "NEEDS_EVIDENCE" or not expected.issubset(v["reasons"]):
    raise SystemExit("Missing lock, timing or target-health signal")
print("EG-001 replay checks passed")
