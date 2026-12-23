"""Offline rollback proposal review. No execution capability."""

import argparse
import json
import sys
from pathlib import Path

from .core import EXIT, verify


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def read(path):
    data = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return json.loads(data, object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="cmd")
    sub.add_parser("demo")
    check = sub.add_parser("verify")
    check.add_argument("--proposal", required=True)
    check.add_argument("--evidence", required=True)
    replay = sub.add_parser("replay")
    replay.add_argument("--proposal", required=True)
    replay.add_argument("--capture", required=True)
    args = parser.parse_args()
    try:
        if args.cmd == "demo":
            folder = Path(__file__).resolve().parents[1] / "examples"
            p = read(folder / "plan.json")
            for case in ("EG-001", "EG-004", "EG-005"):
                v = verify(p, read(folder / (case + ".json")))
                print(
                    case, v["decision"], ", ".join(v["reasons"]) or "human review only"
                )
            return 0
        if args.cmd == "replay":
            from .collector import review_capture

            if args.proposal == args.capture == "-":
                raise ValueError("only one input may use stdin")
            snapshot, v = review_capture(read(args.proposal), read(args.capture))
            print(json.dumps({"snapshot": snapshot, "verdict": v}, indent=2))
            return EXIT[v["decision"]]
        if args.proposal == args.evidence == "-":
            raise ValueError("only one input may use stdin")
        v = verify(read(args.proposal), read(args.evidence))
        print(json.dumps(v, indent=2))
        return EXIT[v["decision"]]
    except (OSError, ValueError, RecursionError) as err:
        print(json.dumps({"error": str(err)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
