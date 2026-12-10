"""Dated institutional-event audit over two independently published rate sources, local only."""
from datetime import timedelta
import csv
from io import StringIO
import json
from pathlib import Path
import re

import curve_study as hashes
import forge_replay as core

HERE=Path(__file__).resolve().parent/'forge_data'
SCHEMA='q02-dated-policy-replay-1'
DEFAULT={'period':'2020','asof':'2020-04-30','window':'8','percentile':'0.975','gap':'5'}
PERIODS={'2008':('2008-01-02','2008-11-28'),'2020':('2020-01-02','2020-04-30')}
T_ARCHIVE='https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives'
FED='https://www.federalreserve.gov/newsevents/pressreleases/'
NY_SOURCE='https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate=2020-01-02&endDate=2020-04-30'
NY_TERMS='https://www.newyorkfed.org/privacy/termsofuse.html'
NY_NOTICE=('The Effective Federal Funds Rate reference rate data is subject to the Terms of Use posted at newyorkfed.org. '
          'The New York Fed is not responsible for publication of the Effective Federal Funds Rate reference rate data '
          'by this private Q02 project, does not endorse any particular republication, and has no liability for your use. '
          'This private Q02 project is not affiliated with the New York Fed. The New York Fed does not sanction, endorse, '
          'or recommend any products or services offered by this private Q02 project.')
SOURCES={
    "2008":[('treasury-10y',HERE/'treasury_10y_2008_policy.csv','2a3f8fb0c88442336b2bf5bc8c8ca0ea4568892282210f6e359d2e59cff6a387',
             'U.S. Treasury nominal 10Y CMT',T_ARCHIVE,'percentage-point rate level')],
    "2020":[('treasury-10y',core.TREASURY,core.TREASURY_10Y_SHA256,
             'U.S. Treasury nominal 10Y CMT',T_ARCHIVE,'percentage-point rate level'),
            ('nyfed-dispersion',HERE/'nyfed_effr_iqr_2020_policy.csv','d5213f56f11c8aae627b6a0412ab798ef95aa69fb7cb14ed1af2c2237cb55389',
             'New York Fed overnight funding-rate interquartile dispersion, Q02-derived',NY_SOURCE,
             'percentage-point P75 minus P25, a funding-dispersion proxy, not bid-ask spread')],
}
EVENTS={
 "2008":[('2008-09-14',None,'Expansion of dealer liquidity facilities','monetary20080914a.htm'),
         ('2008-09-19','08:30 EDT','Additional funding liquidity programs','monetary20080919a.htm'),
         ('2008-10-07',None,'Commercial paper funding backstop announced','monetary20081007c.htm')],
 "2020":[('2020-03-03','10:00 EST','Out-of-schedule policy rate reduction','monetary20200303a.htm'),
         ('2020-03-15','17:00 EDT','Discount window and funding changes','monetary20200315b.htm'),
         ('2020-03-17','10:45 EDT','Commercial paper funding backstop announced','monetary20200317a.htm'),
         ('2020-03-23','08:00 EDT','Additional credit and market-functioning measures','monetary20200323b.htm')],
}
SPAN=7
CALIBRATION=35
RULE_LABELS={'volatility':'Trailing volatility','ewma_shock':'EWMA absolute change','combined':'Combined fictional level score'}
LABEL_SCOPE=('Selected funded-market policy actions, not comprehensive labels of market stress. '
             'Outside these events dates are unknown; historical false alarms and market detection accuracy are unavailable.')
TIMING_SCOPE=('Release days and published clocks are documentary. Archived rate rows are observation dates, not original release vintages. '
              'Same-day direction is withheld. Pre/post event offsets are descriptive proximity, not actionable advance detection, causal association, or return prediction. '
              'Nearby event windows overlap and are not statistically independent.')


