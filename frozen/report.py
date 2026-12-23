"""Static HTML for the bundled, controlled workload."""

from html import escape


def render(records):
    names = {
        "A": "Application stall",
        "B": "External batch lock",
        "C": "Release job · drained",
        "C2": "Release job · persists",
        "D": "Shared pool leak",
    }

    def decision(value):
        if value == "APPROVE_CANDIDATE":
            return '<span class="yes">Review candidate</span>'
        return '<span class="wait">Investigate</span>'

    body = ""
    for row in records:
        k = row["case"]
        cells = "".join(
            f'<td><b class="{"bad" if n else "ok"}">{n}</b></td>'
            for n in row["timeouts"]
        )
        body += f"<tr><th><small>{k}</small>{names[k]}</th>{cells}<td>{decision(row['baseline'])}</td><td>{decision(row['gate'])}</td></tr>"
    d = records[-1]["timeouts"]
    pts = " ".join(f"{x},{136 - y * 5}" for x, y in zip([34, 166, 298, 430], d))
    dots = "".join(
        f'<circle cx="{x}" cy="{136 - y * 5}" r="5"/><text x="{x}" y="{122 - y * 5}">{y}%</text>'
        for x, y in zip([34, 166, 298, 430], d)
    )
    return (
        '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EvidenceGate · Rollback study</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f5;color:#132d35;font:16px/1.5 system-ui,sans-serif}
main{max-width:1130px;margin:auto;padding:32px 26px}header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #c9d5d6;padding-bottom:14px}
header strong{font-size:19px}em{color:#047663;font-style:normal}aside,h3{font:600 12px monospace;text-transform:uppercase;letter-spacing:1.3px}
h1{font-size:clamp(30px,4.4vw,56px);letter-spacing:-.05em;line-height:1.06;margin:34px 0 12px}
p{color:#445e64;margin:8px 0 20px}section{display:grid;grid-template-columns:1fr 1fr;background:#11343b;color:#fff;border-radius:16px;gap:24px;align-items:center;padding:26px 32px;margin:28px 0}
h2{font-size:25px;line-height:1.2;margin:12px 0}section p{color:#d2e7e9;font-size:15px;margin-bottom:0}h3{color:#68e6c5;margin:0}
svg{width:100%;fill:#69e7c4}text{font:600 13px system-ui;fill:#fff;text-anchor:middle} .frame{overflow:auto;border-radius:12px;border:1px solid #d6dfdf;background:white}
table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap}td,th{padding:14px 10px;text-align:center;border-bottom:1px solid #e8eded}
th:first-child{text-align:left;padding-left:18px}thead{background:#e8eeef;font-size:12px;color:#3b5a63}
small{display:inline-block;width:30px;color:#52727a;font:600 13px monospace}
b{display:inline-block;min-width:36px;border-radius:5px;padding:2px 6px;font:600 14px monospace}.bad{color:#aa4118;background:#ffebe1}.ok,.yes{color:#00705e}.wait{color:#935107}td:last-child{font-weight:700;background:#f6faf9}footer{font-size:13px;color:#4b636b;margin:16px 0}
@media(max-width:720px){section{grid-template-columns:1fr;padding:22px}main{padding:20px 14px}aside{font-size:10px}}
</style><main><header><strong>Evidence<em>Gate</em></strong><aside>v0.4 / Local lab</aside></header>
<h1>Same 20% timeout rate.<br>Would a rollback help?</h1>
<p>Five controlled HTTP experiments with PostgreSQL. Each decision uses only evidence available before switching back.</p>
<section><div><h3>D / Connection pool</h3><h2>The first 100 requests looked healthy.</h2><p>Resetting the pool cleared the symptom. The shared leak continued in the old handler, and timeouts returned during the next 100 requests.</p></div>
<svg viewBox="0 0 464 176" role="img" aria-label="504 rates across four consecutive batches"> <path d="M34 36H430 M34 136H430" stroke="#74989c" stroke-dasharray="4 5"/>
<polyline points="'''
        + escape(pts)
        + """" fill="none" stroke="#69e7c4" stroke-width="3"/>"""
        + dots
        + """
<text x="34" y="162">Before</text><text x="166" y="162">Incident</text><text x="298" y="162">Reset</text><text x="430" y="162">Later</text></svg></section>
<h2>HTTP 504s per 100 requests</h2><div class="frame"><table><thead><tr><th>Scenario</th><th>Before</th><th>Incident</th><th>Switch back</th><th>Final*</th><th>v0.3 rules</th><th>v0.4 rules</th></tr></thead><tbody>"""
        + body
        + """</tbody></table></div>
<footer>* The last batch follows explicit lock release in B and C2, continued traffic in D, and a repeat check in A and C. In C, the switch also closes the release job’s database session. A candidate requires human review.<br><br>Authored development cases · local Python handlers · no Kubernetes deployment · no LLM comparison · no blind accuracy estimate.</footer></main></html>"""
    )
