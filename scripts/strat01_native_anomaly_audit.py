"""Post-outcome source-agreement audit; no raw price publication, no tuning."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
from scripts import strat01_weekly_cross_asset as weekly
from scripts import strat01_coinbase_hourly_aggregate as agg

PROXY_SHA="fc3d099469e0355d001fc9b9e339a0e9456bdc9e050f484fa4f17a816665f38f"
NATIVE_SHA="0d6e9aebff641b1e7cb929e35fc5903cc8b0efe55e595eaab93e680bb1cd46cf"
WEEKLY_REPORT_SHA="f64e5cfe90ebe7d38bac7f0ae4da56bbd3ffe1203a63bef066f55aa61004abd7"
THRESHOLDS=(.01,.05,.1,.2,.5)

def load_prices(path):
    out={a:{} for a in weekly.ASSETS}
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            a=r["asset"];t=int(r["ts"])
            if t in out[a]:raise ValueError("duplicate price")
            out[a][t]={k:agg.num(r[k]) for k in ("open","high","low","close")}
    return out

def run(native,native_manifest,proxy,weekly_report):
    if (agg.sha(native)!=NATIVE_SHA or agg.sha(proxy)!=PROXY_SHA
        or agg.sha(weekly_report)!=WEEKLY_REPORT_SHA):raise ValueError("exact source/report hash required")
    n,c=load_prices(native),load_prices(proxy)
    deviations={}
    for a in weekly.ASSETS:
        times=sorted(set(c[a])&set(n[a]));fields={}
        for k in ("open","high","low","close"):
            vals={t:abs(c[a][t][k]/n[a][t][k]-1) for t in times}
            fields[k]={"counts_above_ratio":{str(x):sum(v>x for v in vals.values()) for x in THRESHOLDS},
                "worst_three_utc":[{"time":agg.iso(t),"abs_ratio_difference":vals[t]} for t in
                                   sorted(vals,key=lambda t:(-vals[t],t))[:3]]}
        deviations[a]={"overlap_count":len(times),"fields":fields}
    bars,m,msha=weekly.legacy.load_dataset(native,native_manifest)
    if msha!=weekly.DATA["NATIVE"][2]:raise ValueError("wrong native manifest")
    first,end=weekly.longest_window(bars)
    parent=json.loads(weekly_report.read_text())["all_model_rows"]
    fills_checks=[]
    for rule in weekly.CANDIDATES:
        for k,(rel,fix) in weekly.COSTS.items():
            r=weekly.replay(bars,first,end,rule,weekly.legacy.Cost(rel,fix),"quarter",reps=1,ledger=True)
            match=next(x for x in parent if (x["dataset"],x["model"],x["cost"])==("NATIVE",rule,k))
            if r["daily_marks_sha256"]!=match["daily_marks_sha256"]:raise ValueError("independent mark mismatch")
            observed=[];missing=0
            for f in r["fill_ledger"]:
                a,t=f["asset"],f["ts"]
                if t not in c[a]:missing+=1;continue
                observed.append(abs(c[a][t]["open"]/n[a][t]["open"]-1))
            fills_checks.append({"rule":rule,"cost":k,"matched_model_fill_open_prices":len(observed),
                "unmatched_model_fills":missing,"model_fill_open_price_difference_counts_above_ratio":{
                    str(x):sum(v>x for v in observed) for x in THRESHOLDS},
                "largest_abs_open_ratio_difference":max(observed,default=None),
                "modeled_daily_marks_hash_verified":True})
    return {"classification":"POST_OUTCOME_SOURCE_DIFFERENCE_AND_MODEL_FILL_PRICE_DIAGNOSTIC_NOT_PROOF",
        "ratio_definition":"abs(Coinbase USD / exact Base pool indexed USDC - 1); neither is executable order price",
        "native_normalized_csv_sha256":NATIVE_SHA,"coinbase_normalized_csv_sha256":PROXY_SHA,
        "weekly_report_sha256":WEEKLY_REPORT_SHA,"deviations":deviations,"modeled_fill_time_price_crosscheck":fills_checks,
        "native_intrabar_risk_verified":False,"reason_for_discrepancies_verified":False,
        "rule_parameters_changed":False,"profitability_verified":False,"financial_decision":"NO_GO"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("native","native-manifest","proxy","weekly-report","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args()
    with a.out.open("x",encoding="utf-8") as f:f.write(agg.serialize(run(a.native,a.native_manifest,a.proxy,a.weekly_report)))
if __name__=="__main__":main()
