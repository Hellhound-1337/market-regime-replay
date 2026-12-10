"""Browser panel for Q02's paired event-control analysis and exact study manifests."""
from html import escape

import curve_study as c
from forge_ui import CSS, TITLE, wrap

FICTIONAL={**c.DEFAULT,"study_mode":"fictional","asof":"2023-12-07","calibration":"120","window":"12","gap":"4",
           "control_start":"2023-05-16","control_end":"2023-06-04","event_start":"2023-06-06","event_end":"2023-06-25"}
WINDOW_LABEL={"control":"Designated control","event":"Designated event"}


def page(body):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Event-Control Study | Q02</title><style>{CSS}</style></head><body>
<header><div class="head"><p class="over">Q02 · CHRONOLOGICAL REPLAY</p><h1>Event-control study</h1>
<p>Compare behavior around a declared window without turning historical market proxies into predictions.</p>
<nav aria-label="Study"><a href="/">Primary stress workbench</a> · <a href="/study-treasury">Treasury pair defaults</a> · <a href="/study-fictional">Labeled fictional defaults</a></nav>
</div></header><main>{body}</main></body></html>"""


def reopen_form():
    return """<details><summary>Reopen a saved study manifest</summary><form method="post" action="/study-reopen">
<label for="manifest">Paste the exported exact study JSON</label><textarea id="manifest" name="manifest" rows="5" maxlength="12000" required></textarea>
<button>Verify and reopen study</button></form></details>"""


def chooser(error=""):
    message=f'<p role="alert" class="error">{escape(error)}</p>' if error else ""
    return page(f"""<section class="panel"><h2>Choose a source before replay</h2>{message}
<p>No source is selected and no study has run. Choose one of the offline presets or reopen an exact local manifest.</p>
<ul><li><a href="/study-treasury">Treasury 2Y and 10Y paired archive</a> · human-selected 2020 windows, no independent stress labels.</li>
<li><a href="/study-fictional">Labeled fictional controls</a> · generated market levels and breadth, known authored labels.</li></ul>
{reopen_form()}</section>""")


def form(fields=None,error="",results=None,reopened=False):
    f=fields or c.DEFAULT
    selected={"treasury-pair":"Treasury 2Y and 10Y paired archive","fictional":"Fictional labeled levels"}[f["study_mode"]]
    def field(k,label,date=False):
        typ='date' if date else 'text'
        return f'<div><label for="{k}">{label}</label><input id="{k}" name="{k}" type="{typ}" value="{escape(f[k])}" maxlength="32" required></div>'
    seed=field("seed","Fictional generator seed") if f["study_mode"]=="fictional" else f'<input type="hidden" name="seed" value="{escape(f["seed"])}">'
    numeric=seed+"".join(field(k,label) for k,label in (("calibration","Fixed calibration observations"),
                   ("window","Trailing changes"),("percentile","Calibration quantile"),("gap","Max gap (calendar days)")))
    dates="".join(field(k,label,True) for k,label in (("asof","As-of inclusive"),
                ("control_start","Control begins"),("control_end","Control ends"),("event_start","Event begins"),("event_end","Event ends")))
    note=f'<p role="alert" class="error">{escape(error)}</p>' if error else ""
    replay='<p role="status"><strong>Exact saved study verified.</strong> Input byte hashes and result digest matched.</p>' if reopened else ""
    out=render(results) if results else ""
    return page(f"""<section class="panel"><h2>Configure an event and preceding control</h2>{note}{replay}
