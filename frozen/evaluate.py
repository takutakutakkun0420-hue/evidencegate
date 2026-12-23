"""Score externally supplied independent cases. Run in two separate phases."""

import hashlib, json, sys
from pathlib import Path
from pilot import BASE, freeze_check, read
from evidencegate import verify


def check():
    freeze_check()
    for name, value in read(BASE / "evaluation/checkpoint6.json").items():
        if hashlib.sha256((BASE / name).read_bytes()).hexdigest() != value:
            raise ValueError("changed " + name)


def predict(inputs):
    check()
    if not isinstance(inputs, dict) or not inputs:
        raise ValueError("empty input")
    predictions = {}
    for uid, row in inputs.items():
        if set(row) != {"plan", "snapshot"}:
            raise ValueError("unexpected field")
        predictions[uid] = verify(row["plan"], row["snapshot"])["decision"]
    return predictions


def matrix(predictions, labels):
    if not labels or set(predictions) != set(labels):
        raise ValueError("unmatched keys")
    totals = dict(TP=0, TN=0, FP=0, FN=0, additional_evidence=0)
    for uid, v in predictions.items():
        if type(labels[uid]) is not bool or v not in (
            "APPROVE_CANDIDATE",
            "NEEDS_EVIDENCE",
            "REJECT_UNSAFE",
        ):
            raise ValueError("bad record")
        yes = v == "APPROVE_CANDIDATE"
        totals[("T" if yes == labels[uid] else "F") + ("P" if yes else "N")] += 1
        totals["additional_evidence"] += v == "NEEDS_EVIDENCE"
    return totals


if __name__ == "__main__":
    mode, source, dest = sys.argv[1:]
    if mode == "predict":
        result = predict(read(Path(source)))
        with open(dest, "x") as f:
            json.dump(result, f, sort_keys=True)
    elif mode == "score":
        print(json.dumps(matrix(read(Path(source)), read(Path(dest)))))
    else:
        raise SystemExit("predict INPUT OUTPUT or score OUTPUT LABELS")
