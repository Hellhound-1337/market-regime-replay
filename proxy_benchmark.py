"""Reference-only view of Q02's actual externally scored retrospective comparisons."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from forge_ui import CSS, wrap

DATA=Path(__file__).resolve().parent/'forge_data'/'ofr_proxy_q02_aggregate.json'
SHA='50b2f3d29aadaf0284eee4627863ddba379225c3cbc490855188048ce8c36d93'
SOURCE='https://www.financialresearch.gov/financial-stress-index/'
INPUTS='https://www.financialresearch.gov/financial-stress-index/files/indicators/'
COHORTS={'2007-2008':'2007–08 archive · OFR backfill','2020':'2020 archive · revised OFR history'}
METHODS={'volatility':'Trailing yield volatility','ewma_shock':'EWMA absolute yield change'}


def report():
    with DATA.open('rb') as f:
        raw=f.read(6000)
    if sha256(raw).hexdigest()!=SHA:
        raise ValueError('The pinned aggregate benchmark could not be verified.')
    return json.loads(raw)


def view(selection='all',error=''):
    titles={'all':'Both historical cohorts'}|COHORTS
    nav=' · '.join((f'<strong aria-current="page">{escape(v)}</strong>' if selection==k else
                      f'<a href="/policy-benchmark{"/"+k if k!="all" else ""}">{escape(v)}</a>')
                     for k,v in titles.items())
    parts=[]
    if not error:
        actual=report()
        for k,d in actual['cohorts'].items():
            if selection not in ('all',k):continue
            def rate(n,x):
                return f'{n}/{x} ({100*n/x:.1f}%)' if x else 'Unavailable'
            rows=[]
            for detector in METHODS:
                m=d['methods'][detector]
                delay=m['median_delay_observations_detected_only']
                rows.append((METHODS[detector],rate(m['ordinary_false_flags'],m['ordinary_labeled_scored']),
                             rate(m['stress_detected_rows'],m['stress_labeled_scored']),
                             rate(m['detected_complete_episodes'],m['complete_labeled_episodes']),
                             ('Unavailable' if delay is None else str(delay))))
            a,b=d['range']
            panel=wrap('proxy-'+k,'Historical proxy agreement, errors and latency',
                       ['Detector','Proxy false positives','Above-proxy hits','Complete episodes hit',
                        'Median observation delay on detected episodes'],rows)
            parts.append(f'<section class="panel"><h2>{COHORTS[k]}</h2><p>{a} through {b}. '
                         f'{d["observations"]} Treasury observations; {d["unknown"]} unmatched or zero label(s) '
                         f'in holdout, not treated as ordinary conditions.</p>{panel}</section>')
    if error: parts=[f'<p role="alert" class="error">{escape(error)}</p>']
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Historical proxy benchmark | Q02</title><style>{CSS}</style></head><body>
<a href="#main" class="skip">Skip to historical comparison</a><header><div class="head"><p><a href="/">Market Stress Workbench</a> · <a href="/policy">Dated policy-event replay</a></p>
<h1>Historical proxy benchmark</h1><p>Two actual rate cohorts. Compare detector errors and delays against separately published observations. No live alerts or investment advice.</p></div></header>
<main id="main" tabindex="-1"><section class="panel"><h2>Choose the benchmark cohort</h2><nav aria-label="Archived benchmark cohorts">{nav}</nav><p><a href="/policy-benchmark.json">Download fixed aggregate benchmark JSON</a></p>
<p>This fixed independent benchmark does not change with the interactive policy replay cutoff. It uses United States Treasury 10-year yield changes and the sign of the separately published Office of Financial Research (OFR) Volatility contribution. It never uses total OFR FSI, whose safe-assets inputs include the measured yield. A positive contribution is an above-proxy label, negative is below; unavailable and zero are unknown. Board actions are not proxy labels.</p>
<p>OFR reports a two-business-day publication lag. These are archived observation dates, not historical availability dates: 2007–08 is backfilled and 2020 uses revised history. False positives mean a flag on a below-proxy observation, not a false market alert. Delay uses observation steps from a fully bounded label onset, measured only for detected episodes. Small counts and shared market influences limit generalization.</p></section>
{''.join(parts)}
<section class="panel"><h2>Reproduce the evidence boundary</h2><p>First 35 observations calibrate each rate cohort independently. Two methods use only rates, with 8 trailing changes, 97.5% calibration threshold and 5-day calendar gap limit. Labels join by exact date only after the rate replay. The download contains only our aggregate evaluation and a source fingerprint, not provider rows, chart captures or vendor inputs.</p>
<p><a href="{SOURCE}">OFR index and publication timing</a> · <a href="{INPUTS}">OFR indicator registry and overlap check</a></p></section></main></body></html>'''
