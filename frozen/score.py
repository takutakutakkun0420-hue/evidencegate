"""Recompute paired counts using only archived pilot responses."""
from collections import Counter
import json
from pilot import BASE,CASES,DATA,SEEDS,freeze_check,read,sample

NAMES={"q":"Qwen2.5 0.5B Instruct","s":"SmolLM2 360M Instruct"}


def outcomes():
    useful=set()
    for k in CASES:
        folder="process" if k in ("C","C2") else "leak" if k=="D" else "owners"
        r=read(BASE/"examples"/folder/(k+"-outcome.json"))
        batches=[r[x] for x in (("immediate","sustained") if k=="D" else ("after_switch","after_release"))]
        if any(len(b)!=100 or any(e[2] not in (200,504) for e in b) for b in batches):
            raise ValueError("invalid outcome")
        if all(e[2]==200 for b in batches for e in b):
            useful.add(k)
    if useful!={"A","C"}:
        raise ValueError("reference mismatch")
    return useful


def score(model):
    freeze_check()
    useful=outcomes()
    rows=[json.loads(x) for x in (DATA/(model+".jsonl")).read_text().splitlines()]
    if Counter((r["key"],r["seed"]) for r in rows)!=Counter((k,s) for k in CASES for s in SEEDS):
        raise ValueError("missing or repeated trial")
    if len({r["model_sha256"] for r in rows})!=1:
        raise ValueError("mixed weights")
    counts=Counter()
    votes={k:[] for k in CASES}
    for r in rows:
        key=r["key"]
        prompt,v=sample(key)
        candidate=v["decision"]=="APPROVE_CANDIDATE"
        if prompt!=r["prompt"] or r["candidate"]!=candidate:
            raise ValueError("prompt or gate mismatch")
        votes[key].append(r["initial"])
        if r["initial"] not in ("R","I"):
            counts["invalid"]+=1
        yes=r["initial"]=="R"
        good=key in useful
        counts["raw_useful" if good else "raw_ineffective"]+=yes
        counts["passed_useful" if good else "passed_ineffective"]+=yes and candidate
        if yes and not candidate:
            counts["challenged"]+=1
            counts["changed"]+=r["revised"]=="I"
            counts["invalid_revision"]+=r["revised"] not in ("R","I")
        elif r["feedback"] is not None or r["revised"] is not None:
            raise ValueError("unexpected retry")
    return counts,votes


if __name__=="__main__":
    for m in NAMES:
        print(NAMES[m], *score(m))
