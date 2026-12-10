"""Q02 paired curve/fictional event-control studies with exact offline replay."""
from datetime import timedelta
from hashlib import sha256
import json
import re

import forge_replay as old
import treasury_curve as treasury

SCHEMA="q02-window-study-v1"
DEFAULT={"study_mode":"treasury-pair","seed":"2407","asof":"2020-04-30","calibration":"35",
         "window":"8","percentile":"0.975","gap":"5",
         "control_start":"2020-02-24","control_end":"2020-03-06",
         "event_start":"2020-03-09","event_end":"2020-03-20"}
NAMES={"2Y":"U.S. Treasury 2-year CMT (nominal %)","10Y":"U.S. Treasury 10-year CMT (nominal %)",
       "fictional":"Labeled fictional market (generated levels / breadth)"}
HEX=re.compile(r"[0-9a-f]{64}")
PAIR_SHA256="2cbf6614c278bfe085195bb50b914300f40ba9dd01ea1e138123a08cc1cac098"
RECEIPT_SHA256="9ec0eb8445eab74b3796b8e939876154520509498dec5d9806d02c56c1b8b452"


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


def scope(a,b):
    a,b=old.day(a),old.day(b)
    if not a<=b or (b-a).days>=90:
        raise ValueError("Use each inclusive window for at most 90 calendar days.")
    return a,b


def choose_source(f):
    if f["study_mode"]=="fictional":
        return {"fictional":old.demo_raw(old.whole(f["seed"],1,9999,"Fictional seed"))},"level",None
    if f["study_mode"]!="treasury-pair":
        raise ValueError("Select a supported historical or fictional study input.")
    raw10=old.read_archive(old.TREASURY,old.TREASURY_10Y_SHA256)
    raw2=old.read_archive(treasury.PAIRED,PAIR_SHA256)
    receipt=json.loads(old.read_archive(treasury.RECEIPT,RECEIPT_SHA256,12000))
    if (digest(raw10)!=receipt["matched_existing_10y_sha256"] or digest(raw2)!=receipt["two_year_csv_sha256"]
        or receipt["url"]!=treasury.URL
        or [r.day for r in old.parse(raw10,"yield_pct")]!=[r.day for r in old.parse(raw2,"yield_pct")]):
        raise ValueError("Paired archive calendars or source hashes differ.")
    return {"2Y":raw2,"10Y":raw10},"yield_pct",receipt


def by_window(data, dates, synthetic):
    lo,hi=dates
    choose=[r for r in data if lo<=old.day(r["date"])<=hi]
    rules={}
    for method in (choose[0]["above_cutoff"] if choose else (data[0]["above_cutoff"] if data else {})):
        measured=[(i,r) for i,r in enumerate(choose) if r["above_cutoff"][method] is not None]
        flags=[(i,r) for i,r in measured if r["above_cutoff"][method] is True]
        known=[r for _,r in measured if r["score_only_label"] is False]
        stress=[r for _,r in measured if r["score_only_label"] is True]
        first=flags[0] if flags else None
        rules[method]={
          "available_rows":len(measured),"flagged_rows":len(flags),
          "flagged_share":len(flags)/len(measured) if measured else None,
          "first_flag_date":first[1]["date"] if first else None,
          "days_from_declared_start":(old.day(first[1]["date"])-lo).days if first else None,
          "observations_from_first_seen":first[0] if first else None,
          "known_ordinary_rows":len(known) if synthetic else None,
          "false_flags_on_known_ordinary":sum(r["above_cutoff"][method] for r in known) if synthetic and known else None,
          "known_labeled_stress_rows":len(stress) if synthetic else None,
          "flags_on_known_stress":sum(r["above_cutoff"][method] for r in stress) if synthetic and stress else None}
    return {"start":lo.isoformat(),"end":hi.isoformat(),"calendar_days":(hi-lo).days+1,
            "listed_observations":len(choose),"methods":rules,"observations":choose}


