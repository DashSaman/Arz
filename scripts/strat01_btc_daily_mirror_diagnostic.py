#!/usr/bin/env python3
"""Frozen, standalone local BTC/USD daily CEX mirror diagnostic; no orders.

Uses a particular externally provided mirror CSV and its manifest. This is not
STRAT-01, Base WETH/cbBTC execution, investment proof or certified untouched OOS.
Outputs aggregate-only JSON. No raw data may be bundled with publication.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
import random

FROZEN_PROTOCOL_SHA256 = '587896b45fea22d35277bbb82d398d57476f8b81901f5bdf8d966e217c9f4b88'
FROZEN_AVAILABILITY_ADDENDUM_SHA256 = '61ed74d420d86d10ab705b04f87aa4602781a97d4ff8bda4f42e167466abe39a'
INITIAL = 100.0
DAYS_YEAR = 365.2425
WARMUP = 100

@dataclass(frozen=True)
class Bar:
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_input(csv_file: Path, manifest_file: Path, protocol_file: Path):
    p_raw=protocol_file.read_bytes()
    if sha(p_raw)!=FROZEN_PROTOCOL_SHA256: raise ValueError('Frozen protocol integrity failed')
    protocol=json.loads(p_raw)
    m_raw=manifest_file.read_bytes();m=json.loads(m_raw)
    raw=csv_file.read_bytes()
    if sha(raw)!=m['csv_sha256'] or sha(raw)!=protocol['input_file_sha256']:
        raise ValueError('CSV SHA256 mismatch')
    if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=m['git_blob_sha1']:
        raise ValueError('Git blob mismatch')
    bars=[]; zero=0
    rows=csv.DictReader(io.StringIO(raw.decode('utf-8'),newline=''))
    if rows.fieldnames != ['date','open','high','low','close','volume','source']:
        raise ValueError('Unexpected CSV columns')
    for r in rows:
        if set(r)!=set(rows.fieldnames): raise ValueError('Unexpected CSV row')
        d=date.fromisoformat(r['date']);o,h,l,c,v=(float(r[k]) for k in ('open','high','low','close','volume'))
        if not all(map(math.isfinite,(o,h,l,c,v))) or min(o,h,l,c)<=0 or v<0 or h<max(o,l,c) or l>min(o,h,c):
            raise ValueError('Bad OHLCV')
        if bars and d!=bars[-1].date+timedelta(days=1): raise ValueError('Date gap, duplicate or out of order')
        if v==0: zero+=1
        bars.append(Bar(d,o,h,l,c,v))
    if len(bars)!=m['rows'] or bars[0].date.isoformat()!=m['first_date'] or bars[-1].date.isoformat()!=m['last_date'] or zero!=m['zero_volume_days']:
        raise ValueError('Manifest coverage mismatch')
    return bars,protocol,m,sha(m_raw)


def signal(bars: list[Bar], i: int, strategy: str) -> bool:
    """Only data ending strictly BEFORE the current open can set its target."""
    if strategy=='cash':return False
    if strategy=='hold20':return True
    if i<WARMUP: raise ValueError('Prior close warmup absent')
    if strategy=='sma20_gt_sma100':
        return math.fsum(x.close for x in bars[i-20:i])/20 > math.fsum(x.close for x in bars[i-100:i])/100
    if strategy=='return30_gt_0':
        return bars[i-1].close > bars[i-31].close
    raise ValueError('Unknown strategy')


def simulate(bars: list[Bar], lo: int, hi: int, strategy: str, mode: str,
             relative: float, fixed: float):
    """Window [lo, hi); open execution, predetermined last close liquidation."""
    if not WARMUP<=lo<hi<=len(bars): raise ValueError('Invalid bounds or warmup')
    if any(b.volume<=0 for b in bars[lo-WARMUP:hi]): raise ValueError('Zero-volume day in requested window/warmup')
    if any(bars[i].date!=bars[i-1].date+timedelta(days=1) for i in range(lo-WARMUP+1,hi)):
        raise ValueError('Noncontiguous window/warmup')
    if relative<0 or fixed<0 or mode not in ('entry_budget_capped_at_20_usd','uncapped_20pct_equity_theoretical'):
        raise ValueError('Invalid cost or sizing mode')
    cash=INITIAL; units=0.0; entry_spend=0.0; entry_count=0;exit_count=0
    fees=0.0; skipped_entries=0; pnl=[]; nav=[INITIAL]; daily_long=0
    def liquidate(price):
        nonlocal cash,units,entry_spend,fees,exit_count
        if units<=0:raise ValueError('No inventory to liquidate')
        value=units*price;fee=value*relative+fixed; proceeds=value-fee
        if proceeds<=0:raise ValueError('Exit proceeds not positive; infeasible model')
        cash+=proceeds;fees+=fee;exit_count+=1;pnl.append(proceeds-entry_spend)
        units=0.0;entry_spend=0.0
    for i in range(lo,hi):
        b=bars[i];want=signal(bars,i,strategy)
        if units and not want:liquidate(b.open)
        elif not units and want:
            budget=cash*0.2
            if mode=='entry_budget_capped_at_20_usd':budget=min(20.0,budget)
            if budget<=fixed:
                skipped_entries+=1
            else:
                value=(budget-fixed)/(1+relative);fee=value*relative+fixed
                spend=value+fee
                if not (0<spend<=cash and math.isclose(spend,budget,rel_tol=1e-12)):
                    raise ValueError('Entry accounting infeasible')
                cash-=spend;units=value/b.open;entry_spend=spend;fees+=fee;entry_count+=1
        if units>0:daily_long+=1
        if i==hi-1 and units:liquidate(b.close)
        equity=cash+units*b.close
        if cash<-1e-9 or equity<=0 or not math.isfinite(equity):raise ValueError('Negative or invalid account state')
        nav.append(equity)
    if units!=0 or entry_count!=exit_count or not math.isclose(math.fsum(pnl),nav[-1]-INITIAL,rel_tol=1e-10,abs_tol=1e-8):
        raise ValueError('Cycle accounting reconciliation failed')
    return {'nav':nav,'closed_cycle_pnl':pnl,'entry_count':entry_count,'exit_count':exit_count,
            'fees':fees,'skipped_entries_budget_below_fixed':skipped_entries,'days_with_inventory_intraday':daily_long}


def block_bootstrap(log_returns: list[float], block=30,reps=2000,seed=20261228):
    """Circular resampling of realized strategy return path, NOT strategy rerun."""
    n=len(log_returns)
    if n<block:return None
    twice=log_returns+log_returns
    prefix=[0.0]
    for x in twice: prefix.append(prefix[-1]+x)
    full,rem=divmod(n,block);rng=random.Random(seed); totals=[]
    for _ in range(reps):
        total=0.0
        for _ in range(full):
            j=rng.randrange(n);total+=prefix[j+block]-prefix[j]
        if rem:
            j=rng.randrange(n);total+=prefix[j+rem]-prefix[j]
        totals.append(total)
    totals.sort();lower=totals[int(math.floor(.05*(reps-1)))]
    return {'replications':reps,'block_days':block,'seed':seed,'window_to_block_ratio':n/block,
            'p05_cumulative_return':math.expm1(lower),'p05_geometric_daily_return':math.expm1(lower/n),
            'p05_annualized_geometric_return':math.expm1(lower*DAYS_YEAR/n),
            'short_window_less_than_4_blocks_warning':n<4*block}


def metrics(sim:dict, bootstrap=True):
    nav=sim['nav'];n=len(nav)-1; peak=nav[0];dd=0.0
    for x in nav:
        peak=max(peak,x);dd=max(dd,1-x/peak)
    log_returns=[math.log(b/a) for a,b in zip(nav,nav[1:])]
    total=math.fsum(log_returns)
    if not math.isclose(total,math.log(nav[-1]/nav[0]),rel_tol=1e-10,abs_tol=1e-12):raise ValueError('Geometric identity failed')
    result=sim['closed_cycle_pnl'];wins=sum(x>0 for x in result);losses=sum(x<0 for x in result)
    gp=math.fsum(x for x in result if x>0);gl=-math.fsum(x for x in result if x<0)
    return {'days':n,'initial_equity_usd':nav[0],'final_equity_usd':nav[-1],
            'net_return':math.expm1(total),'geometric_daily_return':math.expm1(total/n),
            'annualized_geometric_return':math.expm1(total*DAYS_YEAR/n),
            'max_drawdown_daily_closes_incl_initial':dd,'completed_cycles':len(result),
            'winning_cycles':wins,'losing_cycles':losses,'flat_cycles':len(result)-wins-losses,
            'gross_positive_net_cycle_pnl_usd':gp,'gross_negative_net_cycle_pnl_usd':gl,
            'profit_factor_net_cycles':gp/gl if gl>0 else None,
            'profit_factor_null_reason':None if gl>0 else ('NO_CYCLES' if not result else 'NO_LOSSES'),
            'execution_count':sim['entry_count']+sim['exit_count'],'fees_usd':sim['fees'],
            'skipped_entries_budget_below_fixed':sim['skipped_entries_budget_below_fixed'],
            'days_with_inventory_intraday':sim['days_with_inventory_intraday'],
            'moving_block_bootstrap_exploratory':block_bootstrap(log_returns) if bootstrap else None}


def longest_positive_volume_run(bars:list[Bar]):
    spans=[];start=None;previous=None
    for b in bars:
        if b.volume>0:
            if start is None or b.date!=previous+timedelta(days=1):
                if start is not None: spans.append((start,previous))
                start=b.date
            previous=b.date
        elif start is not None:
            spans.append((start,previous));start=previous=None
    if start is not None:spans.append((start,previous))
    if not spans:raise ValueError('No positive-volume source segment')
    return min(spans,key=lambda t:(-(t[1]-t[0]).days,t[0]))


def diagnostic(csv_file:Path, manifest_file:Path,protocol_file:Path,addendum_file:Path):
    bars,p,m,msha=read_input(csv_file,manifest_file,protocol_file)
    dates={b.date.isoformat():i for i,b in enumerate(bars)}
    dates[(bars[-1].date+timedelta(days=1)).isoformat()]=len(bars)
    a_raw=addendum_file.read_bytes()
    if sha(a_raw)!=FROZEN_AVAILABILITY_ADDENDUM_SHA256:raise ValueError('Frozen availability addendum integrity failed')
    a=json.loads(a_raw);first,last=longest_positive_volume_run(bars)
    if first.isoformat()!=a['selected_positive_volume_run_start'] or last.isoformat()!=a['selected_positive_volume_run_end_inclusive'] or (last-first).days+1!=a['selected_positive_volume_run_days']:
        raise ValueError('Pinned availability-only run did not reproduce')
    if (first+timedelta(days=WARMUP)).isoformat()!=a['additional_windows_end_exclusive'][0][1] or (last+timedelta(days=1)).isoformat()!=a['additional_windows_end_exclusive'][0][2]:
        raise ValueError('Pinned availability-only window did not reproduce')
    windows=p['windows_end_exclusive']+a['additional_windows_end_exclusive']
    rows=[]
    for label,start,end in windows:
        lo,hi=dates[start],dates[end]
        zero_days=[b.date.isoformat() for b in bars[lo-WARMUP:hi] if b.volume<=0]
        for strategy in p['strategies']:
            for mode in p['position_modes']:
                for cost,params in p['costs_each_side'].items():
                    key={'window':label,'start_inclusive':start,'end_exclusive':end,'strategy':strategy,
                        'sizing':mode,'cost_scenario':cost,'days':hi-lo}
                    if zero_days:
                        if label not in ('all_2015_to_2026_12_27','2015_to_2023'):
                            raise ValueError('Additional supposedly positive-volume window failed')
                        rows.append({**key,'status':'BLOCKED_BY_FROZEN_INPUT_INTEGRITY_ZERO_VOLUME',
                                     'zero_volume_dates_window_or_warmup':zero_days,'performance_computed':False})
                    else:
                        sim=simulate(bars,lo,hi,strategy,mode,params['proportional'],params['fixed_usd'])
                        rows.append({**key,'status':'MODEL_DIAGNOSTIC_ONLY','performance_computed':True,**metrics(sim)})
    if not (len(rows)==96 and sum(r['performance_computed'] for r in rows)==64 and all(r['days']==64 for r in rows if r['window']=='newer_64_dates')):
        raise ValueError('Frozen scenario/coverage cardinality mismatch')
    return {'status':'CEX_PROXY_DIAGNOSTIC_NO_PROFITABILITY_PROOF','financial_decision':'NO-GO','live_trading':'DISABLED',
        'protocol_sha256':FROZEN_PROTOCOL_SHA256,'source_manifest_sha256':msha,'source_manifest':m,
        'costs_each_side':p['costs_each_side'],'cost_policy_source':p['cost_policy_source'],
        'protocol_windows_end_exclusive':p['windows_end_exclusive'],'availability_addendum_sha256':FROZEN_AVAILABILITY_ADDENDUM_SHA256,
        'availability_addendum':a,'sizing_semantics':p['entry_budget_rule'],
        'signal_semantics':p['signal_rule'],'terminal_liquidation':p['liquidation_rule'],
        'bootstrap_limitation':p['bootstrap'],'oos_independently_certified':False,
        'provider_primary_payload_verified':False,'actual_execution_or_net_wallet_pnl_verified':False,
        'alternate_source_proxy_not_base_dex':True,'newer_dates_not_unseen_untouched_guarantee':True,
        'all_fixed_rows_no_selection_or_tuning':rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--protocol',type=Path,required=True)
    p.add_argument('--availability-addendum',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    inputs={x.resolve() for x in (args.csv,args.manifest,args.protocol,args.availability_addendum)}
    if args.output.resolve() in inputs or args.output.exists(): p.error('--output must be a new file, distinct from inputs')
    r=diagnostic(args.csv,args.manifest,args.protocol,args.availability_addendum)
    with args.output.open('x',encoding='utf-8') as f:
        f.write(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+'\n')
if __name__=='__main__':main()
