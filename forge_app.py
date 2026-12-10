"""Run the separate, local-only Q02 causal stress replay."""
import argparse
from http.server import BaseHTTPRequestHandler,HTTPServer
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs

import forge_replay as replay
import curve_study
import curve_view
import policy_replay as policy
import policy_view
import proxy_benchmark
from forge_ui import DEFAULT,form

HERE=Path(__file__).resolve().parent
CSP="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"


def dump(d):return json.dumps(d,indent=2,allow_nan=False)+"\n"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup();self.request.settimeout(6)
    def log_message(self,*_):pass
    def respond(self,status,body,mime="text/html; charset=utf-8",name=None):
        raw=body.encode("utf-8")
        self.send_response(status)
        for k,v in {"Content-Type":mime,"Content-Length":str(len(raw)),"Cache-Control":"no-store","Content-Security-Policy":CSP,
                    "Referrer-Policy":"same-origin","X-Content-Type-Options":"nosniff"}.items():self.send_header(k,v)
        if name:self.send_header("Content-Disposition",f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(raw)
    def trusted(self):
        host=f"127.0.0.1:{self.server.server_port}"
        if self.headers.get_all("Host")!=[host] or (self.headers.get_all("Origin") or []) not in ([],[f"http://{host}"]) or self.headers.get("Sec-Fetch-Site")=="cross-site":
            self.respond(403,form(error="Use the exact localhost address shown on launch."))
            return False
        return True
    def do_GET(self):
        if not self.trusted():return
        if self.path=="/":self.respond(200,form())
        elif self.path in ("/policy","/policy-2008"):
            self.respond(200,policy_view.form(policy.DEFAULT|{"period":"2008","asof":"2008-11-28"} if self.path=="/policy-2008" else None))
        elif self.path in ("/policy-benchmark","/policy-benchmark/2007-2008","/policy-benchmark/2020","/policy-benchmark.json"):
            try:
                if self.path.endswith(".json"):
                    self.respond(200,dump(proxy_benchmark.report()),"application/json; charset=utf-8","q02-historical-proxy-aggregate.json")
                else:
                    selected=self.path.split("/")[-1]
                    self.respond(200,proxy_benchmark.view(selected if selected in proxy_benchmark.COHORTS else "all"))
            except (OSError,ValueError):
                self.respond(503,proxy_benchmark.view(error="The pinned benchmark is unavailable. No substitute was used."))
        elif self.path=="/study":self.respond(200,curve_view.chooser())
        elif self.path in ("/study-treasury","/study-fictional"):
            self.respond(200,curve_view.form(curve_view.FICTIONAL if self.path=="/study-fictional" else None))
        elif self.path=="/sample.csv":
            self.respond(200,replay.demo_raw(2407).decode(),"text/csv; charset=utf-8","q02-fictional.csv")
        elif self.path=="/local-series.js":
            self.respond(200,(HERE/"forge_local_series.js").read_text(encoding="utf-8"),"text/javascript; charset=utf-8")
        elif self.path=="/legacy":
            self.respond(200,(HERE/"demo"/"report.html").read_text(encoding="utf-8"))
        else:self.respond(404,form(error="No such research page."))
    def do_POST(self):
        if not self.trusted():return
        if self.path in ("/policy-run","/policy-save","/policy-json","/policy-reopen","/policy-vintage"):
            self.policy_post();return
        if self.path in ("/study-run","/study-manifest","/study-json","/study-reopen"):
            self.study_post();return
        if self.path not in ("/run","/result.json"):
            self.respond(404,form(error="No such research action."));return
        if self.headers.get_content_type()!="application/x-www-form-urlencoded" or any(self.headers.get(k) for k in ("Content-Encoding","Transfer-Encoding")):
            self.respond(415,form(error="Use the local input form."));return
        sizes=self.headers.get_all("Content-Length") or []
        if len(sizes)!=1 or not re.fullmatch(r"[0-9]{1,7}",sizes[0],re.ASCII):
            self.respond(400,form(error="Invalid form length."));return
        n=int(sizes[0])
        if n>replay.MAX_BYTES*3+4096:
            self.respond(413,form(error="Form exceeds the local byte limit."));return
        try:
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("Incomplete request.")
            data=parse_qs(raw.decode("ascii"),keep_blank_values=True,strict_parsing=True,errors="strict",max_num_fields=len(DEFAULT))
            if set(data)!=set(DEFAULT) or any(len(v)!=1 for v in data.values()):raise ValueError("Multiple values or missing fields.")
            fields={k:v[0] for k,v in data.items()}
        except (ValueError,UnicodeError):
            self.respond(400,form(error="Unable to read the form."));return
        except OSError:return
        if any(len(v.encode("utf-8"))>(replay.MAX_BYTES if k=="csv" else 32) for k,v in fields.items()):
            self.respond(413,form(error="Input exceeds the local byte limit."));return
        try:res=replay.checked(fields)
        except ValueError as e:self.respond(422,form(fields,error=str(e)));return
        except (OSError,ArithmeticError):self.respond(500,form(error="Local replay failed. No partial data exported."));return
        if self.path=="/result.json":self.respond(200,dump(res),"application/json; charset=utf-8","q02-replay.json")
        else:self.respond(200,form(fields,res))


    def policy_post(self):
        sizes=self.headers.get_all("Content-Length") or []
        if (self.headers.get_content_type()!="application/x-www-form-urlencoded" or
            self.headers.get("Transfer-Encoding") or self.headers.get("Content-Encoding") or
            len(sizes)!=1 or not re.fullmatch(r"[0-9]{1,6}",sizes[0],re.ASCII) or int(sizes[0])>(73000 if self.path=="/policy-vintage" else 26500)):
            self.respond(415,policy_view.form(error="Use the bounded local policy or receipt form."));return
        keys={"manifest"} if self.path=="/policy-reopen" else ({"vintage_csv","permission"} if self.path=="/policy-vintage" else set(policy.DEFAULT))
        f=None
        try:
            size=int(sizes[0]);raw=self.rfile.read(size)
            if len(raw)!=size:raise ValueError("Incomplete request.")
            obj=parse_qs(raw.decode("ascii"),keep_blank_values=True,strict_parsing=True,errors="strict",max_num_fields=len(keys))
            if set(obj)!=keys or any(len(v)!=1 for v in obj.values()):raise ValueError("Use each supplied policy control once.")
            f={k:v[0] for k,v in obj.items()}
            if self.path=="/policy-vintage":
                audit=policy.import_declared_vintage(f["vintage_csv"],f["permission"])
                self.respond(200,policy_view.form(vintage=audit));return
            result=policy.reopen(f["manifest"]) if self.path=="/policy-reopen" else policy.find_result(f)
        except (TypeError,ValueError,ArithmeticError,RecursionError) as exc:
            safe=f if f and set(f)==set(policy.DEFAULT) and all(len(v)<=32 for v in f.values()) else None
            self.respond(422,policy_view.form(safe,error=str(exc)));return
        except OSError:
            self.respond(503,policy_view.form(error="No local archive available; no substitute used."));return
        if self.path=="/policy-save":
            self.respond(200,dump(policy.receipt(result)),"application/json; charset=utf-8","q02-policy-receipt.json")
        elif self.path=="/policy-json":
            self.respond(200,dump(result),"application/json; charset=utf-8","q02-policy-replay.json")
        else:self.respond(200,policy_view.form(result["settings"],result,reopened=self.path=="/policy-reopen"))

    def study_post(self):
        sizes=self.headers.get_all("Content-Length") or []
        if (self.headers.get_content_type()!="application/x-www-form-urlencoded" or
            self.headers.get("Transfer-Encoding") or self.headers.get("Content-Encoding") or
            len(sizes)!=1 or not re.fullmatch(r"[0-9]{1,6}",sizes[0],re.ASCII) or int(sizes[0])>38000):
            self.respond(415,curve_view.chooser(error="Use the bounded study or manifest form."))
            return
        n=int(sizes[0])
        f=None
        reopen=self.path=="/study-reopen"
        keys={"manifest"} if reopen else set(curve_study.DEFAULT)
        try:
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("Incomplete form.")
            obj=parse_qs(raw.decode("ascii"),keep_blank_values=True,strict_parsing=True,errors="strict",max_num_fields=len(keys))
            if set(obj)!=keys or any(len(v)!=1 for v in obj.values()):
                raise ValueError("Use each supplied study control once.")
            f={k:v[0] for k,v in obj.items()}
            result=curve_study.reopen(f["manifest"]) if reopen else curve_study.analyze(f)
        except (TypeError,ValueError,UnicodeError,KeyError,ArithmeticError,RecursionError) as exc:
            hint=str(exc) if isinstance(exc,ValueError) and not isinstance(exc,UnicodeError) else "Study settings or saved manifest did not validate."
            if f is not None and f.get("study_mode") in ("treasury-pair","fictional") and all(len(v)<=32 for v in f.values()):
                self.respond(422,curve_view.form(f,error=hint))
            else:
                self.respond(422,curve_view.chooser(error=hint))
            return
        except OSError:
            self.respond(503,curve_view.chooser(error="Local study inputs could not be read; no substitute used."))
            return
        if self.path=="/study-manifest":
            self.respond(200,dump(curve_study.saved(result)),"application/json; charset=utf-8","q02-exact-study.json")
        elif self.path=="/study-json":
            self.respond(200,dump(result),"application/json; charset=utf-8","q02-window-study.json")
        else:self.respond(200,curve_view.form(result["settings"],results=result,reopened=reopen))


def verify_study(argv):
    p=argparse.ArgumentParser(prog="forge_app.py --verify-study",
                              description="Cold-verify an exact saved event-control study; no source chooser or network.")
    p.add_argument("--verify-study",type=Path,required=True)
    a=p.parse_args(argv)
    try:
        path=a.verify_study
        if not path.is_file() or path.is_symlink():
            raise ValueError("Choose a regular local manifest file.")
        with path.open("rb") as f: raw=f.read(12001)
        if not 0<len(raw)<=12000:
            raise ValueError("Saved study manifest exceeds the small local limit or is empty.")
        print(dump(curve_study.reopen(raw.decode("utf-8"))),end="")
    except (ValueError,OSError,TypeError,KeyError,ArithmeticError,RecursionError) as e:p.error(str(e))


def main():
    args=sys.argv[1:]
    if any(x=="--verify-study" or x.startswith("--verify-study=") for x in args):
        return verify_study(args)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8771)
    p.add_argument("--report",action="store_true")
    p.add_argument("--verify-study",type=Path,help="cold verify a saved event-control study manifest")
    p.add_argument("--input",type=Path)
    for k in DEFAULT:
        if k!="csv":p.add_argument("--"+k,default=DEFAULT[k])
    a=p.parse_args()
    if a.report:
        try:
            fields={k:getattr(a,k) for k in DEFAULT if k!="csv"}|{"csv":""}
            if a.input:
                if not a.input.is_file() or a.input.is_symlink():raise ValueError("Use a regular local CSV file.")
                with a.input.open("rb") as f:raw=f.read(replay.MAX_BYTES+1)
                if len(raw)>replay.MAX_BYTES:raise ValueError("CSV exceeds local limit.")
                fields.update(source="operator",csv=raw.decode("utf-8"))
            print(dump(replay.checked(fields)),end="")
        except (ValueError,OSError,ArithmeticError) as e:p.error(str(e))
        return
    if not 0<=a.port<=65535:p.error("Port outside 0–65535.")
    with HTTPServer(("127.0.0.1",a.port),Handler) as s:
        print(f"Open http://127.0.0.1:{s.server_port}/ (Ctrl+C stops)",flush=True)
        try:s.serve_forever()
        except KeyboardInterrupt:pass


if __name__=="__main__":main()
