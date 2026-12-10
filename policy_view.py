"""Accessible local presentation of dated policy-event context and Q02 source replay."""
from html import escape
import policy_replay as p
from forge_ui import CSS,wrap


def form(fields=None,result=None,error='',reopened=False,vintage=None):
    f=p.DEFAULT|(fields or {})
    e=lambda x:escape(str(x),quote=True)
    values=[[k,(' selected' if f['period']==k else '')] for k in ('2008','2020')]
    opts=''.join(f'<option{sel} value="{k}">{k}</option>' for k,sel in values)
    def text(key,label,kind='text'):
        return f'<div><label for="{key}">{label}</label><input id="{key}" name="{key}" type="{kind}" value="{e(f[key])}" maxlength="32"></div>'
    notice=f'<p role="alert" class="error">{e(error)}</p>' if error else ''
    result_text=render(result) if result else '<p>No results yet. Choose a period and observation-date cutoff.</p>'
    reopen='<p role="status">Exact policy replay reproduced.</p>' if reopened else ''
    vintage_result=(
        f'<p role="status">Local declared vintage {e(vintage["vintage_date"])}; last observation {e(vintage["last_observation_date"])}; '
        f'{vintage["dates"]} listed rows; {vintage["withheld_blank_rows"]} blank placeholders.</p>'
        +wrap("declared-vintage","Flag counts on the declared vintage as submitted",["Method","Flags","Scored"],
              [(p.RULE_LABELS[k],v["flags"],v["scored"]) for k,v in vintage["comparison"].items()])
        +f'<p>{e(vintage["scope"])} Input SHA-256 <code>{e(vintage["source_sha256"])}</code>.</p>' if vintage else '')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dated policy-event replay | Q02</title><script defer src="/local-series.js"></script><style>{CSS}</style></head>