<form method="post" action="/study-run">
<p><strong>Selected input:</strong> {selected} · <a href="/study">Choose a different source</a></p>
<input type="hidden" name="study_mode" value="{escape(f["study_mode"])}"><div class="grid">{numeric}{dates}</div>
<p>Both windows follow calibration and end by the as-of date; the control must end before the event starts.
The Treasury maturities share an archive, not two independent markets. Use the fictional example for known ordinary/stress labels.</p>
<button class="primary">Compare event and control</button>
<button formaction="/study-manifest">Download exact study</button>
<button formaction="/study-json">Download analysis JSON</button></form>
{reopen_form()}</section>{out}""")


def available(v):
    return str(v) if v is not None else "Unavailable"


def chart(rows,lo,hi,label):
    names=(("two_year_pct","#85e7c7"),("ten_year_pct","#82b5ff"))
    if not rows or hi==lo:
        return "<p>Insufficient distinct observations for a line chart.</p>"
    paths=[]
    for key,color in names:
        prev=None
        for i,r in enumerate(rows):
            v=r[key]
            if v is None:
                prev=None
                continue
            x=25+550*i/max(1,len(rows)-1)
            y=142-110*(v-lo)/(hi-lo)
            paths.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>')
            if prev:
                paths.append(f'<path d="M{prev[0]:.1f},{prev[1]:.1f} L{x:.1f},{y:.1f}" stroke="{color}" stroke-width="2" fill="none"/>')
            prev=(x,y)
    return ('<svg role="img" viewBox="0 0 600 170" aria-label="'+escape(label)+
            ' nominal yields, dates and values in the following table">'+"".join(paths)+"</svg>")


def render(result):
    table_rows=[]
    for data in result["series"].values():
        for role,row in ((k,data[k]) for k in ("control","event")):
            for k,n in row["methods"].items():
                share=f'{n["flagged_rows"]}/{n["available_rows"]}' if n["available_rows"] else "Unavailable"
                false=(f'{n["false_flags_on_known_ordinary"]}/{n["known_ordinary_rows"]}'
                       if n["false_flags_on_known_ordinary"] is not None else "Unavailable")
                table_rows.append((data["source"],WINDOW_LABEL[role],TITLE[k],share,false,available(n["first_flag_date"]),
                                   available(n["days_from_declared_start"]),available(n["observations_from_first_seen"])))
    summary=wrap("event-study-summary","Chronological flag counts: measured observations only",
        ["Series","Window","Detector","Flags / measured","False / known ordinary","First flag","Calendar days from start","Observations from first seen"],table_rows)
    pair=result["paired_summary"] or {}
    all_values=[r[k] for group in pair.values() for r in group["rows"] for k in ("two_year_pct","ten_year_pct") if r[k] is not None]
    plots=[]
    for role,r in pair.items():
        overlap=wrap(role+"-overlap","Flag agreement on identical observation dates",
            ["Method","Jointly measured","Flagged both","2Y only","10Y only"],
            [(TITLE[k],x["joint_available"],x["both_flags"],x["2y_only"],x["10y_only"]) for k,x in r["detector_overlap"].items()])
        points=wrap(role+"-points","Paired nominal yields and matched 10Y minus 2Y spread",
            ["Treasury observation date","2Y (%)","10Y (%)","Spread (basis points)"],
            [(x["date"],available(x["two_year_pct"]),available(x["ten_year_pct"]),available(x["spread_basis_points"])) for x in r["rows"]])
        plot=chart(r["rows"],min(all_values,default=0),max(all_values,default=0),WINDOW_LABEL[role])
        plots.append(f"""<section class="panel"><h2>{WINDOW_LABEL[role]} · curve views</h2>{plot}
<p>Green: 2Y; blue: 10Y. Both windows use the same selected yield scale. Points are observation-spaced within each window; weekends are not drawn as missing sessions. Archival yields are not transaction prices.
Matched dates: {r["calendar_matched_dates"]}. Agreement is descriptive, not independent corroboration.</p>{overlap}
<details><summary>Exact observation values and spread</summary>{points}</details></section>""")
    r=result["treasury_source_receipt"]
    provenance=(f"""<p>Official U.S. Treasury 2020 archive retrieved retrospectively {escape(r["retrieved_at_utc"])}.
<a href="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives" rel="noreferrer">Treasury archives</a>; paired 83-date dataset.
Full archived response SHA-256 <code>{r["raw_source_sha256"]}</code>. 10Y input and values were retained without replacement.</p>
<p>Verified local normalized study inputs: 2Y SHA-256 <code>{result["sources"]["2Y"]}</code>; 10Y SHA-256 <code>{result["sources"]["10Y"]}</code>. The raw hash is the recorded acquisition receipt; the browser reads only the local projections.</p>""" if r else
    "<p>Fictional labeled observations from the deterministic local generator. No real market outcomes.</p>")
    return f"""<section class="panel"><h2>Event-control results</h2>{summary}<p>First flag delay is measured from the declared date or first listed observation, not actual onset.
No published regime labels exist for Treasury; designated control flags are <strong>not measured false alarms</strong>.</p></section>
{"".join(plots)}<section class="panel"><h2>Source, missingness and limitations</h2>{provenance}
<p>{escape(result["limits"])}</p><p>Exact computed result SHA-256: <code>{c.saved(result)["result_sha256"]}</code>.</p></section>"""
