import http.client
from datetime import date,timedelta
import json,math,re,subprocess,sys,unittest
from urllib.parse import urlencode

from forge_replay import checked,analyze,parse,compute_features,evaluate_labels,Row,demo_raw,TREASURY
from forge_ui import DEFAULT

REAL=DEFAULT|{"source":"treasury","asof":"2020-04-30","calibration":"35","window":"8","gap":"5"}


class CausalEvidence(unittest.TestCase):
    def test_real_treasury_scale_and_no_ground_truth(self):
        report=checked(REAL)
        self.assertEqual(report["visible_observations"],83)
        self.assertEqual(report["calibration"]["last"],"2020-02-21")
        self.assertEqual(report["holdout_observations"],48)
        self.assertEqual(report["holdout_labeled_rows"],0)
        self.assertEqual(set(report["comparison"]),{"volatility","ewma_shock"})
        target=next(x for x in report["replay"] if x["date"]=="2020-03-09")
        self.assertEqual(target["value"],.54)
        moves=[-3,-17,-3,-8,0,-10,-18,-20]
        v=math.sqrt(sum(x*x for x in moves)/8-(sum(moves)/8)**2)
        self.assertAlmostEqual(target["features"]["volatility"],v)
        self.assertTrue(target["above_cutoff"]["volatility"])
        for rule in report["comparison"].values():
            self.assertEqual(rule["flagged_rows"],24)
            self.assertIsNone(rule["ordinary_false_flags"])
            self.assertIsNone(rule["detected_complete_episodes"])

    def test_benchmark_ordinary_false_counts_and_complete_delays(self):
        q=checked(DEFAULT)["comparison"]
        self.assertEqual([q[k]["ordinary_false_flags"] for k in q],[45,23,31])
        self.assertEqual([q[k]["stress_detected_rows"] for k in q],[35,43,52])
        self.assertEqual([q[k]["median_delay_observations_detected_only"] for k in q],[3,1,3])
        self.assertEqual([q[k]["detected_complete_episodes"] for k in q],[3,3,3])

    def test_mutating_scoring_truth_never_changes_model_or_alerts(self):
        raw=demo_raw(2407)
        modified=b"\n".join(x[:-1]+(b"0" if x.endswith(b"1") else b"1") for x in raw.rstrip().splitlines()[1:])
        raw_modified=raw.split(b"\n",1)[0]+b"\n"+modified+b"\n"
        args=("custom","level",date(2023,10,1),120,12,.975,4,300)
        a,b=analyze(raw,*args),analyze(raw_modified,*args)
        self.assertEqual(a["calibration"],b["calibration"])
        self.assertEqual(a["visible_feature_sha256"],b["visible_feature_sha256"])
        self.assertNotEqual(a["visible_scoring_label_sha256"],b["visible_scoring_label_sha256"])
        self.assertEqual([r["above_cutoff"] for r in a["replay"]],[r["above_cutoff"] for r in b["replay"]])

    def test_omitting_or_mutating_future_data_cannot_change_result(self):
        raw=demo_raw(2407)
        early=b"\n".join(r for r in raw.rstrip().splitlines() if r.split(b",")[0]<=b"2023-11-01" or r.startswith(b"date"))
        raw_changed=raw.replace(b"2023-12-07,",b"2023-12-08,")
        args=("custom","level",date(2023,11,1),120,12,.975,4,300)
        self.assertEqual(analyze(raw,*args),analyze(early,*args))
        self.assertEqual(analyze(raw,*args),analyze(raw_changed,*args))

    def test_missing_and_large_gaps_suppress_horizon(self):
        start=date(2024,1,1)
        rows=[Row(start+timedelta(days=d),100+d,None,None) for d in [0,1,2,8,9,10,11]]
        f=compute_features(rows,3,"level",4)
        self.assertIsNone(f[5]);self.assertIsNotNone(f[6])
        rows[5]=Row(rows[5].day,None,None,None)
        self.assertIsNone(compute_features(rows,3,"level",4)[6])
        with self.assertRaisesRegex(ValueError,"increasing"):
            parse(b"date,value,breadth,stress\n2023-01-01,1,,0\n2023-01-01,2,,1\n","level")

    def test_independent_lead_lag_oracle_with_unknown_censoring(self):
        flags=[True,False,True,True,False,True,False,None]
        truth=[False,False,True,True,False,None,True,True]
        tape=[{"date":str(i),"above_cutoff":{"x":v}} for i,v in enumerate(flags)]
        m=evaluate_labels(tape,truth,"x")
        self.assertEqual(m["ordinary_false_flags"],1)
        self.assertEqual(m["stress_detected_rows"],2)
        self.assertEqual(m["detected_complete_episodes"],1)
        self.assertEqual(m["episode_records"][0]["nearest_pre_onset_alert_offset"],-2)
        self.assertEqual(m["episode_records"][0]["delay_observations"],0)
        self.assertFalse(m["episode_records"][1]["observed_onset"])
        self.assertFalse(m["episode_records"][1]["observed_end"])


class BrowserHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=subprocess.Popen([sys.executable,"-B","forge_app.py","--port","0"],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        cls.port=int(re.search(r"127.0.0.1:(\d+)",cls.p.stdout.readline())[1])
    @classmethod
    def tearDownClass(cls):
        cls.p.terminate();cls.p.communicate(timeout=5)

    def call(self,path,data=None,headers=None):
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        try:
            h={"Content-Type":"application/x-www-form-urlencoded","Origin":f"http://127.0.0.1:{self.port}"}
            c.request("GET" if data is None else "POST",path,None if data is None else urlencode(data),h|(headers or {}))
            r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
        finally:c.close()

    def test_default_and_archive_local_export(self):
        self.assertIn(b"Market Stress Workbench",self.call("/")[2])
        self.assertEqual(self.call("/sample.csv")[2],demo_raw(2407))
        self.assertIn(b"Volatility baseline",self.call("/run",DEFAULT)[2])
        self.assertIn(b"24/48",self.call("/run",REAL)[2])
        status,h,b=self.call("/result.json",REAL)
        self.assertEqual(status,200);self.assertIn("attachment",h["Content-Disposition"])
        self.assertEqual(json.loads(b),checked(REAL))
        self.assertEqual(h["Cache-Control"],"no-store")

    def test_authorized_local_shape_and_error_states(self):
        opts=REAL|{"source":"operator","measure":"yield_pct","csv":TREASURY.read_text()}
        status,_,b=self.call("/result.json",opts)
        self.assertEqual(status,200)
        self.assertEqual(json.loads(b)["input_type"],"operator")
        self.assertEqual(self.call("/alerts",DEFAULT)[0],404)
        self.assertEqual(self.call("/result.json",REAL,{"Origin":"https://example.invalid"})[0],403)
        marker="</textarea><p>not HTML</p>"
        status,h,b=self.call("/result.json",opts|{"csv":marker})
        self.assertEqual(status,422);self.assertNotIn("Content-Disposition",h);self.assertNotIn(marker.encode(),b)
