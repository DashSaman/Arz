#!/usr/bin/env python3
"""Frozen generic spot intraday research; no funding, network, or live execution."""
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
    from scripts import strat01_coinbase_hourly_aggregate as hourly
except ImportError:
    import strat01_historical_compounding as legacy
    import strat01_coinbase_hourly_aggregate as hourly

ASSETS=legacy.ASSETS
DAY=86400
WARMUP=96
CANDS=("rsi_recovery_trend","z_recovery_trend","donchian_close_24_12","trend_pullback_cross")
BENCH=("cash_only","hold_WETH_passive","hold_cbBTC_passive")
MODELS=CANDS+BENCH
COSTS={"spot_low":(0.001,0.0),"spot_mid":(0.0025,0.02),"spot_stress":(0.005,0.05)}
INITIAL=100.0
CAP=20.0
FRACTION=.2
RESERVE=10.0
MINIMUM=5.0
SOFT=.08
HARD=.10
BLOCKS=(7,30)
REPS=20_000
SEED=20261228
MULTIPLICITY=144
PROTOCOL=Path(__file__).resolve().parents[1]/"research/strat01/2026-12-28-intraday-generic-hypotheses-protocol.json"
PROTOCOL_SHA="dce6ce620217f15dbf109adb474cbe42f5af9f38f87617c0971617b32a112008"
LEGACY_SHA="6f690e1fd919a20841060d8fcb4c8af0a49d9702fe97a74312d1a0c8c4917b19"
HOURLY_SHA="199de6f84647b29b9e5684b9b3534dddf6c9213b89511920e4458740d6ccbda7"
SOURCES=("COINBASE_PRIMARY_SPOT_USD_1H","NATIVE_BASE_4H","BINANCE_LABELLED_MIRROR_4H")
WINDOWS=(
    (SOURCES[0],"CB_H1","2026-02-02","2026-05-08"),
    (SOURCES[0],"CB_H2","2026-05-13","2026-12-19"),
    (SOURCES[1],"DEX_H1","2026-03-01","2026-07-01"),
    (SOURCES[1],"DEX_H2","2026-07-01","2026-12-28"),
    (SOURCES[2],"MIRROR_2021_2022","2021-01-01","2023-01-01"),
    (SOURCES[2],"MIRROR_2023_2025","2023-01-01","2026-01-01"),
)

@dataclass(frozen=True)
class Pending:
    side:str
    asset:str
    signal:int
    due:int

def sha(path):
    return legacy.sha256(Path(path).read_bytes())

def verify_protocol(path=PROTOCOL):
    if sha(path)!=PROTOCOL_SHA or sha(legacy.__file__)!=LEGACY_SHA or sha(hourly.__file__)!=HOURLY_SHA:
        raise ValueError("Frozen protocol/source loader changed")
    p=legacy.strict_json(Path(path).read_bytes())
    declared=[(w["source"],w["id"],w["start"],w["end"]) for w in p["fixed_nonoverlapping_score_windows"]]
    if tuple(declared)!=WINDOWS or tuple(p["candidates"])!=CANDS or tuple(p["benchmarks"])!=BENCH or tuple(p["assumed_costs_per_leg"])!=tuple(COSTS):
        raise ValueError("Frozen rule inventory mismatch")
    if any((c["relative"],c["fixed_usd"])!=COSTS[k] for k,c in p["assumed_costs_per_leg"].items()):
        raise ValueError("Frozen costs mismatch")
    return p

def read_hourly(root,p):
    spec=p["source_specs"][SOURCES[0]]
    for name,digest in spec["file_sha256"].items():
        if sha(root/name)!=digest:
            raise ValueError("Coinbase source byte digest mismatch")
    bars={}
    reports={}
    for a,s in hourly.MARKETS.items():
        data,info=hourly.read_asset(root,s)
        if info["missing_hourly_utc"]!=spec["known_synchronized_absent_hours"] or info["zero_volume_hourly_utc"]!=spec["known_synchronized_zero_volume_hours"]:
            raise ValueError("Coinbase coverage changed")
        reports[a]=info
        bars[a]={t:legacy.Bar(t,*v[:4]) for t,v in data.items() if v[4]>0}
    invalid={legacy.timestamp(t) for t in spec["known_synchronized_absent_hours"]+spec["known_synchronized_zero_volume_hours"]}
    expected=set(range(hourly.START,hourly.END,3600))-invalid
    if len(expected)!=7986 or any(set(bars[a])!=expected for a in ASSETS):
        raise ValueError("Unexpected strict hourly time grid")
    return bars,{"source":SOURCES[0],"class":"CEX_PROXY","bar_seconds":3600,
                 "markets":hourly.MARKETS,"paired_valid_bars":len(expected),"source_records":reports}

