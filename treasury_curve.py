"""One-source archive provenance and parsing for a matched US Treasury 2Y/10Y study."""
import argparse
import csv
from datetime import datetime,timezone
import hashlib
import http.client
import io
import json
from pathlib import Path
import sys

import forge_replay as old

HOST="home.treasury.gov"
PATH="/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2020/all?type=daily_treasury_yield_curve&field_tdr_date_value=2020&page&_format=csv"
URL="https://"+HOST+PATH
MAX_RAW=32768
PAIRED=Path(__file__).resolve().parent/"forge_data"/"treasury_2y_2020_early.csv"
RECEIPT=PAIRED.with_name("treasury_2y_2020_source.json")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def projected(raw,column):
    if not 1<=len(raw)<=MAX_RAW or column not in ("2 Yr","10 Yr"):
        raise ValueError("Unsupported source size or maturity.")
    r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    header=r.fieldnames or []
    if len(set(header))!=len(header) or not {"Date","2 Yr","10 Yr"}<=set(header):
        raise ValueError("Unexpected official Treasury CSV schema.")
    rows=[]
    for line in r:
        if None in line or any(x is None for x in line.values()):
            raise ValueError("Malformed source CSV data.")
        day=datetime.strptime(line["Date"],"%m/%d/%Y").date()
        if day.year!=2020:
            raise ValueError("Unexpected archive year.")
        if day.month<=4:
            rows.append((day.isoformat(),line[column].strip(),"",""))
    ordered=sorted(rows)
    if len(ordered)!=83 or len({x[0] for x in ordered})!=83 or ordered[0][0]!="2020-01-02" or ordered[-1][0]!="2020-04-30":
        raise ValueError("Treasury January-April calendar changed.")
    out=io.StringIO(newline="")
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(old.HEADERS)
    writer.writerows(ordered)
    data=out.getvalue().encode()
    old.parse(data,"yield_pct")
    return data


def fetch():
    c=http.client.HTTPSConnection(HOST,timeout=8)
    try:
        c.request("GET",PATH,headers={"Accept":"text/csv","User-Agent":"Q02-private historical curve-archive /0.2"})
        r=c.getresponse()
        if r.status!=200:
            raise ValueError(f"Treasury returned HTTP {r.status}; no retry or redirect.")
        kind=r.getheader("Content-Type","").split(";",1)[0].strip()
        if kind not in ("text/csv","application/octet-stream"):
            raise ValueError("Unexpected Treasury CSV media type.")
        b=r.read(MAX_RAW+1)
        if len(b)>MAX_RAW:
            raise ValueError("Treasury response exceeds the cap.")
        return b
    finally:
        c.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory",type=Path,required=True,help="An existing approved local directory for source proof")
    p.add_argument("--output",type=Path,required=True,help="A new local normalized 2Y CSV")
    a=p.parse_args()
    try:
        receipt=a.output.with_name("treasury_2y_2020_source.json")
        if not a.directory.is_dir() or a.output.exists() or a.output.is_symlink() or receipt.exists() or receipt.is_symlink():
            raise ValueError("Choose an approved proof directory and new projection filenames.")
        raw=fetch()
        first,other=projected(raw,"10 Yr"),projected(raw,"2 Yr")
        if first!=old.TREASURY.read_bytes():
            raise ValueError("Source differs from the accepted matched Treasury snapshot; do not silently replace the prior release.")
        metadata={"url":URL,"retrieved_at_utc":datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "archive_year":2020,"first_observation":"2020-01-02","last_observation":"2020-04-30","rows":83,
            "raw_source_sha256":sha(raw),"matched_existing_10y_sha256":sha(first),"two_year_csv_sha256":sha(other),
            "measure":"nominal constant maturity Treasury yield, percent",
            "origin":"U.S. Department of Treasury daily archival table",
            "vintage_limit":"Retrieved retrospectively; real-time publication or revision vintage not proved."}
        with (a.directory/"treasury-2020-archive-proof.csv").open("xb") as f:f.write(raw)
        with a.output.open("xb") as f:f.write(other)
        with receipt.open("x",encoding="utf-8") as f:json.dump(metadata,f,indent=2);f.write("\n")
        print(json.dumps(metadata,indent=2))
    except (ValueError,OSError,http.client.HTTPException) as e:
        p.exit(2,str(e)+"\n")


if __name__=="__main__":
    main()
