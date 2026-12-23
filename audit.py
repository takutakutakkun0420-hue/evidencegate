"""Reproduce the sealed score. The original predictions and labels are never rewritten."""

import hashlib, json, html
from pathlib import Path
from replay import ROOT
from evaluate import check
from evidencegate import read

D = ROOT / "records/holdout"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review():
    check()
    if (
        digest(D / "commitment.sha256")
        != "691271ab3ad2ee77083cea04416124f34fd73260a92b77d4594231873a5a0380"
        or digest(D / "predictions.json")
        != "d6a0e336a91215c6909a28b88617e854c4b8ddff897b2a8a972b48e5f1a20bc0"
    ):
        raise ValueError("checkpoint mismatch")
    for line in (D / "commitment.sha256").read_text().splitlines():
        sha, name = line.split()
        if digest(D / name) != sha:
            raise ValueError(name)
    p, y, inp = [read(D / (n + ".json")) for n in ("predictions", "labels", "inputs")]
    if not len(p) == 12 or not p.keys() == y.keys() == inp.keys():
        raise ValueError("IDs")
    rows = ""
    for k in sorted(p, key=lambda k: p[k] == "APPROVE_CANDIDATE" or not y[k]):
        e = inp[k]["snapshot"]
        old, new = [e[x] / 100 for x in ("old_5xx_bps", "new_5xx_bps")]
        missed = y[k] and p[k] != "APPROVE_CANDIDATE"
        why = []
        if missed:
            if old > 1:
                why.append("Old rate above 1%")
            if e["new_5xx_bps"] - e["old_5xx_bps"] < 500:
                why.append("Gap below 5 points")
        cls = "miss" if missed else "match"
        rows += f'<tr class="{cls}"><th>{html.escape(k)}</th><td>{old:g}%</td><td>{new:g}%</td><td>{"Advance" if y[k] else "Withhold"}</td><td>{dict(NEEDS_EVIDENCE="Defer", APPROVE_CANDIDATE="Advance", REJECT_UNSAFE="Reject")[p[k]]}</td><td>{" / ".join(why) or "Agrees"}</td></tr>'
    return rows


def render():
    return (ROOT / "field/audit.html").read_text().replace("@@CASES@@", review())


if __name__ == "__main__":
    print(render(), end="")
