"""SSR view of the local Q02 causal stress research replay."""
from html import escape
DEFAULT={"source":"fictional","csv":"","measure":"level","seed":"2407","asof":"2023-12-07",
         "calibration":"120","window":"12","percentile":"0.975","gap":"4","view":"90"}
TITLE={"volatility":"Volatility baseline","ewma_shock":"EWMA absolute change","combined":"Combined causal level score"}
CSS="""
:root{color-scheme:dark;--bg:#0b1826;--panel:#13283b;--ink:#eef7ff;--muted:#bfd3e2;--line:#47657f;--accent:#85e7c7}
*{box-sizing:border-box}body{background:var(--bg);color:var(--ink);margin:0;font:1rem/1.55 system-ui,sans-serif}
main,.head{max-width:76rem;margin:auto;padding:1.25rem}header{background:#13243a;border-bottom:1px solid var(--line)}
h1,h2,p{margin-top:0}h1{font-size:clamp(1.8rem,4.8vw,3.25rem);letter-spacing:-.05em;margin-bottom:.3rem}h2{font-size:1.4rem}
p,small{color:var(--muted)}a,.over{color:var(--accent)}.over{letter-spacing:.13em;font-weight:800}
.panel{border:1px solid var(--line);border-radius:.8rem;background:var(--panel);margin-bottom:1rem;padding:1.1rem;min-width:0;overflow-wrap:anywhere}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));gap:.75rem}
label{display:block;font-weight:700}input,select,textarea,button{font:inherit;color:var(--ink);border:1px solid #738e9e;border-radius:.35rem;background:#091b2a;padding:.5rem}
input,select,textarea{width:100%;min-height:2.7rem}textarea{resize:vertical;font-family:monospace}small{display:block}
button{margin:.7rem .4rem .2rem 0;font-weight:750;cursor:pointer;border-color:var(--accent)}button.primary{background:var(--accent);color:#0c281f}
summary{cursor:pointer;margin:.65rem 0;font-weight:750}
:focus-visible{outline:3px solid #ffda80;outline-offset:3px}.scroll{overflow:auto;max-width:100%}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;text-align:right}th,td{padding:.35rem .55rem;border-bottom:1px solid var(--line);white-space:nowrap}
th:first-child,caption{text-align:left}caption{padding:.35rem;color:var(--muted)}.error{padding:.6rem;color:#ffded7;background:#412832;border-left:3px solid #ff9e8b}
svg{display:block;width:100%;max-height:12rem}.axis{stroke:#88a0b3}.v0{fill:#82b5ff}.v1{fill:#85e7c7}.v2{fill:#ffdb79}
.skip{position:absolute;transform:translateY(-160%)}.skip:focus{position:static;transform:none}
@media(max-width:36rem){main,.head{padding:.82rem}.panel{padding:.75rem}}
"""
def form(fields=None,result=None,error=""):
    f=fields or DEFAULT
    v={k:escape(x,quote=True) for k,x in f.items()}
    def select(k,label,options):
        opts="".join(f'<option value="{key}"{" selected" if f[k]==key else ""}>{name}</option>' for key,name in options)
        return f'<div><label for="{k}">{label}</label><select id="{k}" name="{k}">{opts}</select></div>'
    def input_for(k,label,kind="text"):
        return f'<div><label for="{k}">{label}</label><input type="{kind}" id="{k}" name="{k}" value="{v[k]}"></div>'
    inputs=[
        select("source","Input source",[("fictional","Labeled fictional market"),("treasury","Archived Treasury rates (unlabeled)"),("operator","Authorized local series")]),
        select("measure","Local series measure",[("level","Positive index/price level"),("yield_pct","Nominal yield percent")]),
        input_for("asof","As-of observation date","date"),input_for("calibration","Calibration observations"),
        input_for("window","Trailing changes"),input_for("percentile","Threshold quantile"),
        input_for("gap","Maximum gap (calendar days)"),input_for("view","Displayed observations"),input_for("seed","Fictional random seed")]
    notice=f'<p role="alert" class="error">{escape(error)}</p>' if error else ""
    results=render(result) if result else '<section class="panel"><h2>Ready to compare</h2><p>Pick a source and run the replay. Only explicitly known labels contribute to false-positive and lead/lag scoring.</p></section>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Market Stress Workbench | Q02</title><script defer src="/local-series.js"></script><style>{CSS}</style></head><body>