<body><a class="skip" href="#main">Skip to policy replay controls</a>
<header><div class="head"><p><a href="/">Market Stress Workbench</a> · <a href="/study">Paired curve and synthetic study</a></p>
<h1>Dated policy-event replay</h1><p>Compare archived rate signals with independent dated official interventions. Historical research only.</p></div></header>
<main id="main" tabindex="-1"><section class="panel"><h2>Replay an archived scenario</h2>{notice}
<p>Preset: <a href="/policy">2020 pandemic-related measures</a> · <a href="/policy-2008">2008 financial crisis measures</a>. Sources are never loaded from the network.</p>
<p><a href="/policy-benchmark">Compare two historical cohorts against separately published proxy labels</a>. Separate fixed benchmark, never part of the cutoff replay.</p>
<form method="post" action="/policy-run#results" autocomplete="off"><div class="grid">
<div><label for="period">Archival period</label><select name="period" id="period">{opts}</select></div>
{text('asof','Cutoff observation date','date')}{text('window','Trailing observations')}
{text('percentile','Calibration quantile')}{text('gap','Maximum calendar gap')}</div>
<p>Each source calibrates on its first 35 recorded observations. Only eligible trailing data affect flags. Known policy events are attached after scoring.</p>
<button class="primary">Run policy replay</button><button formaction="/policy-save">Save exact replay receipt</button><button formaction="/policy-json">Export observed research JSON</button></form>
</section><div id="results" tabindex="-1">{reopen}{result_text}</div>
<section class="panel"><h2>Open an exact saved replay</h2>
<form method="post" action="/policy-reopen#results">
<label for="policy-file">Choose saved receipt JSON</label><input id="policy-file" type="file" accept=".json,application/json">
<small id="policy-file-status" role="status">A small local receipt restores source hashes and settings; no replacement inputs are guessed.</small>
<label for="policy-manifest">Or paste the saved receipt</label><textarea id="policy-manifest" name="manifest" rows="4" maxlength="8000"></textarea>
<button>Reopen exact policy replay</button></form></section>
<section class="panel" id="operator-vintage"><h2>Check a permitted local vintage snapshot</h2>
<p>For separately authorized DFF vintage exports. A new upload can be checked without overwriting a local archive. Date and vintage are the operator's declaration, not authenticated.</p>
{vintage_result}<form method="post" action="/policy-vintage#operator-vintage">
<label for="vintage-file">Open local authorized DFF CSV</label><input type="file" id="vintage-file" accept=".csv,text/csv">
<small id="vintage-file-status" role="status">No API key, download, scheduled refresh or program-side cache.</small>
<label for="vintage-csv">Or paste local observation_date,DFF_YYYYMMDD CSV</label>
<textarea id="vintage-csv" name="vintage_csv" maxlength="24000" rows="4"></textarea>
<label><input style="width:auto;min-height:auto" type="checkbox" name="permission" value="yes" required> I have permission to use this local vintage.</label>
<button>Check declared vintage</button></form></section></main></body></html>"""


def render(r):
    e=lambda x:escape(str(x),quote=True)
    show=lambda x:'Unavailable' if x is None else str(x)
    terms=r['source_terms']
    notice=(f'<p>{e(terms["notice"])} <a href="{e(terms["url"])}">Source terms</a>.</p>' if terms else '')
    pieces=[]
    for id,s in r['source_cases'].items():
        names={'volatility':'Volatility','ewma_shock':'EWMA'}
        overview=wrap('source-'+id,'Thresholds and observed holdout flags; no historic class ground truth',
                ['Method','Calibration limit (bp changes)','Flags','Scored rows'],
                [(names[k],f'{s["calibration"]["thresholds"][k]:.4g}',v['flags'],v['scored_rows'])
                 for k,v in s['flag_counts'].items()])
        alternate=wrap('sensitivity-'+id,'Descriptive threshold sensitivity on the same dates',
                       ['Calibration quantile','Volatility flags','EWMA flags'],
                       [(a['quantile'],a['flags']['volatility'],a['flags']['ewma_shock']) for a in s['sensitivity']])
        y=[x['value'] for x in s['holdout'] if x['value'] is not None]
        rs=s['holdout']
        points=''
        if y:
            lo,hi=min(y),max(y);rg=max(1e-9,hi-lo)
            points=''.join(f'<circle class="v0" cx="{15+450*i/max(1,len(rs)-1):.2f}" cy="{127-95*(x["value"]-lo)/rg:.2f}" r="1.8"/>'
                           for i,x in enumerate(rs) if x['value'] is not None)
        rows=wrap('timeline-'+id,'Numeric archive timeline (closest date shown below)',
                  ['Date','Level (percentage points)','Volatility flag','EWMA flag','Support'],
                  [(x['date'],show(x['value']),show(x['above_cutoff']['volatility']),show(x['above_cutoff']['ewma_shock']),x['feature_state']) for x in rs])
        pieces.append(f'<section class="panel"><h3>{e(s["name"])}</h3><p>{e(s["value_units"])}. '
                      f'<a href="{e(s["source_url"])}">Published source</a>. Local snapshot <code>{e(s["source_sha256"])}</code>.</p>'
                      f'{overview}{alternate}<svg viewBox="0 0 480 150" role="img" aria-label="Linearly scaled observed levels on this source; exact values follow">{points}</svg>'
                      f'<details><summary>Open exact dated observations</summary>{rows}</details></section>')
    assessment=r['observed_funding_proxy_assessment']
    proxy_text=''
    if assessment:
        nums=[]
        for selection in assessment['results']:
            for method,stats in selection['comparison'].items():
                def ratio(a,b):
                    return "Unavailable" if a is None or not b else f'{a}/{b}'
                nums.append((str(int(selection['wide_percentage_points']*100))+' bp wide / '+p.RULE_LABELS[method],
                    ratio(stats['ordinary_false_flags'],stats['ordinary_labeled_scored']),
                    ratio(stats['stress_detected_rows'],stats['stress_labeled_scored']),
                    ratio(stats['detected_complete_episodes'],stats['complete_labeled_episodes']),
                    show(stats['median_delay_observations_detected_only']),selection['unknown_rows']))
        tbl=wrap('funding-labels','Genuine observed proxy labels; threshold sensitivity, not known panics',
                 ['Wide cutoff and Treasury detector','False flags/known tight','Flags/known wide',
                  'Complete wide episodes detected','Median delay (obs.)','Unknown rows'],nums)
        proxy_text=(f'<section class="panel"><h2>Independent funding-dispersion proxy audit</h2>'
                    f'<p>{e(assessment["authored_reference"])}</p>{tbl}<p>{e(assessment["scope"])}</p></section>')
    events=[]
    for k,event in enumerate(r['release_events']):
        rows=[]
        for source,rr in event['evidence'].items():
            for rule,v in rr.items():
                before=show(v['prior_flag']) if v['prior_flag'] is None else f'{v["prior_flag"]} ({v["prior_calendar_days"]:+}d)'
                after=show(v['first_post_flag']) if v['first_post_flag'] is None else f'{v["first_post_flag"]} (+{v["post_calendar_days"]}d)'
                rows.append((source+' / '+p.RULE_LABELS[rule],before,show(v['same_day_flag']),after,v['state']))
        event_table=wrap('event-'+str(k),'Flags relative to announcement (not microstructure timing)',
                     ['Source / method','Prior flag ≤7d','Same-day flag','First strictly later flag ≤7d','Coverage outcome'],rows)
        events.append(f'<article class="panel"><h3>{e(event["release_date"])} · {e(event["policy_action"])}</h3>'
                      f'<p>Local release clock: {e(show(event["release_clock_local"]))}. <a href="{e(event["reference"])}">Federal Reserve Board release</a>.</p>{event_table}</article>')
    return (f'<section class="panel"><h2>Timeline through {e(r["asof_observation_date"])}</h2><p>{e(r["labels"])}</p>'
            f'<p>{e(r["incompleteness"])}</p><p>Dates with complete features in both independent sources: '
            f'{e(show(r["comparable_complete_holdout_dates"]))}. Different sources remain separate models.</p>{notice}</section>'
            +proxy_text+''.join(pieces)+('<h2>Independently dated release events</h2>'+''.join(events)
             if events else '<p role="status">No event in this selected catalog was published by the cutoff.</p>'))
