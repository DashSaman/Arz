#!/usr/bin/env python3
"""Frozen weekly cross-asset regime diagnostic, continuous account paths.

Offline, one spot position, no live trading or funding. Native historical
candles and CEX proxies remain separate, not verified execution or OOS.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

try:
    from scripts import strat01_historical_compounding as legacy
except ImportError:
    import strat01_historical_compounding as legacy

ASSETS, STEP, DAY, WARMUP = legacy.ASSETS, legacy.STEP, legacy.DAY, legacy.WARMUP
CANDIDATES = ("weekly_relative_absolute", "weekly_breadth_absolute",
              "weekly_relative_risk_adjusted", "weekly_breadth_risk_adjusted")
BENCHMARKS = ("cash_only", "hold_WETH_stop", "hold_cbBTC_stop", "hold_WETH_passive", "hold_cbBTC_passive")
MODELS = CANDIDATES + BENCHMARKS
COSTS = dict(legacy.COSTS)
INITIAL, CAP, FRACTION, RESERVE, MIN_NOTIONAL = 100.0, 20.0, 0.20, 10.0, 5.0
SOFT_DD, HARD_DD, TARGET_VOL, VOL_FLOOR = 0.08, 0.10, 0.004, 0.01
BLOCKS, REPS, SEED = (7, 30), 20_000, 20261228
TOTAL = 2*len(MODELS)*len(COSTS)
CANDIDATE_TOTAL = 2*len(CANDIDATES)*len(COSTS)
MULTIPLICITY = CANDIDATE_TOTAL*len(BLOCKS)
ID = "ARZ-WEEKLY-CROSS-ASSET-REGIME-2026-12-28-V1"
PROTOCOL_SHA = "784e17b9ef10af44c5bbaee6e8cf37f7ca783683ddfd1fbe284f3d9db47b7dcc"
LOADER_SHA = "6f690e1fd919a20841060d8fcb4c8af0a49d9702fe97a74312d1a0c8c4917b19"
PROTOCOL_PATH = Path(__file__).resolve().parents[1] / "research/strat01/2026-12-28-weekly-cross-asset-protocol.json"
DATA = {
    "NATIVE": (
        "BASE_DEX_CANDLES_UNVERIFIED",
        "0d6e9aebff641b1e7cb929e35fc5903cc8b0efe55e595eaab93e680bb1cd46cf",
        "72e5d09e405d396f5da1b87fdb61c99362efe09f5df8713c0a5794fcf3480dc9",
        "quarter",
    ),
    "CEX_PROXY": (
        "CEX_PROXY",
        "c7caace04fb3dcc952a53e04a4c90b10e4c9381af031ae295531c9fae46707f0",
        "60253b26d69e1c61503c956337ffc9016c3fbf9ce4daffe411de9eed1e454924",
        "year",
    ),
}


@dataclass(frozen=True)
class Order:
    side: str
    asset: str
    signal_ts: int
    due_ts: int
    fraction: float = 0.0
    rotation_target: str | None = None
    rotation_fraction: float = 0.0


def weekly_boundary(t):
    return t % DAY == 0 and datetime.fromtimestamp(t, timezone.utc).weekday() == 0


def prior_stats(closes):
    if len(closes) != WARMUP:
        raise ValueError("Require exact warmup history")
    points = closes[-169::6]
    if len(points) != 29 or not all(math.isfinite(x) and x > 0 for x in points):
        raise ValueError("Require 29 finite positive daily closes")
    returns = [math.log(b/a) for a,b in zip(points, points[1:])]
    return math.log(points[-1]/points[0]), statistics.pstdev(returns)


def weekly_target(model, hist):
    if model not in CANDIDATES:
        raise ValueError("Unregistered candidate")
    breadth = model in (CANDIDATES[1], CANDIDATES[3])
    risk_adjusted = model in CANDIDATES[2:]
    stats = {a:prior_stats(hist[a]) for a in ASSETS}
    eligible = [a for a in ASSETS if stats[a][0] > 0]
    if not eligible or (breadth and len(eligible) != len(ASSETS)):
        return None, 0.0
    def score(a):
        log_ret, vol = stats[a]
        return log_ret/max(VOL_FLOOR,vol) if risk_adjusted else log_ret
    selected = max(eligible, key=lambda a:(score(a),-ASSETS.index(a)))
    frac = min(FRACTION,TARGET_VOL/max(VOL_FLOOR,stats[selected][1])) if risk_adjusted else FRACTION
    return selected, frac


def block_lower(logs, block, reps=REPS):
    if block not in BLOCKS or type(reps) is not int or reps < 1:
        raise ValueError("Invalid bootstrap parameters")
    n = len(logs)
    if n < 4*block:
        return None,None
    if not all(math.isfinite(x) for x in logs):
        raise ValueError("Nonfinite daily log returns")
    q,rem = divmod(n,block)
    wrapped = logs + logs[:block-1]
    full = [sum(wrapped[i:i+block]) for i in range(n)]
    partial = [sum(wrapped[i:i+rem]) for i in range(n)] if rem else ()
    rng = random.Random(SEED)
    values = []
    for _ in range(reps):
        total=sum(rng.choices(full,k=q))
        if rem:
            total+=rng.choice(partial)
        values.append(total/n)
    values.sort()
    def lo(alpha):
        return math.expm1(values[max(0, math.floor(alpha*(reps+1))-1)])
    return lo(0.05),lo(0.05/MULTIPLICITY)


def longest_window(bars):
    """Reuse pinned prior timestamp-only coverage rule, no price selection."""
    row = next(w for w in legacy.windows(bars) if w["id"]=="LONGEST_CONTIGUOUS_COMPLETE_UTC_DAYS")
    first,end = row["start"],row["end"]
    if not legacy.eligible(bars,first,end):
        raise ValueError("No complete longest scoring interval")
    return first,end


def fold_key(day, mode):
    d=datetime.fromtimestamp(day, timezone.utc)
    if mode=="year":
        return str(d.year)
    if mode=="quarter":
        return f"{d.year}-Q{1+(d.month-1)//3}"
    raise ValueError("Unknown fold mode")


def fold_bounds(day, mode):
    d=datetime.fromtimestamp(day, timezone.utc)
    if mode=="year":
        return legacy.midnight(f"{d.year}-01-01"),legacy.midnight(f"{d.year+1}-01-01")
    quarter=(d.month-1)//3
    start_month=quarter*3+1
    end_year=d.year+1 if quarter==3 else d.year
    end_month=1 if quarter==3 else start_month+3
    return legacy.midnight(f"{d.year}-{start_month:02d}-01"),legacy.midnight(f"{end_year}-{end_month:02d}-01")


def partition(days, mode):
    """Continuous realized calendar marks: no reset at fold boundaries."""
    if not days:
        raise ValueError("Empty calendar")
    groups=[]
    for i,rec in enumerate(days):
        if i and rec["day"] != days[i-1]["day"]+DAY:
            raise ValueError("Noncontiguous calendar")
        if i and not math.isclose(rec["equity_start"],days[i-1]["equity_end"],rel_tol=1e-12,abs_tol=1e-10):
            raise ValueError("Fold equity discontinuity")
        key=fold_key(rec["day"],mode)
        if not groups or groups[-1][0]!=key:
            groups.append((key,[]))
        groups[-1][1].append(rec)
    result=[]
    cumulative_log=0.0
    for key,rows in groups:
        a,b=rows[0]["equity_start"],rows[-1]["equity_end"]
        peak=a; dd=0.0
        for row in rows:
            peak=max(peak,row["equity_end"])
            dd=max(dd,1-row["equity_end"]/peak)
        start,end=rows[0]["day"],rows[-1]["day"]+DAY
        expected_start,expected_end=fold_bounds(start,mode)
        cumulative_log+=math.log(b/a)
        result.append({
            "fold":key,"start_utc_inclusive":legacy.utc(start),"end_utc_exclusive":legacy.utc(end),
            "complete_calendar_fold":start==expected_start and end==expected_end,
            "days":len(rows),"start_equity_usd":a,"end_equity_usd":b,"net_return":b/a-1,
            "geometric_daily_net_return":legacy.geometric(a,b,len(rows)),
            "within_fold_daily_mark_drawdown_reset_to_fold_peak":dd,
            "buy_fills":sum(r["buys"] for r in rows),"closed_cycles":sum(r["sells"] for r in rows),
            "modeled_paid_costs_usd":sum(r["fees"] for r in rows),
            "held_scoring_day_count":sum(r["held_bars"]>0 for r in rows),
            "risk_lock_active_at_fold_end":rows[-1]["risk_lock"],
        })
    if not math.isclose(cumulative_log,math.log(days[-1]["equity_end"]/days[0]["equity_start"]),rel_tol=1e-10,abs_tol=1e-10):
        raise ArithmeticError("Fold compound identity failed")
    return result


def replay(bars,first,end,model,cost,fold_mode,*,reps=REPS,ledger=False):
    if model not in MODELS or fold_mode not in ("year","quarter"):
        raise ValueError("Unknown model/fold mode")
    if first is None or end is None or first%DAY or end%DAY or not legacy.eligible(bars,first,end):
        raise ValueError("Invalid aligned full scoring interval")
    if not (math.isfinite(cost.relative) and math.isfinite(cost.fixed) and
            0<cost.relative<1 and 0<cost.fixed<CAP):
        raise ValueError("Invalid assumed positive costs")
    cash=INITIAL; holding=None; qty,basis=0.0,0.0
    pending=None; peak=INITIAL; worst_dd=0.0; stopped=False; stop_boundary=None
    use_stop=model in CANDIDATES or model.endswith("_stop")
    cycles=[]; fills=[]; day_rows=[]; daily=[INITIAL]
    costs_paid,turnover,max_debit=0.0,0.0,0.0
    buys,sells,minimum_skips,risk_vetoes,exit_infeasible,rotations=0,0,0,0,0,0
    day_buys,day_sells,day_held,day_fees=0,0,0,0.0
    hist={a:[bars[a][t].close for t in range(first-WARMUP*STEP,first,STEP)] for a in ASSETS}

    def equity_at(prices):
        if holding is None:
            return cash
        gross=qty*prices[holding]
        return cash+max(0.0,gross-cost.fee(gross))

    def observe(value,when):
        nonlocal peak,worst_dd,stopped,stop_boundary
        if not math.isfinite(value) or value<=0:
            raise ArithmeticError("Invalid equity")
        peak=max(peak,value); worst_dd=max(worst_dd,1-value/peak)
        if use_stop and not stopped and worst_dd>=SOFT_DD:
            stopped=True; stop_boundary=when

    for t in range(first,end,STEP):
        opens={a:bars[a][t].open for a in ASSETS}
        observe(equity_at(opens),t)
        if pending is not None:
            order=pending; pending=None
            if order.due_ts!=t or order.signal_ts+STEP>t:
                raise ArithmeticError("Order timing invariant")
            if order.side=="SELL":
                if holding!=order.asset or qty<=0:
                    raise ArithmeticError("No sale matching inventory")
                gross=qty*opens[holding]; fee=cost.fee(gross)
                if gross<fee:
                    exit_infeasible+=1
                else:
                    pnl=gross-fee-basis
                    cash+=gross-fee; costs_paid+=fee; turnover+=gross
                    day_fees+=fee; sells+=1; day_sells+=1; cycles.append(pnl)
                    if ledger:
                        fills.append({"side":"SELL","asset":holding,"ts":t,"signal_ts":order.signal_ts,
                                      "gross":gross,"fee":fee,"closed_cycle_pnl":pnl})
                    holding,qty,basis=None,0.0,0.0
                    if order.rotation_target is not None and not stopped:
                        # Both legs were known at the same Monday signal. Only an
                        # actual modeled exit schedules the distinct later entry.
                        pending=Order("BUY",order.rotation_target,order.signal_ts,t+STEP,order.rotation_fraction)
                        rotations+=1
            elif order.side=="BUY":
                if stopped:
                    risk_vetoes+=1
                else:
                    if holding is not None or not 0<order.fraction<=FRACTION:
                        raise ArithmeticError("Invalid single-position entry")
                    debit_limit=min(CAP,order.fraction*cash,cash-RESERVE)
                    nominal=(debit_limit-cost.fixed)/(1+cost.relative)
                    if nominal<MIN_NOTIONAL:
                        minimum_skips+=1
                    else:
                        fee=cost.fee(nominal); debit=nominal+fee
                        cash-=debit
                        if cash<RESERVE-1e-8 or debit>CAP+1e-8:
                            raise ArithmeticError("Research cap/reserve")
                        holding,qty,basis=order.asset,nominal/opens[order.asset],debit
                        costs_paid+=fee; turnover+=nominal
                        max_debit=max(max_debit,debit); buys+=1; day_buys+=1; day_fees+=fee
                        if ledger:
                            fills.append({"side":"BUY","asset":holding,"ts":t,"signal_ts":order.signal_ts,
                                          "debit":debit,"fee":fee,"fraction":order.fraction})
            else:
                raise ArithmeticError("Unregistered order side")
        observe(equity_at(opens),t)
        # Risk observation is protective; no liquidation at the just-observed gap.
        if stopped:
            if pending is not None and pending.side=="BUY":
                pending=None; risk_vetoes+=1
            if holding is not None and pending is None:
                pending=Order("SELL",holding,t,t+STEP)
        elif pending is None:
            if model in CANDIDATES and weekly_boundary(t):
                target,frac=weekly_target(model,hist)
                if holding is not None and holding!=target:
                    pending=Order("SELL",holding,t,t+STEP,rotation_target=target,rotation_fraction=frac)
                elif holding is None and target is not None:
                    pending=Order("BUY",target,t,t+STEP,frac)
            elif model in BENCHMARKS[1:] and t==first:
                asset=model.split("_")[1]
                pending=Order("BUY",asset,t,t+STEP,FRACTION)
        if holding is not None:
            day_held+=1
        closes={a:bars[a][t].close for a in ASSETS}
        value=equity_at(closes)
        observe(value,t+STEP)
        if (t+STEP)%DAY==0:
            day_rows.append({"day":t+STEP-DAY,"equity_start":daily[-1],"equity_end":value,
                             "buys":day_buys,"sells":day_sells,"fees":day_fees,
                             "held_bars":day_held,"risk_lock":stopped})
            daily.append(value)
            day_buys,day_sells,day_held,day_fees=0,0,0,0.0
        for a in ASSETS:
            hist[a]=(hist[a]+[closes[a]])[-WARMUP:]
    n=(end-first)//DAY
    if len(daily)!=n+1 or len(day_rows)!=n or sells!=len(cycles) or buys-sells!=(holding is not None):
        raise ArithmeticError("Calendar/cycle accounting")
    if not math.isclose(cash,INITIAL+sum(cycles)-(basis if holding else 0.0),rel_tol=1e-10,abs_tol=1e-8):
        raise ArithmeticError("Cash/cycle reconciliation")
    logs=[math.log(b/a) for a,b in zip(daily,daily[1:])]
    if not math.isclose(sum(logs),math.log(daily[-1]/INITIAL),rel_tol=1e-10,abs_tol=1e-10):
        raise ArithmeticError("Calendar compound identity")
    folds=partition(day_rows,fold_mode)
    if sum(f["closed_cycles"] for f in folds)!=sells or sum(f["buy_fills"] for f in folds)!=buys or not math.isclose(sum(f["modeled_paid_costs_usd"] for f in folds),costs_paid,rel_tol=1e-10,abs_tol=1e-8):
        raise ArithmeticError("Fold aggregate conservation")
    gains=sum(x for x in cycles if x>0)
    losses=-sum(x for x in cycles if x<0)
    pf=gains/losses if losses>0 else None
    bounds={}
    checks=None
    if model in CANDIDATES:
        for b in BLOCKS:
            nominal,adjusted=block_lower(logs,b,reps)
            bounds[str(b)]={"nominal_lower":nominal,"bonferroni_lower":adjusted}
        checks={
            "closed_cycle_count_at_least_100_not_independent":sells>=100,
            "closed_pf_at_least_1_5":pf is not None and pf>=1.5,
            "observed_max_drawdown_at_most_10pct":worst_dd<=HARD_DD,
            "positive_geometric_daily":daily[-1]>INITIAL,
            "positive_both_adjusted_bounds":all(x["bonferroni_lower"] is not None and x["bonferroni_lower"]>0 for x in bounds.values()),
        }
    result={
        "start_utc_inclusive":legacy.utc(first),"end_utc_exclusive":legacy.utc(end),"days":n,
        "initial_account_usd":INITIAL,"final_exit_cost_adjusted_equity_usd":daily[-1],
        "total_account_net_return":daily[-1]/INITIAL-1,
        "geometric_daily_net_return":legacy.geometric(INITIAL,daily[-1],n),
        "max_observed_open_close_drawdown":worst_dd,"soft_stop_applied":use_stop,
        "soft_stop_triggered":stopped,"soft_stop_boundary_utc":legacy.utc(stop_boundary) if stop_boundary is not None else None,
        "paid_modeled_cost_usd":costs_paid,"gross_executed_notional_turnover_usd":turnover,
        "max_all_in_buy_debit_usd":max_debit,"buy_count":buys,"sell_count":sells,
        "closed_position_cycles":len(cycles),"closed_cycle_profit_factor":pf,"closed_cycle_net_usd":sum(cycles),
        "minimum_budget_skips":minimum_skips,"risk_buy_vetoes":risk_vetoes,"infeasible_exit_count":exit_infeasible,
        "rotation_sale_to_later_buy_scheduled_count":rotations,
        "ending_cash_usd":cash,"ending_open_asset":holding,
        "terminal_unfilled_instruction":pending.side if pending else None,
        "held_scoring_day_count":sum(r["held_bars"]>0 for r in day_rows),
        "block_lower_descriptive":bounds if checks is not None else None,
        "numeric_proxy_threshold_diagnostics":checks,"all_numeric_diagnostics_pass":all(checks.values()) if checks is not None else None,
        "nonoverlap_temporal_folds":folds,"daily_marks_sha256":legacy.sha256(json.dumps(daily,separators=(",",":"),allow_nan=False).encode()),
    }
    if ledger:
        result["fill_ledger"]=fills;result["daily_marks"]=daily
    return result


def run_input(name,csv_path,manifest_path):
    cls,csv_sha,msha,mode=DATA[name]
    bars,manifest,manifest_sha=legacy.load_dataset(csv_path,manifest_path)
    if manifest["dataset_class"]!=cls or manifest["csv_sha256"]!=csv_sha or manifest_sha!=msha:
        raise ValueError("Dataset identity does not match frozen source")
    first,end=longest_window(bars)
    rows=[]
    for model in MODELS:
        for costname,(relative,fixed) in COSTS.items():
            ret=replay(bars,first,end,model,legacy.Cost(relative,fixed),mode)
            rows.append({"dataset":name,"model":model,"cost":costname,"classification":"CANDIDATE_HISTORICAL_DIAGNOSTIC" if model in CANDIDATES else "CASH_OR_HOLD_BENCHMARK_ONLY",
                         "assumed_relative_cost_per_leg":relative,"assumed_fixed_usd_per_leg":fixed,**ret})
    lookup={(r["model"],r["cost"]):r for r in rows}
    for r in rows:
        if r["model"] in CANDIDATES:
            r["excess_total_return_over_benchmarks"]={b:r["total_account_net_return"]-lookup[b,r["cost"]]["total_account_net_return"] for b in BENCHMARKS}
    source={"dataset":name,"manifest_sha256":manifest_sha,"manifest":manifest,"per_asset_bar_counts":{a:len(bars[a]) for a in ASSETS},
            "scored_start_utc":legacy.utc(first),"scored_end_utc_exclusive":legacy.utc(end),"fold_mode":mode}
    return source,rows


def run(native_csv,native_manifest,proxy_csv,proxy_manifest,protocol_path=PROTOCOL_PATH):
    if legacy.sha256(protocol_path.read_bytes())!=PROTOCOL_SHA or legacy.sha256(Path(legacy.__file__).read_bytes())!=LOADER_SHA:
        raise ValueError("Frozen protocol or loader modified")
    a,na=run_input("NATIVE",native_csv,native_manifest)
    b,px=run_input("CEX_PROXY",proxy_csv,proxy_manifest)
    rows=na+px
    cs=[r for r in rows if r["model"] in CANDIDATES]
    if len(rows)!=TOTAL or len(cs)!=CANDIDATE_TOTAL:
        raise ArithmeticError("Predeclared family incomplete")
    screens={}
    for model in CANDIDATES:
        subset=[r for r in cs if r["model"]==model]
        if len(subset)!=len(COSTS)*len(DATA):
            raise ArithmeticError("Candidate scenario set incomplete")
        failed=[{"dataset":r["dataset"],"cost":r["cost"],"failed_numeric_gates":[k for k,v in r["numeric_proxy_threshold_diagnostics"].items() if not v]} for r in subset if not r["all_numeric_diagnostics_pass"]]
        screens[model]={"all_costs_and_both_datasets_numeric_conjunction":not failed,
                        "status":"REJECTED_NUMERIC_EVIDENCE" if failed else "NUMERIC_RESEARCH_ONLY_NOT_QUALIFIED",
                        "failed_scenarios":failed,"investment_qualified":False}
    return {
        "schema_version":1,"protocol":ID,"frozen_protocol_sha256":PROTOCOL_SHA,
        "implementation_sha256":legacy.sha256(Path(__file__).read_bytes()),"legacy_loader_sha256":LOADER_SHA,
        "sources":[a,b],"planned_rows":TOTAL,"executed_rows":len(rows),"candidate_rows":len(cs),"benchmark_rows":len(rows)-len(cs),
        "candidate_positive":sum(r["geometric_daily_net_return"]>0 for r in cs),
        "candidate_negative":sum(r["geometric_daily_net_return"]<0 for r in cs),
        "candidate_zero":sum(r["geometric_daily_net_return"]==0 for r in cs),
        "candidate_individual_all_numeric_pass_count":sum(r["all_numeric_diagnostics_pass"] for r in cs),
        "all_cost_and_dataset_numeric_candidates":sum(x["all_costs_and_both_datasets_numeric_conjunction"] for x in screens.values()),
        "bootstrap":{"blocks":list(BLOCKS),"replications_each":REPS,"seed":SEED,"comparisons":MULTIPLICITY,
                     "adjusted_tail_alpha":0.05/MULTIPLICITY,
                     "actual_replications":sum(REPS for r in cs for x in r["block_lower_descriptive"].values() if x["bonferroni_lower"] is not None)},
        "candidate_rejection":screens,"all_model_rows":rows,
        "financial_decision":"NO_GO","live_trading":"DISABLED","authorized_capital_usd":0,"profitability_proved":False,
        "fresh_untouched_oos_verified":False,"verified_execution_costs":False,"independent_closed_cycles_verified":False,
        "qualified_prospective_days":0,
        "limitations":[
            "Both input histories are already-known retrospective data; separate source identities; no certified untouched or independent OOS.",
            "Only modeled candle opens after explicit delays and positive hypothetical costs; actual size-adjusted native quotes, gas, fees, failures and settlement are unverified.",
            "No same-boundary rotation; entry-only $20 debit cap can constrain compounding, gross appreciated sale may exceed cap.",
            "Observed open/close marks omit intrabar extremes; stop not hard loss cap; passive no-stop hold is not a candidate or risk approval.",
            "Chronological partitions carry account state without resets; they are descriptive and not independent samples, training, or proof of walk-forward prediction.",
            "No fitting, ranking selection, parameter change, funding or approval. Numeric conjunction is research only."
        ],
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-csv",type=Path,required=True)
    parser.add_argument("--native-manifest",type=Path,required=True)
    parser.add_argument("--proxy-csv",type=Path,required=True)
    parser.add_argument("--proxy-manifest",type=Path,required=True)
    parser.add_argument("--protocol",type=Path,default=PROTOCOL_PATH)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    inputs=[args.native_csv,args.native_manifest,args.proxy_csv,args.proxy_manifest,args.protocol]
    if args.out.exists() or any(args.out.resolve()==p.resolve() for p in inputs):
        parser.error("--out must be a new separate file")
    report=run(args.native_csv,args.native_manifest,args.proxy_csv,args.proxy_manifest,args.protocol)
    with args.out.open("x",encoding="utf-8") as fh:
        json.dump(report,fh,indent=2,allow_nan=False)
        fh.write("\n")


if __name__=="__main__":
    main()
