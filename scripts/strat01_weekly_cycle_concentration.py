#!/usr/bin/env python3
"""Exploratory post-outcome audit only; aggregate modeled cycle concentration."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
try:
    from scripts import strat01_weekly_cross_asset as weekly
except ImportError:
    import strat01_weekly_cross_asset as weekly
REPORT_SHA="f64e5cfe90ebe7d38bac7f0ae4da56bbd3ffe1203a63bef066f55aa61004abd7"

def run(report_path,native_csv,native_manifest,proxy_csv,proxy_manifest):
    raw=report_path.read_bytes()
    if weekly.legacy.sha256(raw)!=REPORT_SHA:
        raise ValueError("Exact parent report digest required")
    report=weekly.legacy.strict_json(raw)
    paths={"NATIVE":(native_csv,native_manifest),"CEX_PROXY":(proxy_csv,proxy_manifest)}
    rows=[]
    for dataset,paths_pair in paths.items():
        bars,m,msha=weekly.legacy.load_dataset(*paths_pair)
        cls,csv_sha,ms,mode=weekly.DATA[dataset]
        if m["dataset_class"]!=cls or m["csv_sha256"]!=csv_sha or msha!=ms:
            raise ValueError("Source mismatch")
        first,end=weekly.longest_window(bars)
        for model in weekly.CANDIDATES:
            for c,(rel,fix) in weekly.COSTS.items():
                r=weekly.replay(bars,first,end,model,weekly.legacy.Cost(rel,fix),mode,reps=1,ledger=True)
                p=next(x for x in report["all_model_rows"] if (x["dataset"],x["model"],x["cost"])==(dataset,model,c))
                if r["daily_marks_sha256"]!=p["daily_marks_sha256"]:
                    raise ValueError("Replayed mark mismatch")
                vals=[f["closed_cycle_pnl"] for f in r["fill_ledger"] if f["side"]=="SELL"]
                pos=[x for x in vals if x>0]
                best=max(pos) if pos else None
                total=sum(vals)
                rows.append({"dataset":dataset,"model":model,"cost":c,"closed_cycles_model_only":len(vals),"winning_cycles":len(pos),"losing_cycles":sum(x<0 for x in vals),"zero_cycles":sum(x==0 for x in vals),"closed_cycle_net_usd":total,
                 "gross_positive_cycle_pnl_usd":sum(pos),"largest_positive_cycle_share_of_gross_positive":best/sum(pos) if best is not None else None,
                 "largest_positive_cycle_share_of_net_closed_pnl_if_net_positive":best/total if best is not None and total>0 else None,
                 "net_closed_pnl_minus_largest_positive_cycle_arithmetic_only_not_replay":total-best if best is not None else None,
                 "ending_open_asset":r["ending_open_asset"],"same_daily_marks_hash":True})
    if len(rows)!=weekly.CANDIDATE_TOTAL:
        raise ArithmeticError("Incomplete audit family")
    return {"schema_version":1,"classification":"POST_OUTCOME_DESCRIPTIVE_CONCENTRATION_AUDIT_ALL_CANDIDATES_NOT_PREREGISTERED_INFERENCE",
     "parent_report_sha256":REPORT_SHA,
     "limitations":["Not predeclared as an inference or qualification gate. No price or cycle-by-cycle ledger released, no strategy changes; arithmetic removal of largest positive cycle is not a replay because subsequent sizing and cash may differ. No selection, statistical p-value, wallet fill or prospective evidence.","Aggregate only, both sources remain historical model inputs."],"rows":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("report","native-csv","native-manifest","proxy-csv","proxy-manifest","out"):
        p.add_argument("--"+name,type=Path,required=True)
    args=p.parse_args()
    inputs=[args.report,args.native_csv,args.native_manifest,args.proxy_csv,args.proxy_manifest]
    if args.out.exists() or any(args.out.resolve()==x.resolve() for x in inputs):
        p.error("--out must be a new separate file")
    ret=run(args.report,args.native_csv,args.native_manifest,args.proxy_csv,args.proxy_manifest)
    with args.out.open("x",encoding="utf-8") as fh:
        fh.write(json.dumps(ret,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":
    main()
