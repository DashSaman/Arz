#!/usr/bin/env python3
"""Frozen offline 6h adaptation of prior weekly economic rules; research only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import sys

from scripts import strat01_primary_sixhour_source_audit as source

ID = "ARZ-PRIMARY-SIXHOUR-WEEKLY-2026-12-28-V1"
BASE_COMMIT = "b7630d0b9053427a1bfed0f1b9956871a1daca79"
PINS = {
    "strat01_historical_compounding.py": "6f690e1fd919a20841060d8fcb4c8af0a49d9702fe97a74312d1a0c8c4917b19",
    "strat01_weekly_cross_asset.py": "046a964ae4a3019f2528763ff49c5df1682e6143e0c2d5685137ad2f26cdb515",
    "strat01_primary_sixhour_source_audit.py": "8a67ceedfae82c837ff17a615a74e229c19efa6402e07822a9017b7dd470a5ce",
}
INPUT_PINS = {
    "BTC-USD": ("4c01bfad35b06b8a27b78b537fd1182a1ed749a48e0339449672ad67f496c299", "faccdb1c17db12457f8171c10c82ab2b002c6286c52a77d8bc5fb06cd8ce3bdf"),
    "ETH-USD": ("a8bdee79d86333f67ff7d054264f5cc8ec0ed0936d0e4efb529785e50481ab0d", "852e3ad10a7a31002fa7888f9b4b301a5e4230c2131c2f09cb086506aafd3e25"),
}
STEP, DAY, WARMUP = 21600, 86400, 130
ASSETS = ("ETH-USD", "BTC-USD")  # same economic tie priority as WETH, cbBTC
ERAS = (("2018-2020", "2018-01-01", "2021-01-01"), ("2021-2023", "2021-01-01", "2024-01-01"), ("2024-2026", "2024-01-01", "2026-12-28"))
MULTIPLICITY = 72  # retain prior 48 comparisons + new 24, never loosen original adjustment
PROTOCOL = Path(__file__).resolve().parents[1] / "research/strat01/2026-12-28-primary-sixhour-weekly-protocol.json"


def require(v, msg):
    if not v:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_isolated(file, name):
    """Use byte-pinned prior implementations in private module namespaces."""
    require(sha(file)==PINS[file.name], "Prior implementation digest mismatch")
    spec=importlib.util.spec_from_file_location(name, file)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module  # dataclass registration only; distinct canonical module
    spec.loader.exec_module(module)
    return module


def prior_stats_6h(closes):
    require(len(closes)==WARMUP, "Require exact warmup history")
    points=closes[-113::4]
    require(len(points)==29 and all(math.isfinite(x) and x>0 for x in points), "Require 29 finite positive daily closes")
    returns=[math.log(b/a) for a,b in zip(points,points[1:])]
    return math.log(points[-1]/points[0]), statistics.pstdev(returns)


def adapted():
    root=Path(__file__).resolve().parent
    require(sha(Path(source.__file__))==PINS["strat01_primary_sixhour_source_audit.py"], "Source validator digest mismatch")
    legacy=load_isolated(root/"strat01_historical_compounding.py", "_arz_primary6h_legacy")
    weekly=load_isolated(root/"strat01_weekly_cross_asset.py", "_arz_primary6h_weekly")
    # Only calendar/data-resolution and benchmark market names change. Both modules
    # are isolated; original files/canonical module variables are unmodified.
    legacy.STEP,legacy.WARMUP,legacy.ASSETS=STEP,WARMUP,ASSETS
    weekly.legacy=legacy
    weekly.STEP,weekly.WARMUP,weekly.ASSETS=STEP,WARMUP,ASSETS
    weekly.prior_stats=prior_stats_6h
    weekly.BENCHMARKS=("cash_only","hold_ETH-USD_stop","hold_BTC-USD_stop","hold_ETH-USD_passive","hold_BTC-USD_passive")
    weekly.MODELS=weekly.CANDIDATES+weekly.BENCHMARKS
    weekly.MULTIPLICITY=MULTIPLICITY
    return legacy,weekly


def load_input(path, legacy):
    historical=source.audit(path)
    bars={}
    for a in ASSETS:
        x=historical["assets"][a]
        require((x["combined_csv_sha256"], x["combined_metadata_sha256"])==INPUT_PINS[a],"Unexpected historical input identity")
        rows={}
        p=path/f"{a}.csv"
        require(sha(p)==INPUT_PINS[a][0],"Input changed after audit")
        with p.open() as f:
            reader=csv.reader(f)
            require(next(reader)==["time","open","high","low","close","volume"],"Unexpected source CSV schema")
            for r in reader:
                t=int(r[0]); o,h,l,c,v=map(float,r[1:])
                require(all(math.isfinite(x) for x in (o,h,l,c,v)),"Nonfinite input")
                if v>0: rows[t]=legacy.Bar(t,o,h,l,c)
        require(len(rows)==x["positive_volume_valid"],"Unexpected validated count")
        bars[a]=rows
    return historical,bars


def aggregate_eras(folds, legacy):
    result=[]
    for name,start,end in ERAS:
        a,b=legacy.midnight(start),legacy.midnight(end)
        rows=[f for f in folds if a<=legacy.timestamp(f["start_utc_inclusive"])<b]
        require(rows and all(legacy.timestamp(f["end_utc_exclusive"])<=b for f in rows),"Era partition mismatch")
        first,last=rows[0],rows[-1]
        n=sum(f["days"] for f in rows)
        x,y=first["start_equity_usd"],last["end_equity_usd"]
        result.append({"era":name,"declared_start_utc":legacy.utc(a),"declared_end_utc_exclusive":legacy.utc(b),
            "observed_start_utc":first["start_utc_inclusive"],"observed_end_utc_exclusive":last["end_utc_exclusive"],
            "complete_declared_era":first["start_utc_inclusive"]==legacy.utc(a) and last["end_utc_exclusive"]==legacy.utc(b),
            "days":n,"start_equity_usd":x,"end_equity_usd":y,"net_return":y/x-1,
            "geometric_daily_net_return":legacy.geometric(x,y,n),
            "closed_cycles":sum(f["closed_cycles"] for f in rows),
            "buy_fills":sum(f["buy_fills"] for f in rows),
            "modeled_paid_costs_usd":sum(f["modeled_paid_costs_usd"] for f in rows),
            "risk_lock_active_at_era_end":last["risk_lock_active_at_fold_end"]})
    require(sum(x["days"] for x in result)==sum(f["days"] for f in folds),"Era count mismatch")
    require(all(math.isclose(a["end_equity_usd"],b["start_equity_usd"],rel_tol=1e-12,abs_tol=1e-10) for a,b in zip(result,result[1:])),"Era equity discontinuity")
    require(math.isclose(sum(math.log(x["end_equity_usd"]/x["start_equity_usd"]) for x in result),math.log(result[-1]["end_equity_usd"]/result[0]["start_equity_usd"]),rel_tol=1e-10,abs_tol=1e-10),"Era compound mismatch")
    return result


def audit(inputs, protocol):
    config=source.strict_json(protocol.read_bytes())
    require(config["protocol"]==ID and config["implementation_sha256"]==sha(Path(__file__)) and config["dependency_sha256"]==PINS,"Frozen implementation/protocol mismatch")
    legacy,weekly=adapted()
    historical,bars=load_input(inputs,legacy)
    first,end=weekly.longest_window(bars)
    require(legacy.utc(first)=="2018-09-12T00:00:00Z" and legacy.utc(end)=="2026-12-28T00:00:00Z","Unexpected scoring coverage")
    rows=[]
    for model in weekly.MODELS:
        for name,(relative,fixed) in weekly.COSTS.items():
            r=weekly.replay(bars,first,end,model,legacy.Cost(relative,fixed),"year")
            eras=aggregate_eras(r["nonoverlap_temporal_folds"],legacy)
            rows.append({"model":model,"cost":name,"classification":"CANDIDATE_HISTORICAL_DIAGNOSTIC" if model in weekly.CANDIDATES else "CASH_OR_HOLD_BENCHMARK_ONLY", "assumed_relative_cost_per_leg":relative,"assumed_fixed_usd_per_leg":fixed,"continuous_fixed_era_marks":eras,**r})
    require(len(rows)==27,"Incomplete predeclared family")
    cs=[r for r in rows if r["model"] in weekly.CANDIDATES]
    lookup={(r["model"],r["cost"]):r for r in rows}
    screens={}
    for model in weekly.CANDIDATES:
        scenarios=[r for r in cs if r["model"]==model]
        failed=[{"cost":r["cost"],"failed_numeric_gates":[k for k,v in r["numeric_proxy_threshold_diagnostics"].items() if not v]} for r in scenarios if not r["all_numeric_diagnostics_pass"]]
        require(len(scenarios)==3,"Incomplete cost scenarios")
        screens[model]={"all_cost_numeric_conjunction":not failed,"failed_scenarios":failed,"investment_qualified":False}
    for r in cs:
        r["excess_total_return_over_benchmarks"]={b:r["total_account_net_return"]-lookup[b,r["cost"]]["total_account_net_return"] for b in weekly.BENCHMARKS}
    return {"protocol":ID,"historical_base_commit":BASE_COMMIT,"implementation_sha256":sha(Path(__file__)),"protocol_sha256":sha(protocol),"dependency_sha256":PINS,
        "source_scope":historical["scope"],"source_hashes":{a:{k:historical["assets"][a][k] for k in ("combined_csv_sha256","combined_metadata_sha256","expected","emitted","positive_volume_valid","missing_bucket_opens_utc","zero_volume_bucket_opens_utc")} for a in ASSETS},
        "full_utc_day_segments":historical["full_utc_day_segments"],"paired_missing_or_invalid":historical["paired_missing_or_invalid"],
        "scoring_start_utc":legacy.utc(first),"scoring_end_utc_exclusive":legacy.utc(end),"scoring_days":(end-first)//DAY,
        "planned_rows":27,"executed_rows":len(rows),"candidate_rows":len(cs),"benchmark_rows":len(rows)-len(cs),
        "candidate_positive":sum(r["total_account_net_return"]>0 for r in cs),"candidate_negative":sum(r["total_account_net_return"]<0 for r in cs),"candidate_zero":sum(r["total_account_net_return"]==0 for r in cs),
        "candidate_individual_all_numeric_pass_count":sum(r["all_numeric_diagnostics_pass"] for r in cs),"all_cost_numeric_candidates":sum(x["all_cost_numeric_conjunction"] for x in screens.values()),
        "bootstrap":{"blocks":list(weekly.BLOCKS),"replications_each":weekly.REPS,"seed":weekly.SEED,"comparison_denominator":MULTIPLICITY,"adjusted_tail_alpha":0.05/MULTIPLICITY,"actual_replications":len(cs)*len(weekly.BLOCKS)*weekly.REPS},
        "candidate_rejection":screens,"all_model_rows":rows,
        "financial_decision":"NO_GO","live_trading":"DISABLED","authorized_capital_usd":0,"profitability_proved":False,"fresh_untouched_oos_verified":False,"verified_execution_costs":False,"verified_toobit_data":False,"continuous_uptime_verified":False,"qualified_prospective_days":0,"independent_closed_cycles_verified":False,
        "limitations":["Separate retrospective Coinbase USD spot observations; not pooled with earlier DEX/CEX proxy data; not independent untouched OOS or Toobit.","Same prior economic rules and hypothetical per-leg costs; 6h next-bar fill delay and open/close risk observations differ from 4h; 130-bar warmup preserves at least prior 32d8h, 29 daily closes unchanged.","One sparse BTC candle excludes earlier contiguous segment and warmup; no interpolation.","Fixed eras are descriptive partitions of one cash/account path carrying risk lock; not independent trials or window resets.","No fees, fills, liquidity, slippage, settlement, execution costs or market permissions verified by this test; stop is not a hard loss cap."]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-dir",type=Path,required=True); p.add_argument("--protocol",type=Path,default=PROTOCOL); p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    require(not a.out.exists(),"Require new output")
    result=audit(a.input_dir,a.protocol)
    with a.out.open("x") as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")


if __name__=="__main__":main()
