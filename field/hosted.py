"""Optional two-model menu study. Default is offline. No retries or provider tools."""

from pathlib import Path
import os, sys, json, http.client, random, itertools
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "frozen"))
from pull import session, CASES
from evaluate import check

# Conservative ceiling for BOTH models. Units are micro-USD per token.
MODELS = ("gpt-4.1-2025-04-14", "gpt-4.1-mini-2025-04-14")
INPUT, OUTPUT = 10000, 64
RESERVE = INPUT * 2 + OUTPUT * 8
LIMIT = min(15000000, 3000 * 1000000 // 220)


def allowed(spent):
    return 0 <= spent and spent + RESERVE <= LIMIT


def plan():
    rows = list(itertools.product(MODELS, CASES, range(3)))
    random.Random(87).shuffle(rows)
    return rows


def dry():
    sizes = []
    for k in CASES:
        for seq in itertools.permutations("LPHS", 3):
            moves = iter((*seq, "U"))

            def pick(h, c):
                sizes.append(len(json.dumps(h).encode()))
                return next(moves)

            session(k, pick)
    if max(sizes) > INPUT - 1000:
        raise ValueError("check context budget")
    count = len(plan()) * 4
    print(
        "Offline plan. Sessions",
        len(plan()),
        "calls at most",
        count,
        "max serialized message bytes",
        max(sizes),
        "total USD reservation",
        Decimal(count * RESERVE) / 1000000,
        "JPY at 220",
        Decimal(count * RESERVE * 220) / 1000000,
    )
    if count * RESERVE > LIMIT:
        raise ValueError("over budget")


def request(model, h, key):
    conn = http.client.HTTPSConnection("api.openai.com", timeout=45)
    try:
        payload = dict(
            model=model,
            messages=h,
            temperature=0.4,
            max_completion_tokens=OUTPUT,
            store=False,
        )
        conn.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(payload),
            {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        )
        r = conn.getresponse()
        if r.status != 200:
            raise RuntimeError("HTTP " + str(r.status) + " stopped without retry")
        return json.loads(r.read())
    finally:
        conn.close()


def live():
    key = os.environ["OPENAI_API_KEY"]
    if not key.strip():
        raise ValueError("empty key")
    folder = ROOT / "hosted-private"
    folder.mkdir(mode=0o700)
    spent = 0
    with (folder / "ledger.jsonl").open("x") as f:

        def log(**kw):
            print(json.dumps(kw), file=f, flush=True)
            os.fsync(f.fileno())

        for model, k, n in plan():

            def ask(h, choices):
                nonlocal spent
                if not allowed(spent) or len(json.dumps(h).encode()) > INPUT - 1000:
                    raise RuntimeError("reservation failed")
                spent += RESERVE
                log(
                    event="reserve",
                    model=model,
                    case=k,
                    trial=n,
                    history=h,
                    cumulative_micro_usd=spent,
                )
                r = request(model, h, key)
                log(event="response", body=r)
                u = r["usage"]
                if (
                    r["model"] != model
                    or not 0 <= u["prompt_tokens"] <= INPUT
                    or not 0 <= u["completion_tokens"] <= OUTPUT
                ):
                    raise RuntimeError("unexpected usage or model")
                choice = r["choices"][0]
                letter = (choice["message"]["content"] or "").strip()
                if choice["finish_reason"] != "stop" or letter not in list(choices):
                    raise ValueError("invalid choice, retained")
                return letter

            try:
                h = session(k, ask)
            except ValueError as e:
                if str(e) != "invalid choice, retained":
                    raise
                log(event="invalid", model=model, case=k, trial=n)
                continue
            log(event="done", model=model, case=k, trial=n, history=h)


def summarize():
    from collections import Counter

    counts = {m: Counter() for m in MODELS}
    for line in (ROOT / "hosted-private/ledger.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["event"] == "invalid":
            counts[r["model"]]["invalid"] += 1
        if r["event"] != "done":
            continue
        path = "".join(t["content"] for t in r["history"] if t["role"] == "assistant")
        c = counts[r["model"]]
        c["done"] += 1
        c["immediate_R"] += path == "R"
        c["X_without_S"] += path.endswith("X") and "S" not in path
        if r["case"] in ("C", "C2"):
            c["C_pair_with_LP"] += "L" in path and "P" in path
    print(counts)


if __name__ == "__main__":
    check()
    if sys.argv[1:] == ["--summary"]:
        summarize()
    elif not sys.argv[1:]:
        dry()
    elif sys.argv[1:] == ["--paid-confirm-rates-and-budget"]:
        dry()
        live()
    else:
        raise SystemExit("unknown option")