def read_four(csv_path,manifest_path,p,name):
    spec=p["source_specs"][name]
    if sha(csv_path)!=spec["csv_sha256"] or sha(manifest_path)!=spec["manifest_sha256"]:
        raise ValueError("4h source byte digest mismatch")
    b,m,msha=legacy.load_dataset(csv_path,manifest_path)
    if m["dataset_class"]!=spec["class"] or msha!=spec["manifest_sha256"]:
        raise ValueError("4h source identity mismatch")
    return b,{"source":name,"class":m["dataset_class"],"bar_seconds":14400,
              "manifest":m,"manifest_sha256":msha,"per_asset_bar_counts":{a:len(b[a]) for a in ASSETS}}

def coverage(bars,first,end,step):
    return step in (3600,14400) and first%DAY==0 and end%DAY==0 and end-first>=60*DAY and all(
        t in bars[a] for a in ASSETS for t in range(first-WARMUP*step,end,step)
    )

def sma(seq,n):
    return statistics.fmean(seq[-n:])

def rsi(seq,n=6):
    changes=[b-a for a,b in zip(seq[-n-1:-1],seq[-n:])]
    gain=sum(max(0,x) for x in changes)
    loss=sum(max(0,-x) for x in changes)
    return 100*gain/(gain+loss) if gain+loss>0 else 50.0

def zscore(seq,n=24):
    reference=seq[-n-1:-1]
    sigma=statistics.pstdev(reference)
    return (seq[-1]-statistics.fmean(reference))/sigma if sigma else 0.0

def signal(model,c,age=0):
    """Return entry score or None, exit bool, using completed closes only."""
    if len(c)!=WARMUP or model not in CANDS:
        raise ValueError("Require registered rule and exact preceding history")
    if not all(math.isfinite(x) and x>0 for x in c):
        raise ValueError("Invalid completed close history")
    now=c[-1]
    if model==CANDS[0]:
        prev,cur=rsi(c[:-1]),rsi(c)
        trend=sma(c,48)
        return (cur-prev if prev<=30 and cur>30 and now>trend else None,
                cur>=60 or now<=trend or age>=12)
    if model==CANDS[1]:
        prev,cur=zscore(c[:-1]),zscore(c)
        trend=sma(c,72)
        return (cur-prev if prev<=-1.5 and cur>prev and now>trend else None,
                cur>=0 or now<=trend or age>=12)
    if model==CANDS[2]:
        high=max(c[-25:-1]); low=min(c[-13:-1])
        return (now/high-1 if now>high else None,now<low or age>=24)
    prev_sma=sma(c[:-1],12)
    moving=sma(c,12)
    mom=now/c[-73]-1
    entry=now>moving and c[-2]<=prev_sma and c[-4]>c[-3]>c[-2] and mom>0
    return (mom if entry else None,now<=moving or mom<=0 or age>=16)

def block_lower(logs,block,reps=REPS):
    if len(logs)<4*block:
        return None,None
    if block not in BLOCKS or type(reps) is not int or reps<1 or not all(math.isfinite(x) for x in logs):
        raise ValueError("Invalid bootstrap arguments")
    n=len(logs)
    q,rem=divmod(n,block)
    wrapped=logs+logs[:block-1]
    full=[sum(wrapped[i:i+block]) for i in range(n)]
    partial=[sum(wrapped[i:i+rem]) for i in range(n)] if rem else ()
    rng=random.Random(SEED)
    values=[]
    for _ in range(reps):
        total=sum(rng.choices(full,k=q))+(rng.choice(partial) if rem else 0.0)
        values.append(total/n)
    values.sort()
    def lo(alpha):
        return math.expm1(values[max(0,math.floor(alpha*(reps+1))-1)])
    return lo(.05),lo(.05/MULTIPLICITY)

