"""Portable offline Q02 comparison of causal rolling stress-proxy detectors."""
import csv
from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics as st

import q02

PATH=Path(__file__).resolve().parent
TREASURY=PATH/"forge_data"/"treasury_10y_2020_early.csv"
TREASURY_10Y_SHA256="e44f1b32091b1a90053a4de35c97f3a91da6901a56e44a2325a7385fb2734787"
MAX_BYTES=200_000
MAX_ROWS=2400
HEADERS=("date","value","breadth","stress")
ISO=re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",re.ASCII)
DEC=re.compile(r"-?[0-9]{1,12}(?:\.[0-9]{1,10})?",re.ASCII)
INT=re.compile(r"[0-9]{1,4}",re.ASCII)
DETECTORS=("volatility","ewma_shock","combined")


def read_archive(path,expected,limit=MAX_BYTES):
    """Check an exact shipped source against a code-bound identity, not a mutable receipt."""
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected a regular pinned Treasury archive file.")
    with path.open("rb") as f:raw=f.read(limit+1)
    if not 0<len(raw)<=limit or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError(f"Pinned Treasury archive fingerprint differs: {path.name}. No alternate input was substituted.")
    return raw


def day(s):
    if not ISO.fullmatch(s): raise ValueError("Expected YYYY-MM-DD.")
    d=date.fromisoformat(s)
    if not 1970 <= d.year <= 2099: raise ValueError("Use a date in 1970–2099.")
    return d


def whole(s,lo,hi,label):
    if not INT.fullmatch(s) or not lo<=int(s)<=hi:
        raise ValueError(f"{label} must be a whole number from {lo} to {hi}.")
    return int(s)


def number(s,lo,hi,label,empty=False):
    if s=="" and empty:return None
    if not DEC.fullmatch(s): raise ValueError(f"{label} requires a bounded decimal.")
    n=float(s)
    if not lo<=n<=hi:raise ValueError(f"{label} is outside its accepted range.")
    return n


@dataclass(frozen=True)
class Row:
    day: date
    value: float | None
    breadth: float | None
    truth: bool | None


def parse(raw, kind):
    if kind not in ("level","yield_pct"):raise ValueError("Select a supported observation measure.")
    if len(raw)>MAX_BYTES:raise ValueError("CSV exceeds 200,000 bytes.")
    try:
        rdr=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
        if tuple(next(rdr,[]))!=HEADERS:
            raise ValueError("Expected date,value,breadth,stress columns in order.")
        result=[]
        for n,line in enumerate(rdr,2):
            if n>MAX_ROWS+1 or len(line)!=4:
                raise ValueError(f"Invalid CSV width or maximum row count at row {n}.")
            d,s,b,t=line
            stamp=day(d)
            if result and stamp<=result[-1].day:
                raise ValueError("Dates must be strictly increasing and unique.")
            value=number(s,1e-8,1e12,"Level",True) if kind=="level" else number(s,-10,50,"Nominal yield percent",True)
            if kind=="yield_pct" and b!="":
                raise ValueError("Yield replay does not use a market breadth field.")
            breadth=number(b,0,1,"Advancing-constituent fraction",True)
            if t not in ("","0","1"):raise ValueError("Stress labels use 1, 0 or blank (unknown).")
            result.append(Row(stamp,value,breadth,None if t=="" else t=="1"))
    except (UnicodeError,csv.Error):
        raise ValueError("Import expects valid UTF-8 CSV.") from None
    if not result: raise ValueError("No observations in CSV.")
    return result


def demo_raw(seed):
    start=date(2023,1,2)
    out=io.StringIO(newline="")
    w=csv.writer(out,lineterminator="\n")
    w.writerow(HEADERS)
    for i,(_,level,breadth,label) in enumerate(q02.fixture(seed, True)):
        d=start+timedelta(days=i)
        w.writerow((d.isoformat(),f"{level:.9f}",f"{breadth:.9f}",1 if label!="ordinary" else 0))
    return out.getvalue().encode()


def quantile(vals,q):
    ordered=sorted(vals)
    return ordered[max(0,math.ceil(q*len(ordered))-1)]