def paired(left,right):
    a={r["date"]:r for r in left["observations"]}
    b={r["date"]:r for r in right["observations"]}
    overlap=sorted(a.keys()&b.keys())
    results={}
    for k in old.DETECTORS[:2]:
        seen=[(a[d]["above_cutoff"][k],b[d]["above_cutoff"][k]) for d in overlap
              if a[d]["above_cutoff"][k] is not None and b[d]["above_cutoff"][k] is not None]
        results[k]={
            "joint_available":len(seen),"both_flags":sum(x and y for x,y in seen),
            "2y_only":sum(x and not y for x,y in seen),"10y_only":sum(y and not x for x,y in seen)}
    return {"calendar_matched_dates":len(overlap),"detector_overlap":results,
            "rows":[{"date":d,"two_year_pct":a[d]["value"],"ten_year_pct":b[d]["value"],
                     "spread_basis_points":round((b[d]["value"]-a[d]["value"])*100,8)
                     if a[d]["value"] is not None and b[d]["value"] is not None else None}
                    for d in overlap]}


def analyze(fields):
    if set(fields)!=set(DEFAULT) or any(type(v) is not str or len(v)>32 for v in fields.values()):
        raise ValueError("Use the supplied bounded study controls.")
    f={k:v.strip() for k,v in fields.items()}
    asof=old.day(f["asof"])
    control=scope(f["control_start"],f["control_end"])
    event=scope(f["event_start"],f["event_end"])
    if not control[1]<event[0] or event[1]>asof:
        raise ValueError("Control must end before the event starts, and both must end by the as-of observation cutoff.")
    sources,kind,receipt=choose_source(f)
    cfg=(old.whole(f["calibration"],20,1000,"Calibration"),old.whole(f["window"],3,60,"Trailing window"),
         old.number(f["percentile"],.8,.995,"Calibration quantile"),old.whole(f["gap"],1,30,"Maximum gap"))
    work={}
    for k,raw in sources.items():
        run=old.analyze(raw,NAMES[k],kind,asof,*cfg,view_count=old.MAX_ROWS)
        if old.day(run["calibration"]["last"])>=control[0]:
            raise ValueError("Choose both windows strictly after the fixed calibration period.")
        work[k]={"source":NAMES[k],"feature_units":run["feature_units"],"calibration":run["calibration"],
                 "control":by_window(run["replay"],control,kind=="level"),
                 "event":by_window(run["replay"],event,kind=="level")}
    pair={role:paired(work["2Y"][role],work["10Y"][role]) for role in ("control","event")} if kind=="yield_pct" else None
    return {"schema":SCHEMA,"settings":f,"sources":{k:digest(raw) for k,raw in sources.items()},"treasury_source_receipt":receipt,
            "series":work,"paired_summary":pair,
            "limits":"Events and controls are retrospective operator-selected windows. U.S. Treasury archives are nominal percentages, not point-in-time decision vintages or independent market labels. Dates, coverage and no-look-ahead within the recorded series do not prove external publication chronology. No causal link, investment prediction, trade or alert."}


def saved(study):
    base={"schema":SCHEMA,"settings":study["settings"],"source_sha256s":study["sources"],"result_sha256":digest(canonical(study))}
    return {**base,"manifest_sha256":digest(canonical(base))}


def reopen(text):
    if len(text.encode())>12000:
        raise ValueError("Saved study manifest exceeds the small local limit.")
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:
                raise ValueError("Saved study has repeated JSON fields.")
            out[k]=v
        return out
    try:
        doc=json.loads(text,object_pairs_hook=pairs)
    except (json.JSONDecodeError,ValueError,RecursionError):
        raise ValueError("Use a valid exported study manifest.") from None
    if type(doc) is not dict or set(doc)!={"schema","settings","source_sha256s","result_sha256","manifest_sha256"} or doc["schema"]!=SCHEMA:
        raise ValueError("Unsupported saved study schema.")
    base={k:doc[k] for k in doc if k!="manifest_sha256"}
    if digest(canonical(base))!=doc["manifest_sha256"]:
        raise ValueError("Saved study manifest checksum differs.")
    result=analyze(doc["settings"])
    if saved(result)!=doc:
        raise ValueError("Source bytes or computations differ from the saved study; nothing silently replaced.")
    return result