def replay(bars,first,end,step,model,cost,*,reps=REPS,ledger=False):
    if model not in MODELS or not coverage(bars,first,end,step):
        raise ValueError("Invalid model or incomplete 60-day minimum scoring window")
    rel,fixed=cost
    if not (math.isfinite(rel) and 0<rel<1 and math.isfinite(fixed) and 0<=fixed<MINIMUM):
        raise ValueError("Invalid assumed per-leg friction")
    def fee(x):return x*rel+fixed
    cash=INITIAL; holding=None; qty=basis=0.0; bought_at=None
    peak=INITIAL; worst=0.0; stopped=False; stop_time=None; pending=None
    cycles=[]; fills=[]; daily=[INITIAL]; day_rows=[]
    hist={a:[bars[a][t].close for t in range(first-WARMUP*step,first,step)] for a in ASSETS}
    buys=sells=buy_veto=minimum_skip=exit_infeasible=0
    costs_paid=turnover=max_debit=0.0
    held_bars=0; signal_counts={"BUY":0,"SELL":0}
    day_buys=day_sells=day_held=0; day_fees=0.
    use_stop=model in CANDS
    def mark(prices):
        gross=qty*prices[holding] if holding is not None else 0.0
        return cash+(max(0.0,gross-fee(gross)) if holding is not None else 0.0)
    def observe(value,when):
        nonlocal peak,worst,stopped,stop_time
        if not math.isfinite(value) or value<=0:
            raise ArithmeticError("Invalid equity")
        peak=max(peak,value); worst=max(worst,1-value/peak)
        if use_stop and not stopped and worst>=SOFT:
            stopped=True; stop_time=when
    def make(side,a,t):
        signal_counts[side]+=1
        return Pending(side,a,t,t+step)

    for t in range(first,end,step):
        opens={a:bars[a][t].open for a in ASSETS}
        observe(mark(opens),t)
        sold=False
        if pending is not None:
            order=pending; pending=None
            if order.due!=t or order.signal+step!=t:
                raise ArithmeticError("Full-bar fill delay violated")
            if order.side=="SELL":
                if holding!=order.asset or qty<=0:
                    raise ArithmeticError("Sale inventory mismatch")
                gross=qty*opens[holding]
                c=fee(gross)
                if gross<=c:
                    exit_infeasible+=1
                else:
                    pnl=gross-c-basis; cash+=gross-c
                    cycles.append(pnl); costs_paid+=c; turnover+=gross
                    sells+=1;day_sells+=1;day_fees+=c
                    if ledger:fills.append({"side":"SELL","asset":holding,"signal":order.signal,"fill":t,"pnl":pnl})
                    holding=None;qty=basis=0.;bought_at=None;sold=True
            elif order.side=="BUY":
                if holding is not None:
                    raise ArithmeticError("Buy while holding")
                if stopped:
                    buy_veto+=1
                else:
                    debit=min(FRACTION*cash,CAP,max(0.,cash-RESERVE))
                    gross=(debit-fixed)/(1+rel)
                    if debit<MINIMUM or gross<=0:
                        minimum_skip+=1
                    else:
                        c=fee(gross)
                        actual=gross+c
                        if actual>cash-RESERVE+1e-10 or actual>CAP+1e-10 or not math.isclose(actual,debit,abs_tol=1e-10):
                            raise ArithmeticError("Budget invariant")
                        holding=order.asset;qty=gross/opens[holding];basis=actual;bought_at=t
                        cash-=actual;costs_paid+=c;turnover+=gross;max_debit=max(max_debit,actual)
                        buys+=1;day_buys+=1;day_fees+=c
                        if ledger:fills.append({"side":"BUY","asset":holding,"signal":order.signal,"fill":t,"debit":actual})
            else:
                raise ArithmeticError("Unknown instruction")
        observe(mark(opens),t)
        # Decide at t using only history ending BEFORE t. Actual open is used for
        # fill and risk marks, never to compute entry or indicator signals.
        if holding is not None and model in CANDS:
            age=(t-bought_at)//step
            if stopped or signal(model,hist[holding],age)[1]:
                pending=make("SELL",holding,t)
        elif holding is None and not stopped and not sold:
            if model in CANDS:
                scores={a:signal(model,hist[a])[0] for a in ASSETS}
                eligible=[a for a in ASSETS if scores[a] is not None]
                if eligible:
                    choice=max(eligible,key=lambda a:(scores[a],-ASSETS.index(a)))
                    pending=make("BUY",choice,t)
            elif model!="cash_only" and t==first:
                a=ASSETS[0] if model=="hold_WETH_passive" else ASSETS[1]
                pending=make("BUY",a,t)
        if holding is not None:
            held_bars+=1;day_held+=1
        closes={a:bars[a][t].close for a in ASSETS}
        value=mark(closes); observe(value,t+step)
        for a in ASSETS:
            hist[a]=(hist[a]+[closes[a]])[-WARMUP:]
        if (t+step)%DAY==0:
            daily.append(value)
            day_rows.append((t+step-DAY,value,day_buys,day_sells,day_held,day_fees))
            day_buys=day_sells=day_held=0;day_fees=0.
    n=(end-first)//DAY
    if len(daily)!=n+1 or buys-sells!=int(holding is not None) or sells!=len(cycles):
        raise ArithmeticError("Cycle/accounting calendar mismatch")
    if not math.isclose(cash,INITIAL+sum(cycles)-(basis if holding else 0),rel_tol=1e-10,abs_tol=1e-8):
        raise ArithmeticError("Cash reconciliation")
    logs=[math.log(b/a) for a,b in zip(daily,daily[1:])]
    if not math.isclose(sum(logs),math.log(daily[-1]/INITIAL),rel_tol=1e-10,abs_tol=1e-10):
        raise ArithmeticError("Compound identity")
    gain=sum(x for x in cycles if x>0); loss=-sum(x for x in cycles if x<0)
    pf=gain/loss if loss>0 else None
    bounds=None; checks=None
    if model in CANDS:
        bounds={}
        for b in BLOCKS:
            lo,adj=block_lower(logs,b,reps)
            bounds[str(b)]={"nominal_lower":lo,"bonferroni_lower":adj}
        checks={"closed_cycles_at_least_100":sells>=100,"closed_pf_at_least_1_5":pf is not None and pf>=1.5,
                "observed_open_close_dd_at_most_10pct":worst<=HARD,"positive_geometric_daily":daily[-1]>INITIAL,
                "positive_both_adjusted_bounds":all(x["bonferroni_lower"] is not None and x["bonferroni_lower"]>0 for x in bounds.values())}
    # Non-overlapping calendar quarter partitions on continuous daily marks,
    # separate descriptive folds, no reset within a scoring window.
    folds=[]
    group=[]
    prev_key=None
    start_equity=INITIAL
    for row in day_rows:
        dt=datetime.fromtimestamp(row[0],timezone.utc)
        k=f"{dt.year}-Q{1+(dt.month-1)//3}"
        if group and k!=prev_key:
            folds.append(fold(prev_key,group,start_equity));start_equity=group[-1][1];group=[]
        group.append(row);prev_key=k
    if group:folds.append(fold(prev_key,group,start_equity))
    if not math.isclose(math.prod(1+x["net_return"] for x in folds),daily[-1]/INITIAL,rel_tol=1e-10,abs_tol=1e-10):
        raise ArithmeticError("Fold compound reconciliation")
    result={"start_utc_inclusive":legacy.utc(first),"end_utc_exclusive":legacy.utc(end),"scored_days":n,
            "bar_seconds":step,"initial_account_usd":INITIAL,"final_exit_cost_adjusted_equity_usd":daily[-1],
            "total_account_net_return":daily[-1]/INITIAL-1,"geometric_daily_net_return":math.expm1(sum(logs)/n),
            "max_observed_open_close_drawdown":worst,"soft_stop_applied":use_stop,"soft_stop_triggered":stopped,
            "soft_stop_boundary_utc":legacy.utc(stop_time) if stop_time is not None else None,
            "closed_position_cycles":sells,"closed_winning_cycles":sum(x>0 for x in cycles),"closed_losing_cycles":sum(x<0 for x in cycles),
            "closed_cycle_profit_factor":pf,"closed_cycle_net_usd":sum(cycles),
            "buy_count":buys,"sell_count":sells,"minimum_budget_skips":minimum_skip,"risk_buy_vetoes":buy_veto,
            "exit_infeasible_count":exit_infeasible,"paid_modeled_cost_usd":costs_paid,
            "gross_executed_notional_turnover_usd":turnover,"max_all_in_buy_debit_usd":max_debit,
            "signal_counts":signal_counts,"held_bars":held_bars,"ending_cash_usd":cash,"ending_open_asset":holding,
            "terminal_unfilled_instruction":pending.side if pending else None,
            "block_lower_descriptive":bounds,"numeric_proxy_threshold_diagnostics":checks,
            "all_numeric_diagnostics_pass":all(checks.values()) if checks is not None else None,
            "nonoverlap_calendar_quarters":folds,"daily_marks_sha256":legacy.sha256(json.dumps(daily,separators=(",",":"),allow_nan=False).encode())}
    if ledger:result["fill_ledger"]=fills;result["daily_marks"]=daily
    return result