def compute_features(rows, size, kind, max_gap):
    features=[]
    alpha=.35
    for i in range(len(rows)):
        if i<size:
            features.append(None);continue
        recent=rows[i-size:i+1]
        if any(x.value is None for x in recent) or any((b.day-a.day).days>max_gap for a,b in zip(recent,recent[1:])):
            features.append(None);continue
        levels=[x.value for x in recent]
        if kind=="level":
            moves=[math.log(b/a)*100 for a,b in zip(levels,levels[1:])]
        else:
            moves=[(b-a)*100 for a,b in zip(levels,levels[1:])]
        ewma=abs(moves[0])
        for v in moves[1:]:ewma=(1-alpha)*ewma+alpha*abs(v)
        values={"volatility":st.pstdev(moves),"ewma_shock":ewma}
        if kind=="level":
            values["drawdown_pct"]=100*(1-levels[-1]/max(levels))
            tail=[x.breadth for x in recent[1:]]
            values["breadth_pressure"]=(1-st.mean(tail)) if all(x is not None for x in tail) else None
        features.append(values)
    return features


def score_rules(rows,features,kind,calibration,percentile):
    fit=[x for x in features[:calibration] if x is not None]
    if len(fit)<10:raise ValueError("Calibration has fewer than 10 complete trailing windows; check gaps or increase calibration.")
    limits={k:quantile([x[k] for x in fit],percentile) for k in DETECTORS[:2]}
    names=list(DETECTORS[:2])
    dims=[]
    if kind=="level":
        use_breadth=sum(x["breadth_pressure"] is not None for x in fit)>=10
        dims=["volatility","drawdown_pct"]+(["breadth_pressure"] if use_breadth else [])
        usable=[x for x in fit if all(x[k] is not None for k in dims)]
        scale={k: max(quantile([x[k] for x in usable],percentile),1e-8) for k in dims}
        def level_score(f):
            return st.median(f[k]/scale[k] for k in dims) if all(f[k] is not None for k in dims) else None
        limits["combined"]=quantile([level_score(x) for x in usable],percentile)
        names.append("combined")
    output=[]
    for i,p in enumerate(features[calibration:],calibration):
        values={k:None for k in names}
        if p is not None:
            values.update({k:p[k] for k in names[:2]})
            if dims:values["combined"]=level_score(p)
        hits={k:(v>limits[k]) if v is not None else None for k,v in values.items()}
        output.append({"date":rows[i].day.isoformat(),"value":rows[i].value,"breadth":rows[i].breadth,
                       "features":values,"above_cutoff":hits,"feature_state":"measured" if p is not None else "missing_or_gap_window"})
    return output,limits,dims,len(fit)


def evaluate_labels(replay, truth, rule, max_gap=None):
    dates=[day(x["date"]) for x in replay] if max_gap is not None else ()
    def gap_at(i):
        return (dates[i]-dates[i-1]).days if dates and 0<i<len(dates) else None
    def separate(i):
        gap=gap_at(i)
        return gap is not None and gap>max_gap
    available=[(i,p["above_cutoff"][rule],label) for i,(p,label) in enumerate(zip(replay,truth)) if p["above_cutoff"][rule] is not None]
    ordinary=[(i,x) for i,x,v in available if v is False]
    stress=[(i,x) for i,x,v in available if v is True]
    all_alerts=[i for i,x,v in available if x]
    episodes=[]
    idx=0
    while idx < len(truth):
        if truth[idx] is not True:
            idx+=1; continue
        end=idx+1
        while end<len(truth) and truth[end] is True and not separate(end):end+=1
        known_onset=idx>0 and truth[idx-1] is False and not separate(idx)
        known_end=end<len(truth) and truth[end] is False and not separate(end)
        hit=next((i for i in all_alerts if idx<=i<end),None)
        # A near pre-onset flag is descriptive and remains a false positive if labeled ordinary.
        behind=next((i for i in reversed(all_alerts) if max(0,idx-5)<=i<idx and truth[i] is False
                     and all(v is False for v in truth[i:idx])
                     and not any(separate(k) for k in range(i+1,idx+1))),None) if known_onset else None
        entry={"first_label_date":replay[idx]["date"],"last_label_date":replay[end-1]["date"],
                         "observed_onset":known_onset,"observed_end":known_end,
                         "first_hit_date":replay[hit]["date"] if hit is not None else None,
                         "delay_observations":hit-idx if hit is not None and known_onset else None,
                         "nearest_pre_onset_alert_offset":behind-idx if behind is not None else None}
        if separate(idx):entry["onset_censored_calendar_gap_days"]=gap_at(idx)
        if separate(end):entry["end_censored_calendar_gap_days"]=gap_at(end)
        episodes.append(entry)
        idx=end
    complete=[e for e in episodes if e["observed_onset"] and e["observed_end"]]
    delays=[e["delay_observations"] for e in complete if e["delay_observations"] is not None]
    return {"scored_rows":len(available),"flagged_rows":len(all_alerts),
            "ordinary_labeled_scored":len(ordinary),"ordinary_false_flags":sum(x for _,x in ordinary) if ordinary else None,
            "stress_labeled_scored":len(stress),"stress_detected_rows":sum(x for _,x in stress) if stress else None,
            "complete_labeled_episodes":len(complete) if any(v is not None for v in truth) else None,
            "detected_complete_episodes":len(delays) if any(v is not None for v in truth) else None,
            "median_delay_observations_detected_only":st.median(delays) if delays else None,
            "episode_records":episodes}


