#!/usr/bin/env python3
"""Frozen daily cross-asset direction-disagreement diagnostic, offline only."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random

from scripts import strat01_primary_stress_absorption as prior

ID = "ARZ-PRIMARY-DAILY-DISAGREEMENT-20261229-V1"
BASE = "568ec15c61d77c38a5850591876e6036bd9a869e"
PRIOR_SHA = "08b4da025ce341ccf7592e233e59eefebdc74ed67f681c879d53553926b206df"
SOURCE_SHA = prior.SOURCE_SHA
STEP, DAY = prior.STEP, prior.DAY
START, END, ERAS = prior.START, prior.END, prior.ERAS
BTC, ETH, ASSETS = prior.BTC, prior.ETH, prior.ASSETS
Bar = prior.Bar
source = prior.source
COSTS = prior.COSTS
BLOCKS, REPS, SEED = (7,30), 20_000, 20261229
# 4 eras x 3 costs x 2 event metrics x 2 block lengths + 3 candidate accounts x 2.
PLANNED = 54
# Retain PR110's 186 planned comparisons (including earlier studies).
MULTIPLICITY = 186 + PLANNED
INITIAL, CAP, FRACTION, RESERVE, MIN_GROSS = 100.,20.,.2,10.,5.
SOFT_DD, HARD_DD = .08,.10
MODELS = ("loser_candidate", "winner_same_timing_control", "cash_only", "btc_passive20", "eth_passive20")
PROTOCOL = Path(__file__).resolve().parents[1]/"research/strat01/2026-12-29-primary-daily-disagreement-protocol.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def decision(days,t):
    """Only two prior complete days, no magnitude threshold; current day not read."""
    if any(t-i*DAY not in days[a] for a in ASSETS for i in (1,2)):
        return None
    directions = {a: (days[a][t-DAY][2] > days[a][t-2*DAY][2]) -
                     (days[a][t-DAY][2] < days[a][t-2*DAY][2]) for a in ASSETS}
    if directions[BTC] == -1 and directions[ETH] == 1:
        return (BTC,ETH)
    if directions[BTC] == 1 and directions[ETH] == -1:
        return (ETH,BTC)
    return ()


def schedule(bars,start=START,end=END):
    require(start%DAY == end%DAY == 0 and start < end, "invalid calendar")
    days=prior.daily(bars);attempts=[];counts=Counter();next_allowed=start
    for t in range(start,end,DAY):
        d=decision(days,t)
        if d is None:
            counts["unavailable_signal_day"]+=1
            continue
        counts["evaluated_signal_day"]+=1
        if not d:
            counts["not_triggered"]+=1
            continue
        counts["triggered"]+=1
        entry=t+STEP;exit=entry+DAY
        row=dict(signal_epoch=t,entry_epoch=entry,exit_epoch=exit,
                 signal_utc=source.utc(t),entry_utc=source.utc(entry),exit_utc=source.utc(exit),
                 selected_loser=d[0],prior_winner=d[1])
        if entry<=next_allowed:
            row["disposition"]="OVERLAP_OR_SAME_BOUNDARY_SKIP"
        else:
            next_allowed=exit  # reserve first, even if future coverage subsequently missing
            if exit>=end:
                row["disposition"]="RIGHT_CENSORED"
            elif not prior.covered(bars,d[0],entry,exit):
                row["disposition"]="INCOMPLETE_LOSER_TRADE_CENSORED"
            else:
                row["disposition"]="SCORED"
        counts[row["disposition"]]+=1
        attempts.append(row)
    require(counts["unavailable_signal_day"]+counts["evaluated_signal_day"]==(end-start)//DAY,"calendar mismatch")
    require(counts["evaluated_signal_day"]==counts["triggered"]+counts["not_triggered"],"signal count mismatch")
    require(counts["triggered"]==len(attempts),"attempt count mismatch")
    return attempts,dict(counts)


def attach_results(bars,events):
    for e in events:
        if e["disposition"]!="SCORED":
            continue
        a,b=e["entry_epoch"],e["exit_epoch"]
        e["modeled_trade_returns"]={}
        for label,cost in COSTS.items():
            own=prior.trade_return(bars,e["selected_loser"],a,b,cost)
            win=prior.trade_return(bars,e["prior_winner"],a,b,cost)
            e["modeled_trade_returns"][label] = {
                "loser_net_return_per_debit":own,
                "same_time_winner_net_return_per_debit":win,
            }
    return events


def describe(xs):
    return prior.describe(xs)


def empty_bound():
    return dict(nominal_lower=None,adjusted_lower=None,draws=0,empty_draws=0,available=False)


def block_bootstrap_many(values,start,end,block,reps=REPS):
    """Common uniform calendar-block resamples, ratio of sums to observed count.

    Each metric dict is timestamp->net event return or daily log mark return.
    Missing/empty event days count as zero observations, not zero event returns.
    """
    n=(end-start)//DAY
    require(start%DAY==end%DAY==0 and n>0 and block in BLOCKS and reps>=1,"bad calendar/block")
    for x in values.values():
        require(all(start<=t<end and t%DAY==0 and math.isfinite(v) for t,v in x.items()),"bad bootstrap observation")
    result={k:empty_bound() for k in values}
    if n<4*block:
        return result
    good={k:x for k,x in values.items() if len(x)>=2}
    if not good:
        return result
    q,rem=divmod(n,block)
    rng=random.Random(SEED)
    prepared={}
    count_tables={}
    obs_groups={}
    for k,x in good.items():
        obs=tuple(start+i*DAY in x for i in range(n))
        raw=[x.get(start+i*DAY,0.) for i in range(n)]
        def windows(v,length):
            if not length:
                return None
            wrap=list(v)+list(v[:length-1])
            return [sum(wrap[i:i+length]) for i in range(n)]
        if obs not in obs_groups:
            group=len(obs_groups);obs_groups[obs]=group
            count_tables[group]=(windows(obs,block),windows(obs,rem))
        prepared[k]=(obs_groups[obs],windows(raw,block),windows(raw,rem))
    outs={k:[] for k in good};empties=Counter();indices=range(n)
    for _ in range(reps):
        draw=rng.choices(indices,k=q)
        tail=rng.randrange(n) if rem else None
        counts={obs:sum(a[j] for j in draw)+(b[tail] if rem else 0)
                for obs,(a,b) in count_tables.items()}
        for k,(obs,a,b) in prepared.items():
            count=counts[obs]
            if count:
                outs[k].append((sum(a[j] for j in draw)+(b[tail] if rem else 0))/count)
            else:
                empties[k]+=1
    for k,out in outs.items():
        out.sort()
        def lower(alpha):
            return out[max(0,math.floor(alpha*(len(out)+1))-1)] if out else None
        result[k]=dict(nominal_lower=lower(.05),adjusted_lower=lower(.05/MULTIPLICITY),
                       draws=reps,empty_draws=empties[k],available=bool(out))
    return result


def event_summaries(events,era,a,b,reps=REPS):
    subset=[e for e in events if a<=e["signal_epoch"]<b]
    scores=[e for e in subset if "modeled_trade_returns" in e]
    rows={};metrics={}
    for cost in COSTS:
        own={};win={};paired={}
        for e in scores:
            t=e["signal_epoch"];r=e["modeled_trade_returns"][cost]
            x,y=r["loser_net_return_per_debit"],r["same_time_winner_net_return_per_debit"]
            if x is None:
                continue
            own[t]=x
            if y is not None:
                win[t]=y;paired[t]=x-y
        rows[cost]=dict(signal_era=era,cost=cost,triggers=len(subset),dispositions=dict(Counter(e["disposition"] for e in subset)),
                        loser=describe(list(own.values())),same_time_winner=describe(list(win.values())),
                        loser_in_matched_subset=describe([own[t] for t in win]),
                        paired_loser_excess=describe(list(paired.values())),
                        mathematical_equal_asset_choice_mean=((sum(own[t]+win[t] for t in win)/(2*len(win))) if win else None),
                        missing_or_infeasible_loser=len(scores)-len(own),missing_winner_pair=len(own)-len(win),
                        bounds={"own":{},"paired_excess":{}})
        metrics[(cost,"own")]=own;metrics[(cost,"paired_excess")]=paired
    for bl in BLOCKS:
        bounds=block_bootstrap_many(metrics,a,b,bl,reps)
        for (c,m),v in bounds.items():
            rows[c]["bounds"][m][str(bl)]=v
    return list(rows.values())


def account_window(audit):
    r=max(audit["full_utc_day_segments"],key=lambda x:(x["days"],-source.epoch(x["start_utc"])))
    first=source.epoch(r["start_utc"])+2*DAY
    end=source.epoch(r["end_exclusive_utc"])
    require(first<end,"no continuous warm account window")
    return first,end


def account(bars,events,first,end,model,cost):
    require(model in MODELS,"unsupported model")
    r,f=cost;cash=INITIAL;qty=0.;basis=0.;position=None;pending_exit=None;scheduled=None
    stop=None;peak=INITIAL;worst=0.;fees=0.;cycles=[];buys=sells=skips=infeasible=0;maxdebit=0.
    lock_eligible=model in ("loser_candidate","winner_same_timing_control")
    if lock_eligible:
        # Include right-censored intended entries: do not discard with knowledge of end.
        asset_key="selected_loser" if model=="loser_candidate" else "prior_winner"
        entries={e["entry_epoch"]:(e[asset_key],e["exit_epoch"]) for e in events
                 if e["disposition"]!="OVERLAP_OR_SAME_BOUNDARY_SKIP" and first<=e["signal_epoch"]<end}
    elif model=="cash_only":
        entries={}
    else:
        entries={first+STEP:(BTC if model=="btc_passive20" else ETH,end+STEP)}
    marks=[INITIAL];logs={};cycle_receipt=[]
    def mark(price):
        return cash+(max(0.,qty*price*(1-r)-f) if position else 0.)
    def see(value,t):
        nonlocal peak,worst,stop
        require(math.isfinite(value) and value>0,"invalid equity")
        peak=max(peak,value);worst=max(worst,1-value/peak)
        if lock_eligible and stop is None and worst>=SOFT_DD:
            stop=t
    for t in range(first,end,STEP):
        see(mark(bars[position][t].open if position else 0.),t)
        if position and stop is not None and pending_exit is None:
            pending_exit=t+STEP
        if position and (scheduled==t or (pending_exit is not None and pending_exit<=t)):
            gross=qty*bars[position][t].open;net=gross*(1-r)-f
            if net<=0:
                infeasible+=1;pending_exit=t+STEP
            else:
                require(t not in entries,"equal-boundary reentry prohibited")
                cycle_receipt.append((position,net-basis));cycles.append(net-basis);sells+=1
                cash+=net;fees+=gross*r+f;qty=basis=0.;position=None;pending_exit=scheduled=None
        if t in entries:
            if stop is not None:
                skips+=1
            else:
                require(position is None,"overlapping position")
                asset,exit=entries[t]
                cap=min(CAP,FRACTION*cash,cash-RESERVE)
                gross=(cap-f)/(1+r)
                if gross<MIN_GROSS:
                    skips+=1
                else:
                    qty=gross/bars[asset][t].open;basis=cap;cash-=cap
                    fees+=gross*r+f;buys+=1;position=asset;maxdebit=max(maxdebit,cap);scheduled=exit
                    require(cash>=RESERVE-1e-10 and cap<=CAP+1e-10,"cash/debit invariant")
        see(mark(bars[position][t].open if position else 0.),t)
        if position and stop is not None and pending_exit is None:
            pending_exit=t+STEP
        if position:
            x=bars[position][t]
            see(mark(x.high),t+STEP);see(mark(x.low),t+STEP)
        value=mark(bars[position][t].close if position else 0.)
        see(value,t+STEP)
        if position and stop is not None and pending_exit is None:
            pending_exit=t+2*STEP
        if (t+STEP)%DAY==0:
            logs[t+STEP-DAY]=math.log(value/marks[-1]);marks.append(value)
    require(len(marks)==(end-first)//DAY+1 and buys-sells==int(position is not None),"calendar/cycles")
    require(math.isclose(cash,INITIAL+sum(cycles)-(basis if position else 0.),rel_tol=1e-10,abs_tol=1e-9),"cash reconciliation")
    require(math.isclose(sum(logs.values()),math.log(marks[-1]/INITIAL),rel_tol=1e-10,abs_tol=1e-10),"compound reconciliation")
    gains=sum(x for x in cycles if x>0);losses=-sum(x for x in cycles if x<0)
    pf=gains/losses if losses else None
    out=dict(model=model,first_utc=source.utc(first),end_exclusive_utc=source.utc(end),days=len(logs),
             initial_usd=INITIAL,final_exit_cost_adjusted_equity_usd=marks[-1],total_net_return=marks[-1]/INITIAL-1,
             geometric_daily_net_return=math.expm1(sum(logs.values())/len(logs)),
             max_high_before_low_envelope_drawdown=worst,soft_lock_utc=source.utc(stop) if stop is not None else None,
             closed_cycles=sells,closed_cycle_asset_counts=dict(Counter(a for a,n in cycle_receipt)),
             closed_pf=pf,buy_fills=buys,modeled_paid_costs_usd=fees,skipped_entries=skips,max_all_in_buy_debit_usd=maxdebit,
             ending_cash_usd=cash,ending_position=position,infeasible_exit_count=infeasible,
             daily_marks_sha256=hashlib.sha256(json.dumps(marks,separators=(",",":"),allow_nan=False).encode()).hexdigest())
    return out,logs


def run(inputs,protocol):
    p=source.strict_json(protocol.read_bytes())
    require(p["id"]==ID and p["script_sha256"]==digest(__file__) and
            p["prior_dependency_sha256"]==PRIOR_SHA and digest(prior.__file__)==PRIOR_SHA and
            p["source_dependency_sha256"]==SOURCE_SHA,"implementation or protocol mismatch")
    audit,bars=prior.load_input(inputs)
    events,counts=schedule(bars);attach_results(bars,events)
    event_rows=[r for name,a,b in ERAS for r in event_summaries(events,name,a,b)]
    first,end=account_window(audit);acc_events,acc_counts=schedule(bars,first,end)
    account_rows=[];candidate_logs={}
    for costlabel,cost in COSTS.items():
        for model in MODELS:
            row,logs=account(bars,acc_events,first,end,model,cost)
            account_rows.append(dict(cost=costlabel,**row))
            if model=="loser_candidate":
                candidate_logs[costlabel]=logs
    candidate_bounds={c:{} for c in COSTS}
    for block in BLOCKS:
        for cost,v in block_bootstrap_many(candidate_logs,first,end,block).items():
            for k in ("nominal_lower","adjusted_lower"):
                if v[k] is not None:
                    v[k]=math.expm1(v[k])
            candidate_bounds[cost][str(block)]=v
    for row in account_rows:
        if row["model"]!="loser_candidate":
            continue
        row["bounds_daily_geometric"]=candidate_bounds[row["cost"]]
        row["gates"]={
            "cycles_at_least_100":row["closed_cycles"]>=100,
            "closed_pf_at_least_1_5":row["closed_pf"] is not None and row["closed_pf"]>=1.5,
            "max_envelope_dd_at_most_10pct":row["max_high_before_low_envelope_drawdown"]<=HARD_DD,
            "positive_geometric_daily":row["geometric_daily_net_return"]>0,
            "positive_both_adjusted_bounds":all(v["adjusted_lower"] is not None and v["adjusted_lower"]>0
                for v in row["bounds_daily_geometric"].values()),
        }
        row["all_gates"]=all(row["gates"].values())
        bench={x["model"]:x["total_net_return"] for x in account_rows if x["cost"]==row["cost"] and x["model"]!=row["model"]}
        row["excess_returns_over_benchmarks"]={k:row["total_net_return"]-v for k,v in bench.items()}
        row["strictly_beats_all_benchmarks"]=all(v>0 for v in row["excess_returns_over_benchmarks"].values())
    require(len(event_rows)==12 and len(account_rows)==15,"family incomplete")
    clean=[{k:v for k,v in e.items() if not k.endswith("_epoch")} for e in events]
    event_draws=sum(v["draws"] for row in event_rows for blocks in row["bounds"].values() for v in blocks.values())
    account_draws=sum(v["draws"] for blocks in candidate_bounds.values() for v in blocks.values())
    return dict(id=ID,reviewed_main=BASE,protocol_sha256=digest(protocol),script_sha256=digest(__file__),
                dependency_sha256={"prior":PRIOR_SHA,"source":SOURCE_SHA},input_pins=prior.INPUT_PINS,
                coverage=audit["full_utc_day_segments"],source_missing_or_invalid=audit["paired_missing_or_invalid"],
                source_scope=audit["scope"],raw_redistributed=False,event_decision_coverage=counts,events=clean,
                event_summaries=event_rows,continuous_account_decision_coverage=acc_counts,continuous_account_summaries=account_rows,
                bootstrap=dict(planned_comparisons=PLANNED,comparison_denominator=MULTIPLICITY,reps_each=REPS,
                               seed=SEED,block_days=BLOCKS,event_draws_actual=event_draws,account_draws_actual=account_draws),
                financial_decision="NO_GO",profitability_proved=False,fresh_untouched_oos_verified=False,
                verified_execution_costs=False,verified_toobit_data=False,prospective_paper_days=0,
                live_trading="DISABLED",authorized_capital_usd=0,
                limitations=[
                    "Retrospective Coinbase USD spot, not DEX/Toobit order flow, executable quotes or fills.",
                    "Same-time prior winner and mathematical average of both single-choice outcomes are diagnostic controls; no randomized causal inference. Equal-choice average is not one executable two-position portfolio.",
                    "Twenty-USD per-trade outcomes are not portfolio returns. Separate continuous account retains one position, cap/reserve and permanent 8% lock for both candidate and active control.",
                    "Calendar-block bounds are descriptive on serially correlated/nonstationary markets and prior research; 240 denominator does not correct the entire project search. No untouched OOS.",
                    "Booked cost scenarios are hypothetical; sizing/risk path differs by cost. Intrabar high-before-low envelope is conservative rather than observed order, and stop cannot guarantee loss bound.",
                    "Preserve all intended triggers, censor missing future score instead of filling, and reserve overlap slot without using future completeness. Account terminal position, if any, is marked at modeled liquidation cost, not fictional exit.",
                    "No actual provider call, funding, trading or permission."
                ])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir",type=Path,required=True)
    parser.add_argument("--protocol",type=Path,default=PROTOCOL)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    require(not args.out.exists(),"require new output")
    data=run(args.input_dir,args.protocol)
    with args.out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")


if __name__=="__main__":
    main()