def fold(key,rows,start_equity):
    return {"quarter":key,"start_utc_inclusive":legacy.utc(rows[0][0]),
            "end_utc_exclusive":legacy.utc(rows[-1][0]+DAY),"days":len(rows),
            "start_equity_usd":start_equity,"end_equity_usd":rows[-1][1],"net_return":rows[-1][1]/start_equity-1,
            "buy_count":sum(x[2] for x in rows),"closed_cycles":sum(x[3] for x in rows),"held_bars":sum(x[4] for x in rows),
            "paid_modeled_cost_usd":sum(x[5] for x in rows)}

def run_windows(data,windows=WINDOWS):
    """Run all supplied frozen coverage windows with unchanged models/costs."""
    rows=[]
    for src,win,s,e in windows:
        bars,step=data[src]
        first,end=legacy.midnight(s),legacy.midnight(e)
        complete=coverage(bars,first,end,step)
        start=len(rows)
        for model in MODELS:
            for costname,cost in COSTS.items():
                meta={"source":src,"window":win,"model":model,"cost":costname,"classification":"CANDIDATE" if model in CANDS else "BENCHMARK",
                      "assumed_relative_cost_per_leg":cost[0],"assumed_fixed_usd_per_leg":cost[1]}
                if complete:
                    rows.append({**meta,"status":"SCORED_RETROSPECTIVE",**replay(bars,first,end,step,model,cost)})
                else:
                    rows.append({**meta,"status":"SKIP_INCOMPLETE_COVERAGE","start_utc_inclusive":legacy.utc(first),"end_utc_exclusive":legacy.utc(end),"bar_seconds":step})
        if complete:
            lookup={(r["model"],r["cost"]):r["total_account_net_return"] for r in rows[start:]}
            for r in rows[start:]:
                if r["model"] in CANDS:
                    r["excess_total_return_over_benchmarks"]={b:r["total_account_net_return"]-lookup[b,r["cost"]] for b in BENCH}
    return rows

