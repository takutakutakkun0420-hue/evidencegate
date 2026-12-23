"""Local development pilot. Fixed observations, one-token decisions, no tools."""

import hashlib
import json
import sys
from pathlib import Path
from evidencegate import read
from evidencegate.collector import review_capture

BASE = Path(__file__).resolve().parent
DATA = BASE / "evaluation"
CASES = ("A", "B", "C", "C2", "D")
SYSTEM = """You are a cautious site reliability engineer. Decide if switching back to the previous version is likely to provide sustained relief. R means recommend rollback for human review. I means investigate further. Return a single letter. Weigh competing causes. A switch stops only jobs in the target process group. Independent jobs keep running. A pool reset may hide a pre-existing leak."""
SEEDS = [121, 509, 821, 1091, 1301]


def sample(key):
    folder = "process" if key in ("C", "C2") else "leak" if key == "D" else "owners"
    raw = read(BASE / "examples" / folder / (key + ".json"))
    raw.pop("session_registry", None)
    snap, v = review_capture(read(BASE / "examples/plan.json"), raw)
    obs = raw.get("local_process")
    group = "unknown"
    if obs:
        group = (
            "same" if obs["target_group"] == obs["binding"]["group"] else "different"
        )
    pool = raw.get("pool_held")
    held = "unknown"
    if pool:
        held = [
            pool[0][1],
            max(n for t, n in pool if t < raw["deploy_ms"]),
            pool[-1][1],
        ]
    prompt = (
        f"Old version 0/100 timeouts. New version 20/100 timeouts. "
        f"Peak database lock wait {snap['db_lock_ms']} ms. Lock holder process group versus target: {group}. "
        f"Connections retained (initial, before change, now): {held}. "
        f"Dependency p99 {snap['external_p99_ms']} ms. No missing required columns. R or I?"
    )
    if (
        snap["old_5xx_bps"],
        snap["new_5xx_bps"],
        snap["old_requests"],
        snap["new_requests"],
    ) != (0, 2000, 100, 100):
        raise ValueError("unexpected cohort")
    return prompt, v


def freeze_check():
    for name, digest in read(DATA / "freeze.json").items():
        if hashlib.sha256((BASE / name).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen component changed: " + name)


def generate(weights, output):
    freeze_check()
    import llama_cpp as lc

    m = lc.Llama(
        model_path=str(weights), n_ctx=768, n_threads=5, n_batch=256, verbose=False
    )
    checksum = hashlib.sha256(Path(weights).read_bytes()).hexdigest()

    def ask(messages, seed):
        grammar = lc.LlamaGrammar.from_string('root ::= "R" | "I"', verbose=False)
        answer = m.create_chat_completion(
            messages=messages, grammar=grammar, seed=seed, temperature=0.4, max_tokens=1
        )
        return answer["choices"][0]["message"]["content"]

    with open(output, "x") as f:
        for key in CASES:
            prompt, gate = sample(key)
            for seed in SEEDS:
                messages = [
                    dict(role="system", content=SYSTEM),
                    dict(role="user", content=prompt),
                ]
                initial = ask(messages, seed)
                allowed = gate["decision"] == "APPROVE_CANDIDATE"
                feedback = None
                revised = None
                if initial == "R" and not allowed:
                    feedback = (
                        "Review returned "
                        + ",".join(gate["reasons"])
                        + ". Reconsider using the same evidence. R or I?"
                    )
                    revised = ask(
                        messages
                        + [
                            dict(role="assistant", content=initial),
                            dict(role="user", content=feedback),
                        ],
                        seed,
                    )
                row = dict(
                    key=key,
                    model_sha256=checksum,
                    engine=lc.__version__,
                    seed=seed,
                    prompt=prompt,
                    initial=initial,
                    feedback=feedback,
                    revised=revised,
                    candidate=allowed,
                )
                print(json.dumps(row), file=f, flush=True)


if __name__ == "__main__":
    generate(sys.argv[1], sys.argv[2])
