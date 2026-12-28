"""Normalize primary Coinbase hourly spot evidence to strict paired 4h proxy bars; no imputation."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from statistics import median

H=3600
B=4*H
START=1769644800
END=1798416000
MARKETS={"WETH":"ETH-USD","cbBTC":"BTC-USD"}
PERIODS=((START, START+3000*H),(START+3000*H,START+6000*H),(START+6000*H,END))

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def iso(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def stamp(s):return int(dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp())
def serialize(x):return json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n"
def num(x):
    v=float(x)
    if not math.isfinite(v) or v<=0:raise ValueError("invalid price or volume")
    return v
def bar(row):
    if len(row)!=6:raise ValueError("wrong column count")
    t=int(row[0]);o,h,l,c=map(num,row[1:5]);v=float(row[5])
    if not math.isfinite(v) or v<0:raise ValueError("invalid volume")
    if t%H or l>min(o,c) or h<max(o,c) or l>h:raise ValueError("invalid timestamp or OHLC")
    return t,(o,h,l,c,v)

def read_asset(root,symbol):
    data={}; receipts=[]
    for i,(start,end) in enumerate(PERIODS,1):
        p=root/f"{symbol}.hourly.{i}.csv";mp=p.with_suffix(".meta.json")
        m=json.loads(mp.read_text())
        with p.open(newline="") as f:rows=list(csv.reader(f))
        if (m["provider"]!="api-exchange-coinbase-com" or m["product_id"]!=symbol or m["granularity"]!=H
            or m["count"]!=len(rows) or m["next_start"] is not None
            or stamp(m["start"])!=start or stamp(m["end"])!=end-H
            or m["observed_at_ms"]<END*1000 or m["expected_buckets"]!=(end-start)//H
            or not m["source_url"].startswith(f"https://api.exchange.coinbase.com/products/{symbol}/candles?")):
            raise ValueError("source page metadata mismatch")
        for r in rows:
            t,OHLCV=bar(r)
            if not start<=t<end or t in data:raise ValueError("misplaced or duplicate hourly record")
            data[t]=OHLCV
        receipts.append({"page":i,"rows":len(rows),"start":iso(start),"end_exclusive":iso(end),
            "normalized_csv_sha256":sha(p),"metadata_sha256":sha(mp),"source_url":m["source_url"],
            "request_id":m["connector_request_id"],"upstream_request_count":m["request_count"],
            "observed_at_ms":m["observed_at_ms"]})
    gaps=sorted(set(range(START,END,H))-set(data))
    # Gap requests are independent bounded checks, never fabricated. They may extend a gap only
    # when actual requested bar exists, and must agree on every already-present neighboring bar.
    checks=[]
    for i,t in enumerate(gaps,1):
        p=root/f"{symbol}.gap.{i}.json"
        if not p.exists():continue
        x=json.loads(p.read_text());m=x["meta"];rows=x["candles"]
        if (m["product_id"]!=symbol or m["granularity"]!=H or m["count"]!=len(rows)
            or stamp(m["start"])!=t-H or stamp(m["end"])!=t+H or m["next_start"] is not None
            or m["observed_at_ms"]<END*1000
            or not m["source_url"].startswith(f"https://api.exchange.coinbase.com/products/{symbol}/candles?")):
            raise ValueError("invalid targeted gap-check metadata")
        seen=set();recovered=False
        for r in rows:
            q,vals=bar([r["time"],r["open"],r["high"],r["low"],r["close"],r["volume"]])
            if q in seen or q not in (t-H,t,t+H) or r["time_iso"]!=iso(q):
                raise ValueError("wrong targeted gap-check records")
            seen.add(q)
            if q in data and data[q]!=vals:raise ValueError("conflicting adjacent source record")
            if q==t:
                data[q]=vals;recovered=True
        checks.append({"gap":iso(t),"actual_rows":len(rows),"recovered":recovered,
                       "normalized_response_sha256":sha(p),"source_url":m["source_url"],
                       "request_id":m["connector_request_id"]})
    missing=sorted(set(range(START,END,H))-set(data))
    return data,{"symbol":symbol,"hourly_completed_rows":len(data),"expected_hours":(END-START)//H,
                 "missing_hourly_utc":[iso(t) for t in missing],"zero_volume_hourly_utc":[iso(t) for t,v in sorted(data.items()) if v[4]==0],"pages":receipts,"targeted_gap_checks":checks}

def aggregate(data):
    out={}
    for t in range(START,END,B):
        if not all(t+i*H in data and data[t+i*H][4]>0 for i in range(4)):continue
        a=[data[t+i*H] for i in range(4)]
        out[t]=(a[0][0],max(x[1] for x in a),min(x[2] for x in a),a[-1][3])
    return out

def segments(times):
    out=[]
    for t in sorted(times):
        if out and out[-1][-1]==t-B:out[-1].append(t)
        else:out.append([t])
    return out

def crosscheck(p,bars):
    native={a:{} for a in MARKETS}
    with p.open(newline="") as f:
        for r in csv.DictReader(f):
            a=r["asset"];t=int(r["ts"])
            if t in native[a]:raise ValueError("duplicate native bar")
            native[a][t]=tuple(num(r[k]) for k in ("open","high","low","close"))
    result={}
    for a in MARKETS:
        ts=sorted(set(bars[a])&set(native[a]))
        errors={}
        for i,k in enumerate(("open","high","low","close")):
            diffs=sorted(abs(bars[a][t][i]/native[a][t][i]-1) for t in ts)
            errors[k]={"median_abs_ratio_difference":median(diffs),"p95_abs_ratio_difference":diffs[math.ceil(.95*len(diffs))-1],"max_abs_ratio_difference":max(diffs)}
        result[a]={"overlap_4h_bars":len(ts),"fields":errors}
    return result

def run(root,output,native=None):
    if output.exists():raise FileExistsError(output)
    output.mkdir(parents=True)
    records={};bars={}
    for a,s in MARKETS.items():
        d,rec=read_asset(root,s);records[a]=rec;bars[a]=aggregate(d)
    common=sorted(set.intersection(*(set(x) for x in bars.values())))
    runs=segments(common);long=max(runs,key=lambda xs:(len(xs),-xs[0]))
    csvpath=output/"paired_4h.csv"
    with csvpath.open("x",newline="") as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(("asset","ts","open","high","low","close"))
        for a in MARKETS:
            for t in common:w.writerow((a,t,*bars[a][t]))
    manifest={"schema_version":1,"dataset_class":"CEX_PROXY","markets":MARKETS,
              "source":"https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles",
              "provenance_note":"Primary Coinbase Exchange hourly spot USD indexed connector records, strict four-hour aggregation; no fill and not DEX execution.",
              "csv_sha256":sha(csvpath),"last_complete_end_utc":iso(common[-1]+B),
              "first_open_utc":iso(common[0]),"paired_bars":len(common),
              "requested_bars":(END-START)//B,"missing_4h_utc":[iso(x) for x in range(START,END,B) if x not in common],
              "contiguous_segments":[{"first_open_utc":iso(x[0]),"end_exclusive_utc":iso(x[-1]+B),"bars":len(x)} for x in runs],
              "longest_contiguous_segment":{"first_open_utc":iso(long[0]),"end_exclusive_utc":iso(long[-1]+B),"bars":len(long)},
              "source_records":records,"exact_requested_300_day_full_run_possible":len(common)==(END-START)//B}
    (output/"hourly_source_audit.json").write_text(serialize(manifest))
    minimal_keys=("schema_version","dataset_class","markets","source","provenance_note","csv_sha256","last_complete_end_utc")
    (output/"paired_manifest.json").write_text(serialize({k:manifest[k] for k in minimal_keys}))
    if native is not None:
        audit={"classification":"CEX_USD_VS_NATIVE_DEX_USDC_DIAGNOSTIC_NOT_EXACT_EXECUTION_PRICE",
            "native_csv_sha256":sha(native),"proxy_csv_sha256":sha(csvpath),"crosscheck":crosscheck(native,bars)}
        (output/"native_price_crosscheck.json").write_text(serialize(audit))
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--inputs",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path);p.add_argument("--native",type=Path)
    a=p.parse_args();run(a.inputs,a.output,a.native)
if __name__=="__main__":main()
