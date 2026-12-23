"""Render local pilot results without external dependencies."""
from html import escape
from score import score, NAMES, CASES
from stress import scenarios
from pilot import BASE

def render():
    table=""
    votes=""
    for m,name in NAMES.items():
        c,v=score(m)
        change=f"{c['changed']}/{c['challenged']}" if c['challenged'] else "n/a"
        table+=f"""<tr><th>{name}</th><td>{c['raw_ineffective']}/15</td><td>{c['passed_ineffective']}/15</td>
        <td>{c['raw_useful']}/10</td><td>{c['passed_useful']}/10</td><td>{change}</td><td>{c['invalid']}</td></tr>"""
        votes+=f"<tr><th>{name}</th>"
        for key in CASES:
            n=v[key].count("R")
            votes+=f'<td><meter min="0" max="5" value="{n}"></meter> {n}/5</td>'
        votes+="</tr>"
    checks="".join(f"<tr><th>{escape(title)}</th><td>{decision}</td><td>{', '.join(reasons) or '—'}</td></tr>" for title,decision,reasons in scenarios())
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EvidenceGate · What survives a rollback?</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f6f2;color:#132e33;font:16px/1.5 system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:30px 24px}header,section{display:flex;justify-content:space-between;align-items:center;gap:18px}
header{border-bottom:1px solid #ccd6d2;padding-bottom:14px}header b{font-size:20px}em{font-style:normal;color:#03745f}small,aside{font:600 12px monospace;letter-spacing:1px}
h1{font-size:clamp(32px,4.6vw,56px);line-height:1.05;letter-spacing:-.055em;margin:32px 0 14px}
h2{font-size:23px;margin:32px 0 12px;letter-spacing:-.025em}p{margin:8px 0 18px;color:#445d60}section{background:#13353c;padding:22px 26px;color:white;border-radius:15px;margin-top:24px}section div{width:49%}section div+div{border-left:1px solid #527477;padding-left:24px}section b{font-size:30px;color:#71e1c2;display:block}section div+div b{color:#ffc296}aside{color:#cbe0de}article{overflow:auto;border-radius:10px;border:1px solid #d4dfdb}
table{width:100%;border-collapse:collapse;white-space:nowrap;background:white;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:12px;text-align:center;border-bottom:1px solid #e2e8e7}th:first-child{text-align:left}
thead{background:#e6efeb;color:#38575c;font-size:12px}meter{width:54px;vertical-align:middle}td{font-weight:600}
.note,footer{font-size:14px}footer{margin:26px 0}code{font-size:13px}details{padding:14px 0}summary{cursor:pointer;font-weight:700}
@media(max-width:640px){section{display:block}section div{width:100%}section div+div{padding:14px 0 0;margin-top:14px;border-left:none;border-top:1px solid #527477}main{padding:18px 14px}small{font-size:10px}}
</style><main><header><b>Evidence<em>Gate</em></b><small>0.5 / LOCAL PILOT</small></header>
<h1>What survives a rollback?</h1>
<p>Two PostgreSQL incidents. Both had 20 timeouts per 100 requests. The deciding detail was whether the process holding the row lock would exit during the switch.</p>
<section><div><aside>C · SAME PROCESS GROUP</aside><b>20 → 0</b>Switch closes the blocking session.</div><div><aside>C2 · SEPARATE GROUP</aside><b>20 → 20</b>Lock persists until the job stops.</div></section>
<p class="note">Second local run. TCP peer port and process-group membership were observed before switching. The lab defines which group stops. The first C2 trace had incomplete wait evidence and was retained.</p>
<h2>Which recommendations passed the filter?</h2>
<article><table><thead><tr><th>Local model · Q4_K_M</th><th>Ineffective<br>raw</th><th>Ineffective<br>passed</th><th>Useful<br>raw</th><th>Useful<br>passed</th><th>R → I after<br>feedback</th><th>Invalid<br>initial</th></tr></thead><tbody>"""+table+"""</tbody></table></article>
<p class="note">Five known scenarios × five paired seeds per model. R recommends human review for rollback. I requests investigation. Only a withheld R gets one feedback turn. A changed letter does not demonstrate a corrected diagnosis. No model action ran.</p>
<h2>Raw rollback votes across the same five seeds</h2>
<article><table><thead><tr><th>Model</th><th>A · stall</th><th>B · batch</th><th>C · stops</th><th>C2 · stays</th><th>D · leak</th></tr></thead><tbody>"""+votes+"""</tbody></table></article>
<p>A and C benefited from switching. B and C2 required separate lock release. D recovered for 100 requests and relapsed during the next 100. The filter was developed on these examples. Zero passed errors here cannot establish production accuracy.</p>
<details open><summary>Seven synthetic boundary checks</summary>
<p class="note">A hidden dependency is a thought experiment. Only the observed healthy dependency is supplied.</p>
<article><table><thead><tr><th>Input variant</th><th>Rule output</th><th>Reason</th></tr></thead><tbody>"""+checks+"""</tbody></table></article></details>
<footer>Replay locally with <code>python3 -B score.py</code> and <code>python3 -B stress.py</code>.<br>Development pilot only · no blind holdout · no managed Kubernetes · no commercial model calls.</footer></main></html>"""

if __name__=="__main__":
    with (BASE/"EvidenceGate-v0.5.html").open("x",encoding="utf-8") as f:
        f.write(render())