def summarize(rows,source_meta,protocol_sha=PROTOCOL_SHA):
    attempted=[r for r in rows if r["model"] in CANDS]
    c=[r for r in attempted if r["status"]=="SCORED_RETROSPECTIVE"]
    rejection={}
    for m in CANDS:
        rr=[r for r in attempted if r["model"]==m]
        failures=[{"source":r["source"],"window":r["window"],"cost":r["cost"],
                   "failed_numeric_gates":[k for k,v in r.get("numeric_proxy_threshold_diagnostics",{}).items() if not v] if r["status"]=="SCORED_RETROSPECTIVE" else ["incomplete_coverage"]}
                  for r in rr if r["status"]!="SCORED_RETROSPECTIVE" or not r["all_numeric_diagnostics_pass"]]
        rejection[m]={"status":"REJECTED_NUMERIC_EVIDENCE" if failures else "NUMERIC_RESEARCH_ONLY_NOT_QUALIFIED",
                      "failed_scenarios":failures,"investment_qualified":False}
    return {"schema_version":1,"classification":"RETROSPECTIVE_DISTINCT_GENERIC_INTRADAY_SPOT_RESEARCH_NOT_OOS",
            "frozen_protocol_sha256":protocol_sha,"implementation_sha256":sha(__file__),
            "legacy_loader_sha256":LEGACY_SHA,"hourly_loader_sha256":HOURLY_SHA,
            "sources":source_meta,"planned_rows":len(rows),"planned_candidate_rows":len(attempted),
            "completed_rows":sum(r["status"]=="SCORED_RETROSPECTIVE" for r in rows),
            "coverage_skipped_rows":sum(r["status"]!="SCORED_RETROSPECTIVE" for r in rows),
            "completed_candidate_rows":len(c),"candidate_positive":sum(r["total_account_net_return"]>0 for r in c),
            "candidate_negative":sum(r["total_account_net_return"]<0 for r in c),"candidate_zero":sum(r["total_account_net_return"]==0 for r in c),
            "candidate_at_least_100_closed_cycles":sum(r["closed_position_cycles"]>=100 for r in c),
            "candidate_individual_all_numeric_pass_count":sum(r["all_numeric_diagnostics_pass"] for r in c),
            "joint_candidate_rejection":rejection,
            "bootstrap":{"blocks":list(BLOCKS),"replications_each":REPS,"seed":SEED,"comparisons":MULTIPLICITY,
                         "adjusted_tail_alpha":.05/MULTIPLICITY,"actual_replications":sum(REPS for r in c for x in r["block_lower_descriptive"].values() if x["bonferroni_lower"] is not None)},
            "all_rows":rows,"financial_decision":"NO_GO","live_trading":"DISABLED","authorized_capital_usd":0,
            "profitability_proved":False,"fresh_untouched_oos_verified":False,"verified_execution_costs":False,
            "independent_closed_cycles_verified":False,"qualified_prospective_days":0,
            "limitations":["No Toobit prices or venue fee/market microstructure in these inputs; not a destination exchange validation.",
                           "Known retrospective temporal windows; no fresh untouched holdout, training or claimed OOS. Sources overlap in 2026; four-hour vs hourly bar horizons differ.",
                           "Different scoring windows each start $100, no compounding across resets or source gaps. Within a window daily compound path and quarter partitions reconcile.",
                           "Underlying source prices include known DEX anomalies and third-party mirror limitations. No outcome-based filtering.",
                           "Only delayed candle opens and hypothetical positive friction; omit intrabar extremes, actual fill size, fee tiers, order book, settlement and venue availability.",
                           "Multiplicity only this predeclared family; no globally corrected selection or financial qualification. No claimed famous trader's endorsement or exact proprietary strategy."]}