def classify(rows,day,cutoff,rule,gap):
    last=day+timedelta(days=SPAN)
    chosen=[(core.day(r['date']),r['above_cutoff'][rule]) for r in rows if abs((core.day(r['date'])-day).days)<=SPAN]
    after=[(d,x) for d,x in chosen if d>day]
    before=[(d,x) for d,x in chosen if d<day]
    prior=next((d for d,x in reversed(before) if x),None)
    post=next((d for d,x in after if x),None)
    same=next((x for d,x in chosen if d==day),None)
    gaps=sum((b[0]-a[0]).days>gap for a,b in zip(chosen,chosen[1:]))
    tail_unsupported=(not after or (last-after[-1][0]).days>gap or (after[0][0]-day).days>gap)
    full=cutoff>=last and not gaps and not tail_unsupported and all(x is not None for _,x in after)
    state=('post-flag-observed' if post is not None else
           'no-post-flag-in-supported-window' if full else 'cutoff-or-coverage-insufficient')
    return dict(prior_flag=prior.isoformat() if prior else None,
                prior_calendar_days=(prior-day).days if prior else None,
                same_day_flag=same,same_day_direction=None,
                first_post_flag=post.isoformat() if post else None,
                post_calendar_days=(post-day).days if post else None,
                before_available=sum(x is not None for _,x in before),
                after_available=sum(x is not None for _,x in after),
                coverage_gaps=gaps,horizon_end=last.isoformat(),complete_supported_window=full,state=state)


def assess_observed_proxy(sources,gap):
    treasury=sources['treasury-10y']['holdout']
    funding={r['date']:r['value'] for r in sources['nyfed-dispersion']['holdout']}
    quality=[]
    for wide in (.06,.08,.10):
        truth=[]
        for r in treasury:
            based=funding.get(r['date'])
            truth.append(None if based is None else False if based<=.02 else True if based>=wide else None)
        metrics={rule:core.evaluate_labels(treasury,truth,rule,gap)
                 for rule in sources['treasury-10y']['calibration']['thresholds']}
        quality.append(dict(wide_percentage_points=wide,tight_percentage_points=.02,comparison=metrics,
                            labeled_tight_rows=sum(x is False for x in truth),
                            labeled_wide_rows=sum(x is True for x in truth),
                            unknown_rows=sum(x is None for x in truth)))
    return dict(authored_reference='Cross-source observation-date labels from the independently published funding-rate dispersion. Primary wide ≥8 bp; tight ≤2 bp. Values between, nonscheduled dates and unmatched rows are unknown.',
                results=quality,scope='The proxy is not independent trader truth. Same-date observations are retrospective labels only; publication times are not reconstructed. False flags mean Treasury flags on a tight-dispersion label, not on a generally calm market. Complete-episode delay excludes broad-market interpretations. Threshold sensitivity at 6/8/10 bp does not choose a winner.')


def find_result(f):
    if set(f)!=set(DEFAULT) or not all(isinstance(v,str) and len(v)<=32 for v in f.values()):
        raise ValueError('Use only the supplied bounded replay controls.')
    period=f['period']
    if period not in PERIODS:raise ValueError('Choose an archived 2008 or 2020 case.')
    lo,archive_end=map(core.day,PERIODS[period]);asof=core.day(f['asof'])
    if asof<lo or asof>archive_end:
        raise ValueError(f'Choose a cutoff inside the {period} archival dates {lo} to {archive_end}.')
    window=core.whole(f['window'],3,22,'Trailing window')
    q=core.number(f['percentile'],.8,.995,'Calibration quantile')
    gap=core.whole(f['gap'],1,15,'Maximum gap')
    sources={}
    for id,path,sha,name,url,unit in SOURCES[period]:
        raw=core.read_archive(path,sha)
        r=core.analyze(raw,name,'yield_pct',asof,CALIBRATION,window,q,gap,300)
        sensitivity=[]
        for candidate in dict.fromkeys((max(.8,round(q-.025,4)),q,min(.995,round(q+.015,4)))):
            alt=r if candidate==q else core.analyze(raw,name,'yield_pct',asof,CALIBRATION,window,candidate,gap,300)
            sensitivity.append(dict(quantile=candidate,flags={k:v['flagged_rows'] for k,v in alt['comparison'].items()}))
        sources[id]=dict(sensitivity=sensitivity,name=name,source_url=url,source_sha256=sha,value_units=unit,feature_units='basis-point changes',
                         observation_dates=r['visible_observations'],calibration=r['calibration'],
                         features_sha256_through_cutoff=r['visible_feature_sha256'],holdout=r['replay'],
                         flag_counts={k:{'flags':v['flagged_rows'],'scored_rows':v['scored_rows']}
                                      for k,v in r['comparison'].items()})
    events=[]
    for date,clock,name,ref in EVENTS[period]:
        day=core.day(date)
        # Policy releases are annotations only. They are never features, calibration labels, or cutoff inputs.
        if day>asof:continue
        evidence={id:{rule:classify(s['holdout'],day,asof,rule,gap) for rule in s['calibration']['thresholds']}
                  for id,s in sources.items()}
        events.append(dict(release_date=date,release_clock_local=clock,policy_action=name,reference=FED+ref,evidence=evidence))
    dates=[{r['date'] for r in x['holdout'] if r['feature_state']=='measured'} for x in sources.values()]
    overlap=len(set.intersection(*dates)) if len(dates)>1 else None
    return dict(schema=SCHEMA,settings=dict(f),asof_observation_date=asof.isoformat(),
                incompleteness=TIMING_SCOPE,labels=LABEL_SCOPE,source_cases=sources,release_events=events,
                comparable_complete_holdout_dates=overlap,window_calendar_days=SPAN,
                observed_funding_proxy_assessment=assess_observed_proxy(sources,gap) if period=='2020' else None,
                notes='No automated updates, execution, price/holding data, or prospective alerts.',
                source_terms={'url':NY_TERMS,'notice':NY_NOTICE,'derivation':'Q02 computes P75 minus P25. No source endorsement.'}
                             if period=='2020' else None)


