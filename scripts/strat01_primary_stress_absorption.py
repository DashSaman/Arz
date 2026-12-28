#!/usr/bin/env python3
"""Frozen fixed-horizon market-wide stress absorption diagnostic; offline only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
import random
import statistics
from collections import Counter
from itertools import accumulate
from scripts import strat01_primary_sixhour_source_audit as source

ID='ARZ-PRIMARY-STRESS-ABSORPTION-20261228-V1'
BASE='65aaf999a35f261bee59bfc3570f8a8603e7e2c6'
SOURCE_SHA='8a67ceedfae82c837ff17a615a74e229c19efa6402e07822a9017b7dd470a5ce'
INPUT_PINS={'BTC-USD':('4c01bfad35b06b8a27b78b537fd1182a1ed749a48e0339449672ad67f496c299','faccdb1c17db12457f8171c10c82ab2b002c6286c52a77d8bc5fb06cd8ce3bdf'),'ETH-USD':('a8bdee79d86333f67ff7d054264f5cc8ec0ed0936d0e4efb529785e50481ab0d','852e3ad10a7a31002fa7888f9b4b301a5e4230c2131c2f09cb086506aafd3e25')}
STEP,DAY=21600,86400
BTC,ETH='BTC-USD','ETH-USD'
ASSETS=(BTC,ETH)
START,END=source.epoch('2018-01-01T00:00:00Z'),source.epoch('2026-12-28T00:00:00Z')
ERAS=tuple((n,source.epoch(a+'T00:00:00Z'),source.epoch(b+'T00:00:00Z')) for n,a,b in [('2018-2020','2018-01-01','2021-01-01'),('2021-2023','2021-01-01','2024-01-01'),('2024-2026','2024-01-01','2026-12-28'),('all','2018-01-01','2026-12-28')])
COSTS={'fee_floor_sensitivity':(0.001,0.0),'mid_assumed':(0.0025,0.02),'heavy_assumed':(0.005,0.05)}
HORIZON=3*DAY
LAG=28*DAY
LOOKBACK=31*DAY
BLOCKS=(7,30); REPS=20_000; SEED=20261228
# 4 time partitions x 3 costs x 3 metrics x 2 blocks + 3 account costs x 2 blocks;
# conservatively retain earlier shock (36) and primary-weekly family (72) comparisons.
MULTIPLICITY=186
PROTOCOL=Path(__file__).resolve().parents[1]/'research/strat01/2026-12-28-primary-stress-absorption-protocol.json'


def require(c,m):
    if not c: raise ValueError(m)


def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@dataclass(frozen=True)
class Bar:
    open:float; high:float; low:float; close:float; volume:float


def load_input(path):
    require(digest(source.__file__)==SOURCE_SHA,'Source audit implementation mismatch')
    audit=source.audit(path)
    bars={}
    for a in ASSETS:
        m=audit['assets'][a];f=path/(a+'.csv')
        require((m['combined_csv_sha256'],m['combined_metadata_sha256'])==INPUT_PINS[a] and digest(f)==INPUT_PINS[a][0],'Input pin mismatch')
        rows={}
        with f.open() as fp:
            r=csv.reader(fp);require(next(r)==['time','open','high','low','close','volume'],'CSV schema mismatch')
            for s in r:
                x=Bar(*map(float,s[1:]));require(all(math.isfinite(v) for v in vars(x).values()),'Nonfinite float')
                if x.volume>0: rows[int(s[0])]=x
        require(len(rows)==m['positive_volume_valid'],'Positive-volume row mismatch')
        bars[a]=rows
    return audit,bars


def daily(bars):
    days={}
    for a in ASSETS:
        r={}
        for t in bars[a]:
            if t%DAY or any(t+i*STEP not in bars[a] for i in range(4)):continue
            v=[bars[a][t+i*STEP] for i in range(4)]
            r[t]=(max(x.high for x in v),min(x.low for x in v),v[-1].close,sum(x.close*x.volume for x in v))
        days[a]=r
    return days


def evaluate_signal(days,t):
    """Only completed days through t-DAY. No future membership or prices."""
    needed=list(range(t-LOOKBACK,t,DAY))
    if any(d not in days[BTC] for d in needed) or any(t-i*DAY not in days[ETH] for i in (1,2)):
        return None
    a,old=days[BTC][t-DAY],days[BTC][t-2*DAY]
    peer,peer_old=days[ETH][t-DAY],days[ETH][t-2*DAY]
    return (math.log(a[2]/old[2])<=-0.03 and math.log(peer[2]/peer_old[2])<=-0.03
            and a[0]>a[1] and a[2]>=(a[0]+a[1])/2
            and a[3]>=statistics.median(days[BTC][d][3] for d in needed[:-1]))


def covered(bars,asset,entry,exit):
    # Check every held 6h bucket plus exit open. Missing data never replaced with closes.
    return all(t in bars[asset] for t in range(entry,exit+STEP,STEP))


def schedule(bars,start=START,end=END):
    days=daily(bars);attempts=[];counts=Counter();next_allowed=start
    for t in range(start,end,DAY):
        sig=evaluate_signal(days,t)
        if sig is None: counts['unavailable_signal_day']+=1;continue
        counts['evaluated_signal_day']+=1
        if not sig: counts['not_triggered']+=1;continue
        counts['triggered']+=1
        entry=t+STEP;exit=entry+HORIZON
        row={'signal_utc':source.utc(t),'entry_utc':source.utc(entry),'exit_utc':source.utc(exit),'signal_epoch':t,'entry_epoch':entry,'exit_epoch':exit}
        if entry<=next_allowed:
            row['disposition']='OVERLAP_OR_SAME_BOUNDARY_SKIP'
        else:
            # Reserve the fixed time slot before checking whether its future observations exist.
            next_allowed=exit
            if exit>=end:row['disposition']='RIGHT_CENSORED'
            elif not covered(bars,BTC,entry,exit):row['disposition']='INCOMPLETE_BTC_TRADE_CENSORED'
            else:row['disposition']='SCORED'
        counts[row['disposition']]+=1;attempts.append(row)
    require(counts['evaluated_signal_day']+counts['unavailable_signal_day']==(end-start)//DAY,'Calendar mismatch')
    require(counts['evaluated_signal_day']==counts['triggered']+counts['not_triggered'],'Signal count mismatch')
    require(counts['triggered']==len(attempts),'Attempt count mismatch')
    return attempts,dict(counts)


def trade_return(bars,a,entry,exit,cost):
    if not covered(bars,a,entry,exit):return None
    r,f=cost;debit=20.;gross=(debit-f)/(1+r);units=gross/bars[a][entry].open
    proceeds=units*bars[a][exit].open*(1-r)-f
    # Nonpositive theoretical liquidation value is an infeasible close, not fabricated loss fill.
    return None if proceeds<=0 else proceeds/debit-1


def attach_results(bars,events):
    for e in events:
        if e['disposition']!='SCORED':continue
        a,b=e['entry_epoch'],e['exit_epoch']
        result={}
        for label,cost in COSTS.items():
            own=trade_return(bars,BTC,a,b,cost)
            result[label]={'btc_triggered_net_return_per_debit':own,'eth_same_time_net_return_per_debit':trade_return(bars,ETH,a,b,cost),'btc_28_days_earlier_net_return_per_debit':trade_return(bars,BTC,a-LAG,b-LAG,cost)}
        e['modeled_trade_returns']=result
    return events


def describe(xs):
    if not xs:return {'n':0,'mean':None,'median':None,'win_rate':None,'profit_factor':None,'sum_return_units':0.,'worst':None,'best':None}
    gains=sum(x for x in xs if x>0);losses=-sum(x for x in xs if x<0)
    return {'n':len(xs),'mean':statistics.fmean(xs),'median':statistics.median(xs),'win_rate':sum(x>0 for x in xs)/len(xs),'profit_factor':gains/losses if losses else None,'sum_return_units':sum(xs),'worst':min(xs),'best':max(xs)}


def block_bootstrap(values,start,end,block,reps=REPS):
    """Circular calendar blocks; per-replicate statistic=sum(return)/sampled event count.
    `values` contains paired, finite observations, one per UTC signal day; none means empty.
    Repeated draws with no events are counted and omitted, never replaced with zero.
    """
    n=(end-start)//DAY
    require(block in BLOCKS and reps>=1 and all(start<=t<end and t%DAY==0 and math.isfinite(x) for t,x in values.items()),'Invalid bootstrap grid')
    if len(values)<2 or n<4*block:return {'nominal_lower':None,'adjusted_lower':None,'draws':0,'empty_draws':0,'available':False}
    raw=[(values.get(start+i*DAY,0.),int(start+i*DAY in values)) for i in range(n)]
    wrapped=raw+raw[:block-1];q,rem=divmod(n,block)
    def windows(b):
        # Compress equal block sums/counts into weights to avoid building long vectors for each draw.
        counter=Counter((sum(v for v,k in wrapped[i:i+b]),sum(k for v,k in wrapped[i:i+b])) for i in range(n))
        samples=list(counter);weights=list(accumulate(counter.values()));return samples,weights
    full,w=windows(block);partial,pw=windows(rem) if rem else (None,None)
    rng=random.Random(SEED);out=[];empties=0
    for _ in range(reps):
        draw=rng.choices(full,cum_weights=w,k=q)
        if rem:draw+=rng.choices(partial,cum_weights=pw,k=1)
        total=sum(v for v,k in draw);count=sum(k for v,k in draw)
        if count:out.append(total/count)
        else:empties+=1
    out.sort()
    def lower(alpha):return out[max(0,math.floor(alpha*(len(out)+1))-1)] if out else None
    return {'nominal_lower':lower(0.05),'adjusted_lower':lower(0.05/MULTIPLICITY),'draws':reps,'empty_draws':empties,'available':bool(out)}


def event_summary(events,a,b,cost,reps=REPS):
    subset=[e for e in events if a<=e['signal_epoch']<b];scores=[e for e in subset if 'modeled_trade_returns' in e]
    obs={key:{} for key in ('own','peer_excess','lag_excess')};peer={};lag={};matched_own_peer={};matched_own_lag={}
    for e in scores:
        t=e['signal_epoch'];r=e['modeled_trade_returns'][cost]
        x,y,z=(r[k] for k in ('btc_triggered_net_return_per_debit','eth_same_time_net_return_per_debit','btc_28_days_earlier_net_return_per_debit'))
        if x is None:continue
        obs['own'][t]=x
        if y is not None:peer[t]=y;matched_own_peer[t]=x;obs['peer_excess'][t]=x-y
        if z is not None:lag[t]=z;matched_own_lag[t]=x;obs['lag_excess'][t]=x-z
    result={'triggers':len(subset),'dispositions':dict(Counter(e['disposition'] for e in subset)),'own':describe(list(obs['own'].values())),
            'same_time_eth_matched':describe(list(peer.values())),'own_in_eth_matched_subset':describe(list(matched_own_peer.values())),
            'prior_28d_btc_matched':describe(list(lag.values())),'own_in_lag_matched_subset':describe(list(matched_own_lag.values())),
            'peer_excess':describe(list(obs['peer_excess'].values())),'lag_excess':describe(list(obs['lag_excess'].values())),
            'missing_or_infeasible_own':len(scores)-len(obs['own']),'eth_pairs_missing':len(obs['own'])-len(peer),'lag_pairs_missing':len(obs['own'])-len(lag),
            'bounds':{key:{str(k):block_bootstrap(v,a,b,k,reps) for k in BLOCKS} for key,v in obs.items()},
            'all_matching_windows_by_signal_era_not_exit_era':True}
    return result


def account_window(audit):
    r=max(audit['full_utc_day_segments'],key=lambda x:(x['days'],-source.epoch(x['start_utc'])))
    first=source.epoch(r['start_utc'])+LOOKBACK;end=source.epoch(r['end_exclusive_utc'])
    require(first<end,'No continuous warm account window')
    return first,end


def account(bars,events,first,end,model,cost,reps=REPS):
    """One fully funded position; separate execution path; permanent risk lock for candidate."""
    r,f=cost;cash=100.;qty=0.;basis=0.;position=None;pending_exit=None;stop=None;peak=100.;worst=0.;fees=0.;cycles=[];buys=0;sells=0;skips=0;maxdebit=0.;infeasible=0
    entry_map={e['entry_epoch']:e['exit_epoch'] for e in events if e['disposition']!='OVERLAP_OR_SAME_BOUNDARY_SKIP' and first<=e['signal_epoch']<end}
    if model=='cash_only':entry_map={}
    elif model.endswith('_passive20'):entry_map={first+STEP:end+STEP}
    asset=ETH if model=='eth_passive20' else BTC
    locked=model=='candidate';daily_marks=[100.];daily_obs={};scheduled=None
    def mark(p):return cash+(max(0.,qty*p*(1-r)-f) if position else 0.)
    def see(value,when):
        nonlocal peak,worst,stop
        require(math.isfinite(value) and value>0,'Invalid equity')
        peak=max(peak,value);worst=max(worst,1-value/peak)
        if locked and stop is None and worst>=.08:stop=when
    for t in range(first,end,STEP):
        x=bars[asset][t]
        see(mark(x.open),t)
        if position and stop is not None and pending_exit is None:pending_exit=t+STEP
        if position and ((scheduled==t) or (pending_exit is not None and pending_exit<=t)):
            gross=qty*x.open;net=gross*(1-r)-f
            if net<=0:infeasible+=1;pending_exit=t+STEP
            else:
                cash+=net;fees+=gross*r+f;cycles.append(net-basis);sells+=1;qty=basis=0.;position=None;pending_exit=scheduled=None
                require(t not in entry_map,'Same boundary exit and entry')
        if t in entry_map:
            if stop is not None:skips+=1
            elif position is not None:raise ValueError('Overlapping account positions')
            else:
                cap=min(20.,.2*cash,cash-10.);gross=(cap-f)/(1+r)
                if gross<5:skips+=1
                else:
                    qty=gross/x.open;basis=cap;cash-=cap;fees+=gross*r+f;buys+=1;position=asset;maxdebit=max(maxdebit,cap);scheduled=entry_map[t]
                    require(cash>=10.-1e-10 and cap<=20.+1e-10,'Cash/debit invariant')
        see(mark(x.open),t)
        # Whole interval held: high-before-low is a conservative envelope, discovered only at close.
        if position:
            see(mark(x.high),t+STEP);see(mark(x.low),t+STEP)
        see(mark(x.close),t+STEP)
        if position and stop is not None and pending_exit is None:pending_exit=t+2*STEP
        if (t+STEP)%DAY==0:
            m=mark(x.close);daily_obs[t+STEP-DAY]=math.log(m/daily_marks[-1]);daily_marks.append(m)
    require(len(daily_marks)==(end-first)//DAY+1 and buys-sells==int(position is not None),'Calendar/cycle reconciliation')
    require(math.isclose(cash,100.+sum(cycles)-(basis if position else 0.),rel_tol=1e-10,abs_tol=1e-9),'Cash reconciliation')
    require(math.isclose(sum(daily_obs.values()),math.log(daily_marks[-1]/100.),rel_tol=1e-10,abs_tol=1e-10),'Compound reconciliation')
    gains=sum(x for x in cycles if x>0);losses=-sum(x for x in cycles if x<0);pf=gains/losses if losses else None
    bounds={str(k):block_bootstrap(daily_obs,first,end,k,reps) for k in BLOCKS} if locked else None
    # Account bootstrap units are daily log return; transform for simple geometric daily presentation.
    if bounds:
        for v in bounds.values():
            for key in ('nominal_lower','adjusted_lower'):
                if v[key] is not None:v[key]=math.expm1(v[key])
    gates={'cycles_at_least_100':sells>=100,'closed_pf_at_least_1_5':pf is not None and pf>=1.5,'max_envelope_dd_at_most_10pct':worst<=.1,'positive_geometric_daily':daily_marks[-1]>100.,'positive_both_adjusted_bounds':all(v['adjusted_lower'] is not None and v['adjusted_lower']>0 for v in bounds.values())} if locked else None
    return {'model':model,'first_utc':source.utc(first),'end_exclusive_utc':source.utc(end),'days':len(daily_obs),'initial_usd':100.,'final_exit_cost_adjusted_equity_usd':daily_marks[-1],'total_net_return':daily_marks[-1]/100.-1,'geometric_daily_net_return':math.expm1(math.log(daily_marks[-1]/100.)/len(daily_obs)), 'max_high_before_low_envelope_drawdown':worst,'soft_lock_utc':source.utc(stop) if stop is not None else None,'closed_cycles':sells,'closed_pf':pf,'buy_fills':buys,'modeled_paid_costs_usd':fees,'skipped_entries':skips,'max_all_in_buy_debit_usd':maxdebit,'ending_cash_usd':cash,'ending_position':position,'infeasible_exit_count':infeasible,'bounds_daily_geometric':bounds,'gates':gates,'all_gates':all(gates.values()) if gates else None,'daily_marks_sha256':hashlib.sha256(json.dumps(daily_marks,separators=(',',':'),allow_nan=False).encode()).hexdigest()}


def run(inputs,protocol):
    p=source.strict_json(protocol.read_bytes());require(p['id']==ID and p['script_sha256']==digest(__file__) and p['source_dependency_sha256']==SOURCE_SHA,'Protocol or implementation mismatch')
    audit,bars=load_input(inputs);events,counts=schedule(bars);attach_results(bars,events)
    event_rows=[]
    for name,a,b in ERAS:
        for cost in COSTS:event_rows.append({'signal_era':name,'cost':cost,**event_summary(events,a,b,cost)})
    first,end=account_window(audit);account_rows=[]
    # Causal schedule recalculated using only account window starts; event selection never uses costs.
    acc_events,_=schedule(bars,first,end)
    for label,cost in COSTS.items():
        for model in ('candidate','cash_only','btc_passive20','eth_passive20'):
            account_rows.append({'cost':label,**account(bars,acc_events,first,end,model,cost)})
    for a in account_rows:
        if a['model']=='candidate':
            bench={b['model']:b['total_net_return'] for b in account_rows if b['cost']==a['cost'] and b['model']!='candidate'}
            a['excess_returns_over_benchmarks']={k:a['total_net_return']-v for k,v in bench.items()}
            a['strictly_beats_cash_and_passives']=all(v>0 for v in a['excess_returns_over_benchmarks'].values())
    # Event receipt includes only UTC disposition and calculated return units, not raw price/volume or fills.
    clean=[{k:v for k,v in e.items() if not k.endswith('_epoch')} for e in events]
    require(len(event_rows)==12 and len(account_rows)==12,'Family incomplete')
    return {'id':ID,'reviewed_main':BASE,'protocol_sha256':digest(protocol),'script_sha256':digest(__file__),'input_pins':INPUT_PINS,'coverage':audit['full_utc_day_segments'],'source_missing_or_invalid':audit['paired_missing_or_invalid'],'source_scope':audit['scope'],'raw_redistributed':False,'event_decision_coverage':counts,'events':clean,'event_summaries':event_rows,'continuous_account_summaries':account_rows,'bootstrap':{'planned_comparisons':78,'comparison_denominator':MULTIPLICITY,'reps_each':REPS,'seed':SEED,'block_days':BLOCKS,'event_draws_actual':sum(v['draws'] for row in event_rows for bs in row['bounds'].values() for v in bs.values()),'account_draws_actual':sum(v['draws'] for row in account_rows if row['bounds_daily_geometric'] for v in row['bounds_daily_geometric'].values())},'financial_decision':'NO_GO','profitability_proved':False,'fresh_untouched_oos_verified':False,'verified_execution_costs':False,'verified_toobit_data':False,'prospective_paper_days':0,'live_trading':'DISABLED','authorized_capital_usd':0,'limitations':['Retrospective Coinbase USD spot, not DEX, Toobit, verified order flow or fills.','Same-time ETH and exactly 28-day-earlier BTC are paired descriptive comparisons, not randomly assigned counterfactuals.','Calendar block bootstrap under clustered and nonstationary observations is descriptive; repeated project searches preclude genuine independent inference.','Per-$20 trade outcomes assume no account risk/size evolution; separate account path carries permanent risk lock and includes cash.','Fixed future window censored rather than imputed; overlap slot reserved before checking future completeness; boundary attribution by decision time.','Intra-bar high-before-low is conservative envelope, not observed path, and stop does not guarantee max loss.','All commissions, spread, impact, rounding and settlement assumptions are unverified. No access to live markets, orders, funding or account.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--input-dir',type=Path,required=True);parser.add_argument('--protocol',type=Path,default=PROTOCOL);parser.add_argument('--out',type=Path,required=True);a=parser.parse_args()
    require(not a.out.exists(),'Require new output')
    data=run(a.input_dir,a.protocol)
    with a.out.open('x') as f:json.dump(data,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')

if __name__=='__main__':main()
