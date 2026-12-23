import unittest, copy
from ownership import resolve
from pilot import BASE, read


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.doc = read(BASE / "evaluation/pod.json")

    def check(self, expected="UNKNOWN"):
        r = resolve(self.doc)
        self.assertEqual(r["attribution"], expected)
        self.assertEqual(r["decision"], "NEEDS_EVIDENCE")

    def test_target(self):
        self.check("TARGET_REPLICA_SET")

    def test_job(self):
        self.doc = read(BASE / "evaluation/job.json")
        self.check("JOB")

    def test_nat(self):
        self.doc["path"] = "proxy"
        self.check("UNVERIFIED_PATH")

    def test_claim(self):
        self.doc["backend"]["claimed_uid"] = "fake"
        self.check("UID_CONFLICT")

    def test_ip_reuse(self):
        self.doc["items"][0]["status"]["startTime"] = "2026-12-10T00:00:30Z"
        self.check()

    def test_duplicate_ip(self):
        self.doc["items"].append(copy.deepcopy(self.doc["items"][0]))
        self.check()

    def test_missing(self):
        self.doc["items"].pop()
        self.check()

    def test_terminating(self):
        self.doc["items"][0]["metadata"]["deletionTimestamp"] = self.doc["captured_at"]
        self.check()

    def test_namespace(self):
        self.doc["items"][1]["metadata"]["namespace"] = "wrong"
        self.check()

    def test_host(self):
        self.doc["items"][0]["spec"] = {"hostNetwork": True}
        self.check()

    def test_other(self):
        self.doc["target"]["replicaset_uid"] = "other"
        self.check("OTHER_REPLICA_SET")