<a class="skip" href="#main">Skip to controls</a><header><div class="head"><div class="over">Q02 · CAUSAL RESEARCH REPLAY</div>
<h1>Market Stress Workbench</h1><p>Compare interpretable stress proxies, calibration controls and labeled evidence. No live alerts, trades or advice.</p>
<nav aria-label="Workbook"><a href="#controls">Controls</a> · <a href="#results">Evidence</a> · <a href="/sample.csv">Download fictional input CSV</a> · <a href="/study">Event-control study</a> · <a href="/policy">Dated policy-event replay</a> · <a href="/policy-benchmark">Historical proxy benchmark</a> · <a href="/legacy">Legacy validation</a></nav></div></header>
<main id="main"><section class="panel" id="controls"><h2>1 · Set a causal replay window</h2>{notice}
<form action="/run" method="post" autocomplete="off"><div class="grid">{''.join(inputs)}</div>
<details{' open' if f['source']=='operator' else ''}><summary>Open an authorized local CSV</summary><label for="file">Select a CSV file</label><input type="file" id="file" accept=".csv,text/csv">
<small id="load-state" role="status">Or paste the CSV below. Header: date,value,breadth,stress. Blank labels are unknown.</small>
<label for="csv">CSV text</label><textarea id="csv" name="csv" rows="6" maxlength="200000">{v['csv']}</textarea></details>
<button class="primary">Run comparison</button><button formaction="/result.json">Export research JSON</button>
<p>Number thresholds are measured in differing feature units. Results are retrospective descriptions of local data, not predictions or verified real-time vintages.</p></form></section>
<div id="results">{results}</div></main></body></html>
"""

def wrap(id,caption,heads,rows):
    ts="".join(f'<th scope="col">{escape(h)}</th>' for h in heads)
    body="".join(f'<tr><th scope="row">{escape(str(r[0]))}</th>'+''.join(f'<td>{escape(str(x))}</td>' for x in r[1:])+'</tr>' for r in rows)
    return f'<div class="scroll" tabindex="0" role="region" aria-labelledby="{id}"><table><caption id="{id}">{escape(caption)}</caption><thead><tr>{ts}</tr></thead><tbody>{body}</tbody></table></div>'

def render(r):
    cmp=r["comparison"];replay=r["replay"];cal=r["calibration"]
    show=lambda x:"Unavailable" if x is None else x
    summary=wrap("comparison","Holdout threshold flags and independent-label scoring",
      ["Method","Threshold","Flags / scored rows","False flags / ordinary","Hits / stress","Complete episodes detected","Median delay (obs.)"],
      [(TITLE[k],f'{cal["thresholds"][k]:.5g}',f'{m["flagged_rows"]}/{m["scored_rows"]}',f'{m["ordinary_false_flags"]}/{m["ordinary_labeled_scored"]}' if m["ordinary_false_flags"] is not None else "Unavailable",
         f'{m["stress_detected_rows"]}/{m["stress_labeled_scored"]}' if m["stress_detected_rows"] is not None else "Unavailable",
         f'{m["detected_complete_episodes"]}/{m["complete_labeled_episodes"]}' if m["complete_labeled_episodes"] is not None else "Unavailable",
         show(m["median_delay_observations_detected_only"])) for k,m in cmp.items()])
    episode_rows=[]
    for rule,m in cmp.items():
        for e in m["episode_records"]:
            gap_notes=[]
            for edge in ("onset","end"):
                days=e.get(edge+"_censored_calendar_gap_days")
                if days is not None:gap_notes.append(f"{edge} across {days}-day calendar gap")
            boundary=("censored: "+"; ".join(gap_notes) if gap_notes else
                      "complete" if e["observed_onset"] and e["observed_end"] else "censored")
            episode_rows.append([TITLE[rule],e["first_label_date"],e["last_label_date"],boundary,
                                 show(e["first_hit_date"]),show(e["delay_observations"]),show(e["nearest_pre_onset_alert_offset"])])
    ep=wrap("episode","Explicitly labeled stress windows",["Method","First label","Last label","Boundary","First hit","Within-window delay","Nearest before onset (obs.)"],episode_rows) if episode_rows else "<p>No labeled stress windows to score. Unknown labels are never ordinary.</p>"
    rows=wrap("replay","Recent observation dates and flags (yes/no/unavailable)",["Date","Value","Stress label",*(TITLE[k] for k in cmp)],
              [(a["date"],show(a["value"]),show(a["score_only_label"]),*(show(a["above_cutoff"][k]) for k in cmp)) for a in replay])
    marks=[];gap=570/max(len(replay),1)
    for i,key in enumerate(cmp):
        marks.append(f'<path class="axis" d="M18 {25+30*i}H595" />')
        for j,a in enumerate(replay):
            status=a["above_cutoff"][key]
            if status is True: marks.append(f'<rect x="{20+j*gap:.2f}" y="{15+30*i}" width="{max(1,.76*gap):.2f}" height="18" class="v{i}"/>')
            if status is None: marks.append(f'<rect x="{20+j*gap:.2f}" y="{25+30*i}" width="{max(1,.76*gap):.2f}" height="2" fill="#d56f61"/>')
    chart=f'<svg viewBox="0 0 600 {30*len(cmp)}" role="img" aria-label="Threshold-flag timeline, exact dates and marks in the table below">{"".join(marks)}</svg>'
    return f"""<section class="panel"><h2>2 · Compare detectors</h2>
<p>{escape(r["source"])} · as of {r["asof_inclusive"]} · last observation {r["last_observation_date"]} · {escape(r["source_state"].replace("_"," "))}</p>
<p>Calibration {cal["first"]}–{cal["last"]} · {cal["complete_windows"]} complete windows · {r["holdout_observations"]} holdout rows ({r["holdout_labeled_rows"]} labeled) · {escape(r["feature_units"])}.</p>{summary}</section>
<section class="panel"><h2>3 · Inspect a dated replay</h2>{chart}
<p>Tracks top-to-bottom: {escape(", ".join(TITLE[k] for k in cmp))}. Colored bars indicate flags; small red marks show unavailable features. Display shows the last {r["chart_tail_observations"]} holdout observations; all holdout rows are scored.</p>
<details><summary>Table alternative: exact flags by date</summary>{rows}</details>{ep}<p>Early flags still count as false positives on explicitly ordinary rows. Delay applies only after an observed onset. Open, unknown, or separated-by-gap boundaries are censored, not completed episodes. The selected maximum calendar gap applies to labels as well as feature windows; missing days do not imply continuation or recovery.</p></section>
<section class="panel"><h2>Provenance and limits</h2><p>{escape(r["notes"])}</p><p>Visible feature fingerprint: <code>{r["visible_feature_sha256"]}</code>. Labels are separately fingerprinted and never enter the detector.</p></section>"""
