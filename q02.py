"""Q02 offline synthetic regime replay. Educational, not market advice."""
import argparse, html, json, math, random, statistics
from pathlib import Path

CAL=120
WINDOW=12
EPISODES=((155,175,"downside shock"),(221,246,"persistent selling"),(292,306,"thin breadth"))

def fixture(seed, stress):
    rng=random.Random(seed); price=100.; rows=[]
    for t in range(340):
        mode=next((m for a,b,m in EPISODES if a<=t<b),"ordinary") if stress else "ordinary"
        drift,sigma,rel={
          "ordinary":(.0002,.005,.0),
          "downside shock":(-.010,.018,-.003),
          "persistent selling":(-.005,.004,-.002),
          "thin breadth":(-.001,.007,-.007)
        }[mode]
        if 265<=t<279: drift,sigma,rel=.012,.016,.004
        common=rng.gauss(drift,sigma)
        stocks=[common+rng.gauss(rel,.006) for _ in range(24)]
        ret=(common+statistics.mean(stocks))/2
        price*=math.exp(ret)
        rows.append((ret,price,sum(x>0 for x in stocks)/len(stocks),mode))
    return rows

def empirical(xs,p=.975):
    y=sorted(xs)
    return y[min(len(y)-1,math.ceil(p*len(y))-1)]

def features(rows, i):
    w=rows[i-WINDOW+1:i+1]
    return (statistics.pstdev(x[0] for x in w), 1-rows[i][1]/max(x[1] for x in w),
            1-statistics.mean(x[2] for x in w))

def calibration(rows):
    fs=[features(rows,t) for t in range(WINDOW-1,CAL)]
    limits=tuple(empirical(x) for x in zip(*fs))
    def combined(f):return statistics.median(v/max(lim,1e-12) for v,lim in zip(f,limits))
    return (limits,empirical([combined(f) for f in fs]))

def predict(rows):
    if len(rows)<CAL:
        raise ValueError("fewer than 120 calibration observations")
    limits,cut=calibration(rows); out=[]
    for t in range(CAL,len(rows)):
        v,d,b=features(rows,t)
        score=statistics.median(x/max(y,1e-12) for x,y in zip((v,d,b),limits))
        out.append(dict(day=t, volatility=v, drawdown=d, declining_fraction=b, score=score,
                        volatility_alert=v>limits[0], combined_alert=score>cut))
    return out

def assess(rows, predictions, key):
    tps=fps=positives=negatives=0; delays=[]; episodes=0
    for r in predictions:
        t=r["day"]; is_stress=rows[t][3]!="ordinary"
        positives+=is_stress; negatives+=not is_stress
        tps+=is_stress and r[key]; fps+=(not is_stress) and r[key]
    for a,b,m in EPISODES:
        if a>=len(rows) or rows[a][3]!=m:continue
        episodes+=1
        hits=[r["day"]-a for r in predictions if a<=r["day"]<b and r[key]]
        delays.append(min(hits) if hits else None)
    return dict(stress_days=positives,ordinary_days=negatives,stress_alert_days=tps,
                ordinary_alert_days=fps, detected_episodes=sum(d is not None for d in delays),
                total_episodes=episodes, episode_delays=delays)

def evaluate():
    result={"scope":"Fictional daily price/breadth replay only. No trading signal or advice.", "calibration":CAL,"window":WINDOW,"runs":[]}
    for seed in (2407,2411,2417,2423,2437,2441):
        for stress in (False,True):
            rs=fixture(seed,stress); ps=predict(rs)
            result["runs"].append(dict(seed=seed,scenario="mixed regimes" if stress else "ordinary incl. upside turbulence",
                 volatility=assess(rs,ps,"volatility_alert"),combined=assess(rs,ps,"combined_alert")))
    result["example_replay"]=[{**r,"fixture_regime":fixture_example[r["day"]][3]} for fixture_example in [fixture(2407,True)] for r in predict(fixture_example)]
    return result

def aggregate(a, group, method):
    vals=[r[method] for r in a["runs"] if r["scenario"]==group]
    return [sum(v[k] for v in vals) for k in ("stress_alert_days","stress_days","ordinary_alert_days","ordinary_days","detected_episodes","total_episodes")]

def render(a):
    def row(xs,heading=False):
        tag='th scope="col"' if heading else 'td'
        return "<tr>"+"".join(f"<{tag}>{html.escape(str(x))}</{'th' if heading else 'td'}>" for x in xs)+"</tr>"
    headers=row(("Scenario","Method","Stress alert days","Stress days","Ordinary alert days","Ordinary days","Detected episodes","Episodes"),True)
    body="".join(row([g,m,*aggregate(a,g,m)]) for g in dict.fromkeys(r["scenario"] for r in a["runs"]) for m in ("volatility","combined"))
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Q02 Synthetic Regime Replay</title><style>body{font:16px/1.55 system-ui;color:#172033;max-width:68rem;margin:2rem auto;padding:0 1rem} td,th{padding:.5rem;text-align:left;border-bottom:1px solid #64748b}caption{text-align:left;font-weight:bold}.scroll{overflow:auto}.scroll:focus{outline:2px solid #1d4ed8}</style></head><body><main><h1>Q02: Synthetic Regime Replay</h1><p>Fictional daily prices and breadth only. No real market data, trading, or advice.</p><p>Each simulated stream calibrates on its first 120 observations. Alerts use a trailing 12-day window as of that day's close. Ordinary runs include upside turbulence.</p><div class="scroll" tabindex="0" aria-label="Scrollable validation table"><table><caption>Alerts and episode detection across six synthetic seeds</caption><thead>"""+headers+"</thead><tbody>"+body+"""</tbody></table></div><p>Every alert outside a scripted stress window counts as false, even recovery-window spillover. Delays are stored in JSON; a null delay is a miss. These results do not show real-market performance.</p></main></body></html>"""

def check():
    rs=fixture(2407,True); p=predict(rs)
    assert rs==fixture(2407,True)
    assert p[:50]==predict(rs[:170])
    assert p[:50]==predict(rs[:170]+[(.9,1000,.0,"evil labels")]*170)[:50]
    assert p==predict([(r,s,b,"altered truth") for r,s,b,_ in rs])
    assert [x["day"] for x in p]==list(range(CAL,len(rs)))
    assert len(predict(rs[:CAL]))==0
    try: predict(rs[:CAL-1])
    except ValueError:pass
    else:raise AssertionError("short input accepted")
    assert sum(x[3]!="ordinary" for x in rs)==59
    assert assess(rs,[{"day":d,"x":d==223} for d in range(CAL,340)],"x")["episode_delays"]==[None,2,None]
    assert 'scope="col"' in render(evaluate())
    return 10

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True,help="new output directory")
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args(); data=evaluate()
    if a.self_test:data["checks_passed"]=check()
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"report.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (a.output/"report.html").write_text(render(data)+"\n",encoding="utf-8")
if __name__=="__main__":main()
