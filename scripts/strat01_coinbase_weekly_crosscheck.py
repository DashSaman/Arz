#!/usr/bin/env python3
"""Coverage-gated, overlap-only Coinbase/native crosscheck of frozen weekly replay.

No strategy, sizing, cost, or gate changes. No network, wallet, orders, capital.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from pathlib import Path

try:
    from scripts import strat01_weekly_cross_asset as weekly
except ImportError:
    import strat01_weekly_cross_asset as weekly

legacy = weekly.legacy
ASSETS, STEP, DAY, WARMUP = weekly.ASSETS, weekly.STEP, weekly.DAY, weekly.WARMUP
MODELS, CANDIDATES, BENCHMARKS, COSTS = weekly.MODELS, weekly.CANDIDATES, weekly.BENCHMARKS, weekly.COSTS
RESEARCH = Path(__file__).resolve().parents[1] / "research/strat01"
PARENT = RESEARCH / "2026-12-28-coinbase-intraday-crosscheck-protocol.json"
ADDENDUM = RESEARCH / "2026-12-28-coinbase-intraday-gap-coverage-addendum.json"
PARENT_SHA = "8a3c0c516e0339b0d1a076016ee358c3e63c90f33b96e221095e21e3e0a95580"
ADDENDUM_SHA = "eb2edbd52da9d18ded7f0a6ff24f0c34ffeea3bedbca57f404d22a07d0bdf84f"
WEEKLY_SHA = "046a964ae4a3019f2528763ff49c5df1682e6143e0c2d5685137ad2f26cdb515"
COINBASE_CSV_SHA = "fc3d099469e0355d001fc9b9e339a0e9456bdc9e050f484fa4f17a816665f38f"
COINBASE_MANIFEST_SHA = "bfe578054d3bc2b0c379128408691da8045db5a611a4907528c6e68e24dfb15a"
HOURLY_AUDIT_SHA = "b7f052e823f1106e2379d516d555c983fd1ea059dffa4edbf4661aa2929f70c3"
PRICE_AUDIT_SHA = "a13225dbad3453f5c41ba5791908ed6c0bb0c0080de08a9a4774e57a1384ed19"
NATIVE_CSV_SHA, NATIVE_MANIFEST_SHA = weekly.DATA["NATIVE"][1:3]
START = legacy.midnight("2026-01-29")
END = legacy.midnight("2026-12-28")
ORIGINAL_FIRST = legacy.midnight("2026-03-03")
ORIGINAL_END = END
GAPS = tuple(map(legacy.timestamp, ("2026-05-08T00:00:00Z", "2026-05-08T04:00:00Z", "2026-12-19T16:00:00Z")))
GRID = frozenset(range(START,END,STEP)) - frozenset(GAPS)
MATCHED_FIRST = legacy.midnight("2026-06-10")
MATCHED_END = legacy.midnight("2026-12-19")
COINBASE_MARKETS = {"WETH": "ETH-USD", "cbBTC": "BTC-USD"}
WINDOW_ID = "TIMESTAMP_COVERAGE_ONLY_LONGEST_MATCHED_COMPLETE_UTC_DAYS"
ROW_COUNT = len(MODELS)*len(COSTS)

def sha(path):
    return legacy.sha256(Path(path).read_bytes())

def require_sha(path, expected, label):
    if sha(path) != expected:
        raise ValueError(f"{label} bytes do not match frozen digest")

def verify_freeze(parent_path=PARENT, addendum_path=ADDENDUM):
    for path, digest, label in (
        (parent_path, PARENT_SHA, "Original crosscheck protocol"),
        (addendum_path, ADDENDUM_SHA, "Coverage-only gap addendum"),
        (weekly.PROTOCOL_PATH, weekly.PROTOCOL_SHA, "Weekly protocol"),
        (weekly.__file__, WEEKLY_SHA, "Weekly implementation"),
        (legacy.__file__, weekly.LOADER_SHA, "Legacy loader"),
    ):
        require_sha(path,digest,label)
    if weekly.MULTIPLICITY != 48 or WARMUP != 194 or ROW_COUNT != 27 or len(GRID) != 1995:
        raise ValueError("Frozen experiment invariants changed")

def parse_coinbase(raw, manifest_bytes):
    """Separate strict USD-specific parser; never pretend Coinbase uses USDT."""
    manifest=legacy.strict_json(manifest_bytes)
    if not isinstance(manifest,dict) or set(manifest)!=legacy.MANIFEST_FIELDS:
        raise ValueError("Exact source manifest keys required")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ValueError("Source schema mismatch")
    if manifest["dataset_class"] != "CEX_PROXY" or manifest["markets"] != COINBASE_MARKETS:
        raise ValueError("Expected honest Coinbase spot USD proxy identities")
    if manifest["last_complete_end_utc"] != legacy.utc(END) or manifest["csv_sha256"] != legacy.sha256(raw):
        raise ValueError("Source cutoff or CSV SHA mismatch")
    for f in ("source","provenance_note"):
        if not isinstance(manifest[f],str) or not manifest[f].strip():
            raise ValueError("Source provenance missing")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8"),newline=""))
    if reader.fieldnames != ["asset","ts","open","high","low","close"]:
        raise ValueError("CSV exact header required")
    bars={a:{} for a in ASSETS}
    prior={a:-1 for a in ASSETS}
    for row in reader:
        if None in row or set(row)!=set(reader.fieldnames) or any(v is None for v in row.values()):
            raise ValueError("Malformed CSV row")
        a=row["asset"]
        if a not in bars:
            raise ValueError("Unknown asset")
        t=int(row["ts"])
        if str(t)!=row["ts"] or t not in GRID or t<=prior[a]:
            raise ValueError("Invalid, forbidden, duplicate or unordered 4h bucket")
        o,h,l,c=(float(row[k]) for k in ("open","high","low","close"))
        if not all(math.isfinite(x) and legacy.MIN_PRICE<=x<=legacy.MAX_PRICE for x in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
        bars[a][t]=legacy.Bar(t,o,h,l,c)
        prior[a]=t
    if any(set(bars[a])!=GRID for a in ASSETS):
        raise ValueError("Paired source grid differs from frozen coverage")
    return bars,manifest

def coverage_window(bars):
    """Exact 300-day family must not be replayed, even if a future file fills gaps."""
    if any(set(bars[a])!=GRID for a in ASSETS):
        raise ValueError("Paired source grid differs from frozen coverage")
    if legacy.eligible(bars,ORIGINAL_FIRST,ORIGINAL_END):
        raise ValueError("Original frozen skip must not be converted to an execution")
    w=weekly.longest_window(bars)
    if w!=(MATCHED_FIRST,MATCHED_END):
        raise ValueError("Coverage-only segment differs from frozen boundaries")
    return w

def skipped_exact():
    return [
        {"dataset":"COINBASE_SPOT_USD_PROXY","window":"ORIGINAL_EXACT_300_DAY",
         "model":m,"cost":c,"classification":"CANDIDATE_HISTORICAL_DIAGNOSTIC" if m in CANDIDATES else "CASH_OR_HOLD_BENCHMARK_ONLY",
         "status":"SKIP_INCOMPLETE_COVERAGE","scored":False,"start_utc_inclusive":legacy.utc(ORIGINAL_FIRST),
         "end_utc_exclusive":legacy.utc(ORIGINAL_END),
         "missing_invalid_4h_buckets":[legacy.utc(t) for t in GAPS],
         "assumed_relative_cost_per_leg":rel,"assumed_fixed_usd_per_leg":fixed}
        for m in MODELS for c,(rel,fixed) in COSTS.items()
    ]

def matched_rows(dataset,bars,first,end):
    if (first,end)!=(MATCHED_FIRST,MATCHED_END) or not legacy.eligible(bars,first,end):
        raise ValueError("Matched replay requires complete pinned calendar with warmup")
    rows=[]
    for model in MODELS:
        for cost,(rel,fixed) in COSTS.items():
            ret=weekly.replay(bars,first,end,model,legacy.Cost(rel,fixed),"quarter")
            rows.append({"dataset":dataset,"window":WINDOW_ID,"model":model,"cost":cost,
                         "classification":"CANDIDATE_HISTORICAL_DIAGNOSTIC" if model in CANDIDATES else "CASH_OR_HOLD_BENCHMARK_ONLY",
                         "status":"SCORED_RETROSPECTIVE","scored":True,
                         "assumed_relative_cost_per_leg":rel,"assumed_fixed_usd_per_leg":fixed,**ret})
    lookup={(r["model"],r["cost"]):r for r in rows}
    for row in rows:
        if row["model"] in CANDIDATES:
            row["excess_total_return_over_benchmarks"]={
                b:row["total_account_net_return"]-lookup[b,row["cost"]]["total_account_net_return"] for b in BENCHMARKS
            }
    return rows

def compare(matched):
    by={(r["dataset"],r["model"],r["cost"]):r for r in matched}
    if len(by)!=2*ROW_COUNT:
        raise ArithmeticError("Matched scenarios incomplete")
    result=[]
    for model in MODELS:
        for cost in COSTS:
            a=by["COINBASE_SPOT_USD_PROXY",model,cost]
            b=by["NATIVE_BASE_DEX_CANDLES_UNVERIFIED",model,cost]
            av,bv=a["total_account_net_return"],b["total_account_net_return"]
            result.append({
                "model":model,"cost":cost,
                "coinbase_total_account_net_return":av,"native_total_account_net_return":bv,
                "coinbase_minus_native_net_return":av-bv,
                "same_return_sign":(av>0)==(bv>0) and (av<0)==(bv<0),
                "coinbase_closed_cycles":a["closed_position_cycles"],"native_closed_cycles":b["closed_position_cycles"],
                "coinbase_observed_drawdown":a["max_observed_open_close_drawdown"],
                "native_observed_drawdown":b["max_observed_open_close_drawdown"],
            })
    return result

def run(coinbase_csv,coinbase_manifest,hourly_audit,price_audit,native_csv,native_manifest,parent_path=PARENT,addendum_path=ADDENDUM):
    # All bytes frozen *before* actual scoring; no data replacement by a caller.
    verify_freeze(parent_path,addendum_path)
    for p,s,label in (
        (coinbase_csv,COINBASE_CSV_SHA,"Coinbase CSV"),
        (coinbase_manifest,COINBASE_MANIFEST_SHA,"Coinbase manifest"),
        (hourly_audit,HOURLY_AUDIT_SHA,"Hourly source audit"),
        (price_audit,PRICE_AUDIT_SHA,"Native-vs-Coinbase source audit"),
        (native_csv,NATIVE_CSV_SHA,"Native CSV"),
        (native_manifest,NATIVE_MANIFEST_SHA,"Native manifest"),
    ):
        require_sha(p,s,label)
    cb,cm=parse_coinbase(Path(coinbase_csv).read_bytes(),Path(coinbase_manifest).read_bytes())
    nb,nm,nms=legacy.load_dataset(Path(native_csv),Path(native_manifest))
    if nm["dataset_class"] != weekly.DATA["NATIVE"][0] or nms != NATIVE_MANIFEST_SHA:
        raise ValueError("Native identity mismatch")
    if any(set(nb[a])!=set(range(START,END,STEP)) for a in ASSETS):
        raise ValueError("Native coverage differs from original immutable source")
    first,end=coverage_window(cb)
    skips=skipped_exact()
    matched=matched_rows("COINBASE_SPOT_USD_PROXY",cb,first,end)+matched_rows("NATIVE_BASE_DEX_CANDLES_UNVERIFIED",nb,first,end)
    candidates=[r for r in matched if r["model"] in CANDIDATES]
    if len(skips)!=27 or len(matched)!=54 or len(candidates)!=24:
        raise ArithmeticError("Incomplete frozen family")
    comparisons=compare(matched)
    source_summaries={}
    for dataset in ("COINBASE_SPOT_USD_PROXY","NATIVE_BASE_DEX_CANDLES_UNVERIFIED"):
        cs=[r for r in candidates if r["dataset"]==dataset]
        source_summaries[dataset]={
            "candidate_rows":len(cs),"candidate_positive":sum(r["total_account_net_return"]>0 for r in cs),
            "candidate_negative":sum(r["total_account_net_return"]<0 for r in cs),
            "candidate_zero":sum(r["total_account_net_return"]==0 for r in cs),
            "all_numeric_pass_count":sum(r["all_numeric_diagnostics_pass"] for r in cs),
        }
    rejection={}
    for model in CANDIDATES:
        rr=[r for r in candidates if r["model"]==model]
        if len(rr)!=6:
            raise ArithmeticError("Incomplete candidate conjunction")
        failing=[{"dataset":r["dataset"],"cost":r["cost"],
                  "failed_numeric_gates":[k for k,v in r["numeric_proxy_threshold_diagnostics"].items() if not v]}
                 for r in rr if not r["all_numeric_diagnostics_pass"]]
        rejection[model]={"status":"REJECTED_NUMERIC_EVIDENCE" if failing else "NUMERIC_RESEARCH_ONLY_NOT_QUALIFIED",
                          "failed_scenarios":failing,"investment_qualified":False}
    return {
        "schema_version":1,
        "classification":"PRIMARY_COINBASE_USD_CEX_OVERLAPPING_NATIVE_MATCHED_CALENDAR_HISTORICAL_DIAGNOSTIC_ONLY",
        "frozen_parent_protocol_sha256":PARENT_SHA,"frozen_coverage_addendum_sha256":ADDENDUM_SHA,
        "unchanged_weekly_code_sha256":WEEKLY_SHA,"unchanged_weekly_protocol_sha256":weekly.PROTOCOL_SHA,
        "unchanged_legacy_loader_sha256":weekly.LOADER_SHA,"crosscheck_implementation_sha256":sha(__file__),
        "sources":{
            "coinbase":{"manifest":cm,"manifest_sha256":COINBASE_MANIFEST_SHA,"hourly_audit_sha256":HOURLY_AUDIT_SHA,
                        "native_vs_cex_price_audit_sha256":PRICE_AUDIT_SHA,
                        "paired_bars":len(GRID),"expected_paired_bars":1998,
                        "invalid_4h_buckets":[legacy.utc(t) for t in GAPS]},
            "native":{"manifest":nm,"manifest_sha256":NATIVE_MANIFEST_SHA,"paired_bars":1998},
        },
        "original_exact_300_day_refused":True,"original_exact_300_day_skipped_rows":len(skips),
        "matched_window":WINDOW_ID,"matched_start_utc_inclusive":legacy.utc(first),"matched_end_utc_exclusive":legacy.utc(end),
        "matched_scored_days":(end-first)//DAY,"matched_warmup_4h_bars":WARMUP,
        "matched_window_start_reason":"Longest contiguous common Coinbase grid, earliest tie, exact warmup and complete UTC day rounding; no price selection",
        "planned_total_rows":81,"executed_matched_rows":len(matched),
        "matched_candidate_rows":len(candidates),"matched_benchmark_rows":len(matched)-len(candidates),
        "matched_source_summaries":source_summaries,"matched_candidate_rejection":rejection,
        "bootstrap":{"blocks":list(weekly.BLOCKS),"replications_each":weekly.REPS,
                     "seed":weekly.SEED,"comparisons":weekly.MULTIPLICITY,"adjusted_tail_alpha":0.05/weekly.MULTIPLICITY,
                     "actual_replications":sum(weekly.REPS for r in candidates for x in r["block_lower_descriptive"].values() if x["bonferroni_lower"] is not None)},
        "exact_original_skipped_rows":skips,"all_matched_rows":matched,"matched_model_cost_comparisons":comparisons,
        "financial_decision":"NO_GO","live_trading":"DISABLED","authorized_capital_usd":0,"profitability_proved":False,
        "fresh_untouched_oos_verified":False,"verified_execution_costs":False,"independent_closed_cycles_verified":False,
        "qualified_prospective_days":0,
        "limitations":[
            "Original exact 300-day Coinbase replay was never executed because source had gaps and non-traded zero-volume hours; no imputation.",
            "Both 192-day paths deliberately share the same retrospective scoring days and warmup. This does not constitute independent sample dates or untouched OOS.",
            "Native Base wrapped-token/USDC data and Coinbase spot USD prices are different sources/instruments; native candle anomalies require independent verification. No source was filtered by performance.",
            "Only modeled candle opens, assumed costs and open/close marks; actual gas, depth, slippage, adverse execution, intrabar drawdown and settlement unverified.",
            "Original 48 comparison multiplicity applies only to the 24 matched candidates x 2 block lengths, not all previous families. No statistical significance or ranking/selection claimed.",
            "No new rules, parameters, capital, orders, or funding. Numeric gates only. 100 closed modeled cycles gate remains."
        ]
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("coinbase-csv","coinbase-manifest","hourly-audit","price-audit","native-csv","native-manifest","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--parent-protocol",type=Path,default=PARENT)
    p.add_argument("--coverage-addendum",type=Path,default=ADDENDUM)
    a=p.parse_args()
    inputs=(a.coinbase_csv,a.coinbase_manifest,a.hourly_audit,a.price_audit,a.native_csv,a.native_manifest,a.parent_protocol,a.coverage_addendum)
    if a.out.exists() or any(a.out.resolve()==path.resolve() for path in inputs):
        p.error("--out must be a new separate file")
    result=run(*inputs)
    with a.out.open("x",encoding="utf-8") as fh:
        json.dump(result,fh,indent=2,allow_nan=False)
        fh.write("\n")

if __name__=="__main__":
    main()