def receipt(r):
    return {'schema':'q02-policy-receipt-1','settings':r['settings'],
            'source_hashes':{i:s['source_sha256'] for i,s in r['source_cases'].items()},
            'result_sha256':hashes.digest(hashes.canonical(r))}


def reopen(text):
    if not text or len(text.encode())>8000:raise ValueError('Use a small exact policy replay receipt.')
    def pairs(seq):
        d={}
        for k,v in seq:
            if k in d:raise ValueError('Duplicate receipt field.')
            d[k]=v
        return d
    obj=json.loads(text,object_pairs_hook=pairs)
    if not isinstance(obj,dict) or set(obj)!={'schema','settings','source_hashes','result_sha256'} or obj['schema']!='q02-policy-receipt-1':
        raise ValueError('Not an exact policy replay receipt.')
    if not isinstance(obj['settings'],dict):raise ValueError('Receipt settings invalid.')
    r=find_result(obj['settings'])
    if receipt(r)!=obj:raise ValueError('Result or source fingerprint differs; no alternate dataset substituted.')
    return r


def import_declared_vintage(text,permission):
    """Observe one user-authorized DFF snapshot at its declared vintage, never before."""
    if permission!='yes':raise ValueError('Confirm you are authorized to use this local snapshot.')
    raw=text.replace('\r\n','\n').replace('\r','\n').encode()
    if not 0<len(raw)<=24000:raise ValueError('Use a bounded local snapshot CSV.')
    out=StringIO();write=csv.writer(out,lineterminator='\n')
    write.writerow(('date','value','breadth','stress'))
    try:
        rows=csv.reader(StringIO(raw.decode('utf-8-sig')),strict=True)
        h=next(rows,[])
        if len(h)!=2 or h[0].lower() not in ('date','observation_date') or not (rx:=re.fullmatch(r'DFF_(\d{4})(-?)(\d{2})\2(\d{2})',h[1])):
            raise ValueError('Use an authorized 2-column DFF vintage CSV, e.g. observation_date,DFF_20200320.')
        vintage=core.day('-'.join(rx.group(j) for j in (1,3,4)))
        previous=None;withheld=0
        for n,row in enumerate(rows,1):
            if n>365 or len(row)!=2:raise ValueError('Select no more than 365 dated vintage observations.')
            date=core.day(row[0]); val=row[1]
            if previous is not None and date<=previous:raise ValueError('Snapshot dates must be unique and ascending.')
            previous=date
            if val in ('','.'):
                withheld+=1
                if date<=vintage:write.writerow((row[0],'','',''))
                continue
            if date>vintage:raise ValueError('A dated numeric observation after the declared vintage is not admissible.')
            core.number(val,-10,50,'Federal funds percent')
            write.writerow((row[0],val,'',''))
    except csv.Error:raise ValueError('Snapshot CSV syntax is invalid.') from None
    selected=out.getvalue().encode()
    replay=core.analyze(selected,'Operator-declared authorized DFF vintage','yield_pct',vintage,35,8,.975,6,30)
    return dict(vintage_date=vintage.isoformat(),source_sha256=hashes.digest(raw),withheld_blank_rows=withheld,
                dates=replay['visible_observations'],last_observation_date=replay['last_observation_date'],
                comparison={k:{'flags':v['flagged_rows'],'scored':v['scored_rows']} for k,v in replay['comparison'].items()},
                scope='One local operator declaration. The provider, historical availability, rights and CSV vintage are not independently authenticated. No raw upload storage, input substitution, before-vintage availability, or network refresh. Unsupported dates are not imputed.')