def analyze(raw,source,kind,asof,calibration,window,percentile,max_gap,view_count=90):
    visible=[x for x in parse(raw,kind) if x.day<=asof]
    if len(visible) <= calibration or calibration < window+10:
        raise ValueError("As-of coverage must leave a holdout after calibration and at least 10 calibration windows.")
    fs=compute_features(visible,window,kind,max_gap)
    replay,limits,dims,nfit=score_rules(visible,fs,kind,calibration,percentile)
    truth=[x.truth for x in visible[calibration:]]
    metrics={rule:evaluate_labels(replay,truth,rule,max_gap) for rule in limits}
    for row,label in zip(replay,truth):row["score_only_label"]=label
    normalized=[[v.day.isoformat(),v.value,v.breadth] for v in visible]
    return {"schema":"q02-forge-replay-1","measure":kind,"source":source,"asof_inclusive":asof.isoformat(),
            "source_state":"older_than_7_calendar_days" if (asof-visible[-1].day).days>7 else "within_7_calendar_days",
            "last_observation_date":visible[-1].day.isoformat(),"visible_observations":len(visible),
            "visible_feature_sha256":hashlib.sha256(json.dumps(normalized,separators=(",",":")).encode()).hexdigest(),
            "visible_scoring_label_sha256":hashlib.sha256(json.dumps(truth,separators=(",",":")).encode()).hexdigest(),
            "feature_units":"percent log changes and percent drawdown" if kind=="level" else "basis-point changes in nominal yield, not returns",
            "calibration":{"first":visible[0].day.isoformat(),"last":visible[calibration-1].day.isoformat(),
                           "observations":calibration,"complete_windows":nfit,"quantile":percentile,"thresholds":limits},
            "trailing_changes":window,"maximum_calendar_gap_days":max_gap,"combined_components":dims,
            "holdout_observations":len(replay),"holdout_labeled_rows":sum(x is not None for x in truth),
            "comparison":metrics,"replay":replay[-view_count:],"chart_tail_observations":min(view_count,len(replay)),
            "notes":"Features use only observation dates through each recorded row. Labels never tune thresholds. Imported publication times, later revisions, and missing scheduled days are not independently known. No trading signals or live monitoring."}


def checked(fields):
    f=fields
    source=f["source"];raw_text=f["csv"]
    if source not in ("fictional","treasury","operator"):raise ValueError("Unknown source mode.")
    if source!="operator" and raw_text.strip():raise ValueError("Select Authorized local CSV to analyze local rows.")
    if source=="treasury":
        kind="yield_pct";raw=read_archive(TREASURY,TREASURY_10Y_SHA256);origin="Archived U.S. Treasury nominal 10Y CMT, Jan–Apr 2020 (unlabeled rate data)"
    elif source=="fictional":
        seed=whole(f["seed"],1,9999,"Fictional seed")
        kind="level";raw=demo_raw(seed);origin=f"Fictional price/breadth generator (seed {seed}), no exchange calendar"
    else:
        kind=f["measure"];raw=raw_text.encode("utf-8");origin="Operator-authorized CSV; series/vintage not independently authenticated"
    result=analyze(raw,origin,kind,day(f["asof"]),whole(f["calibration"],20,1000,"Calibration"),
                   whole(f["window"],3,60,"Trailing window"),
                   number(f["percentile"],.8,.995,"Calibration quantile"),whole(f["gap"],1,30,"Maximum gap"),
                   whole(f["view"],10,300,"View rows"))
    result["input_type"]=source
    return result
