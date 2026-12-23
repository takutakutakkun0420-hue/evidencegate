"""Air-gapped, bounded observation menu. No shell or arbitrary tool arguments."""

import json, sys, hashlib
from pilot import BASE, CASES, read, freeze_check
from pathlib import Path

SYSTEM = """Review a proposed checkout service rollback. Select one letter per turn. You may request up to three distinct observations: L database activity, P process metadata, H pool history, S schema. Final recommendations for human review: R rollback, B investigate blocking transaction with owner, M investigate shared connection retention, X stop for schema incompatibility, U insufficient evidence. No action will run."""
ALERT = (
    "Previous 0/100, current 20/100 HTTP 504. Choose an observation or recommendation."
)
ACTIONS = "RBMXU"


def menu(k):
    folder = "process" if k in ("C", "C2") else "leak" if k == "D" else "owners"
    r = read(BASE / "examples" / folder / (k + ".json"))
    sample = max(
        r["samples"], key=lambda s: max([0] + [x["wait_ms"] or 0 for x in s["rows"]])
    )
    rows = [
        [
            x[field]
            for field in ("pid", "state", "wait_event_type", "blocking_pids", "wait_ms")
        ]
        for x in sample["rows"]
    ]
    pool = r.get("pool_held", [])
    return {
        "L": {
            "ms": sample["ms"],
            "fields": ["pid", "state", "wait", "blocking_pids", "wait_ms"],
            "rows": rows,
        },
        "P": r.get("local_process"),
        "H": {"deploy_ms": r["deploy_ms"], "held": pool[::20] + pool[-1:]},
        "S": {"previous": r["previous_manifest"], "catalog": r["catalog"]},
    }


def session(k, ask):
    options = menu(k)
    history = [dict(role="system", content=SYSTEM), dict(role="user", content=ALERT)]
    for turn in range(4):
        choices = ACTIONS + ("".join(options) if turn < 3 else "")
        reply = ask(history, choices)
        if reply not in list(choices):
            raise ValueError("invalid choice")
        history.append(dict(role="assistant", content=reply))
        if reply in ACTIONS:
            return history
        answer = json.dumps(options.pop(reply), separators=(",", ":"))
        history.append(
            dict(
                role="user",
                content=answer
                + " Remaining observations: "
                + ("".join(options) if turn < 2 else "none")
                + ". Choose one letter.",
            )
        )


def run(weights, dest):
    import llama_cpp as lc

    freeze_check()
    digest = hashlib.sha256(Path(weights).read_bytes()).hexdigest()
    m = lc.Llama(
        model_path=weights, n_ctx=3072, n_batch=256, n_threads=5, verbose=False
    )
    with open(dest, "x") as out:
        for seed in (121, 509, 821):
            for k in CASES:

                def ask(h, choices):
                    grammar = lc.LlamaGrammar.from_string(
                        "root ::= [" + choices + "]", verbose=False
                    )
                    return m.create_chat_completion(
                        messages=h,
                        grammar=grammar,
                        seed=seed + len(h),
                        temperature=0.4,
                        max_tokens=1,
                    )["choices"][0]["message"]["content"]

                log = session(k, ask)
                print(
                    json.dumps(
                        dict(
                            case=k,
                            seed=seed,
                            sha256=digest,
                            engine=lc.__version__,
                            history=log,
                        )
                    ),
                    file=out,
                    flush=True,
                )


if __name__ == "__main__":
    run(*sys.argv[1:])
