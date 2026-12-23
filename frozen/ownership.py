"""Offline namespace snapshot analysis. Attribution alone cannot authorize a switch."""

from datetime import datetime
from ipaddress import ip_address
import sys, json
from evidencegate import read
from pathlib import Path


def moment(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if not t.tzinfo:
        raise ValueError
    return t


def classify(doc):
    if doc["path"] != "direct":
        return "UNVERIFIED_PATH"
    peer = ip_address(doc["backend"]["client_addr"])
    if peer.is_loopback or peer.is_unspecified or peer.is_multicast:
        return "UNKNOWN"
    items = doc["items"]

    def meta(o):
        m = o["metadata"]
        if not all(
            isinstance(m[f], str) and m[f] for f in ("uid", "namespace", "name")
        ) or m.get("deletionTimestamp"):
            raise ValueError
        return m

    def parent(o):
        (ref,) = [r for r in meta(o)["ownerReferences"] if r.get("controller") is True]
        (match,) = [p for p in items if p["metadata"]["uid"] == ref["uid"]]
        if (
            match["kind"],
            meta(match)["name"],
            meta(match)["namespace"],
            match["apiVersion"],
        ) != (ref["kind"], ref["name"], meta(o)["namespace"], ref["apiVersion"]):
            raise ValueError
        return match

    (pod,) = [
        o
        for o in items
        if o["kind"] == "Pod"
        and o["status"].get("podIP")
        and ip_address(o["status"]["podIP"]) == peer
    ]
    if (
        pod["apiVersion"] != "v1"
        or pod["status"]["phase"] != "Running"
        or pod.get("spec", {}).get("hostNetwork", False) is not False
    ):
        return "UNKNOWN"
    if (
        not moment(pod["status"]["startTime"])
        <= moment(doc["backend"]["backend_start"])
        <= moment(doc["captured_at"])
    ):
        return "UNKNOWN"
    if doc["backend"].get("claimed_uid", meta(pod)["uid"]) != meta(pod)["uid"]:
        return "UID_CONFLICT"
    owner = parent(pod)
    if (owner["kind"], owner["apiVersion"]) == ("Job", "batch/v1"):
        return "JOB"
    if (owner["kind"], owner["apiVersion"]) != ("ReplicaSet", "apps/v1"):
        return "UNKNOWN"
    dep = parent(owner)
    if (dep["kind"], dep["apiVersion"]) != ("Deployment", "apps/v1"):
        return "UNKNOWN"
    target = doc["target"]
    if not all(
        isinstance(target[f], str) and target[f]
        for f in ("deployment_uid", "replicaset_uid")
    ):
        return "UNKNOWN"
    if meta(dep)["uid"] != target["deployment_uid"]:
        return "OTHER_DEPLOYMENT"
    if meta(owner)["uid"] != target["replicaset_uid"]:
        return "OTHER_REPLICA_SET"
    return "TARGET_REPLICA_SET"


def resolve(doc):
    try:
        result = classify(doc)
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
        result = "UNKNOWN"
    return dict(
        attribution=result, decision="NEEDS_EVIDENCE", session_exit_verified=False
    )


if __name__ == "__main__":
    print(json.dumps(resolve(read(Path(sys.argv[1])))))