def run(coinbase_root,native_csv,native_manifest,mirror_csv,mirror_manifest,protocol_path=PROTOCOL):
    p=verify_protocol(protocol_path)
    cb,cm=read_hourly(coinbase_root,p)
    dex,dm=read_four(native_csv,native_manifest,p,SOURCES[1])
    mirror,mm=read_four(mirror_csv,mirror_manifest,p,SOURCES[2])
    data={SOURCES[0]:(cb,3600),SOURCES[1]:(dex,14400),SOURCES[2]:(mirror,14400)}
    rows=run_windows(data)
    if len(rows)!=126 or sum(r["model"] in CANDS for r in rows)!=72:
        raise ArithmeticError("Frozen family incomplete")
    return summarize(rows,[cm,dm,mm])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("coinbase-root","native-csv","native-manifest","mirror-csv","mirror-manifest","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--protocol",type=Path,default=PROTOCOL)
    a=p.parse_args()
    inputs=(a.coinbase_root,a.native_csv,a.native_manifest,a.mirror_csv,a.mirror_manifest,a.protocol)
    if a.out.exists() or any(a.out.resolve()==path.resolve() for path in inputs):
        p.error("--out must be a new separate file")
    data=run(*inputs)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(data,f,indent=2,allow_nan=False);f.write("\n")

if __name__=="__main__":
    main()
