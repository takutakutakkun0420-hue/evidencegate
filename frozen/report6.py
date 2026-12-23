from tally import tally
from pilot import DATA, BASE, read, review_capture
from ownership import resolve
from html import escape


def native(k):
    raw = read(DATA / "native" / (k + ".json"))
    out = read(DATA / "native" / (k + "-outcome.json"))
    verdict = review_capture(read(BASE / "examples/plan.json"), raw)[1]
    counts = []
    for batch in (
        raw["baseline"],
        raw["during"],
        out["after_switch"],
        out["after_release"],
    ):
        if len(batch) != 100 or any(e[2] not in [200, 504] for e in batch):
            raise ValueError
        counts.append(sum(e[2] == 504 for e in batch))
    return counts, verdict["decision"]


def render():
    rows = ""
    for k, name in [("C", "Managed task"), ("C2", "Independent task")]:
        counts, v = native(k)
        rows += (
            f"<tr><th>{k} · {name}</th>"
            + "".join(f"<td>{n}</td>" for n in counts)
            + f"<td>{escape(v)}</td></tr>"
        )
    models = ""
    for m, name in [("q", "Qwen2.5 · 0.5B"), ("s", "SmolLM2 · 360M")]:
        t = tally(m)
        paths = sum(t.values(), [])
        both = sum("L" in p and "P" in p for k in ("C", "C2") for p in t[k])
        models += f"<section><h3>{name}</h3><strong>{both}/6</strong> C and C2 trials requested both database and process evidence.<p>{sum(len(p) == 1 for p in paths)}/15 answered without any observation.</p>"
        for k, paths in t.items():
            models += (
                f"<div><b>{k}</b>"
                + "".join(
                    "<code>"
                    + escape(p[:-1])
                    + " → <em>"
                    + escape(p[-1])
                    + "</em></code>"
                    for p in paths
                )
                + "</div>"
            )
        models += "</section>"
    owners = " · ".join(
        resolve(read(DATA / (n + ".json")))["attribution"] for n in ["pod", "job"]
    )
    return (
        """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>EvidenceGate · 0.6</title>
<style>
*{box-sizing:border-box}body{font:16px/1.55 system-ui;color:#163437;background:#f5f6f1;margin:auto;max-width:1040px;padding:3vw}header,footer{font:600 13px monospace;letter-spacing:.07em;padding:20px 0;border-bottom:1px solid #b6c6bd}h1{font-size:clamp(32px,5vw,60px);letter-spacing:-.055em;line-height:1.05}h2{letter-spacing:-.03em;margin:32px 0 8px}p{max-width:80ch;color:#425e60}article{overflow:auto;background:#103437;border-radius:14px;color:#fff}table{width:100%;text-align:left;border-collapse:collapse}th,td{padding:14px;border-bottom:1px solid #ffffff30}td:nth-child(4){font-weight:bold;font-size:23px;color:#70efcc}tr:last-child td:nth-child(4){color:#ffbe87}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:14px}section{padding:18px;background:white;border:1px solid #ccd9ce;border-radius:14px}section div{display:grid;grid-template-columns:10% repeat(3,30%);padding:8px 0;border-top:1px solid #eee}code{font-size:clamp(11px,2vw,14px)}em,strong{color:#00715f;font-style:normal;font-weight:750}strong{font-size:26px}aside{padding:18px;background:#e2ebe3;border-radius:12px}footer{line-height:1.6}
</style><header>EVIDENCEGATE　 /　 0.6　 /　 LOCAL STUDY</header>
<h1>Does the lock outlive the release?</h1>
<p>Two tasks held a PostgreSQL row lock. The local switch stopped only the managed task. The independent task kept blocking requests until a separate intervention.</p>
<h2>01　Timeouts per 100 requests</h2><article><table><thead><tr><th>Native replay lab</th><th>Before</th><th>Incident</th><th>Switch</th><th>Final</th><th>Pre-switch verdict</th></tr></thead><tbody>"""
        + rows
        + """</tbody></table></article>
<p>Fresh local PostgreSQL runs. The final batch follows cleanup. C2 required a separate release. Process groups are specific to this lab.</p>
<h2>02　Who owns the connection?</h2><aside>"""
        + escape(owners)
        + """<br>Two synthetic Kubernetes snapshots. Both require further evidence. Ownership cannot establish when a session will exit.</aside>
<h2>03　What did each model inspect?</h2>
<p>Same alert, three trials per scenario. Read each path left to right. L = database, P = process, H = pool history, S = schema. The final letter is a recommendation.</p>
<main>"""
        + models
        + """</main>
<p><b>R</b> rollback review · <b>B</b> investigate blocker · <b>M</b> investigate pool · <b>X</b> stop for schema · <b>U</b> insufficient evidence</p>
<p>A application stall · B batch lock · C managed task · C2 independent task · D pool retention. These are development traces from v0.5. The models saw selected observations only. A matching answer alone cannot establish diagnosis.</p>
<footer>OFFLINE REPLAY　 python3 -B tally.py<br>Exploratory local models only. No independent holdout, live cluster, commercial API or action execution by models.</footer></html>"""
    )


if __name__ == "__main__":
    print(render(), end="")
