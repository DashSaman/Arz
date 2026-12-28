"""Frozen retrospective daily spot research. No network, orders, or wallet interfaces."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import random
from pathlib import Path
from statistics import median

DAY = 86400
CUTOFF = 1798416000
PROTOCOL = "abd8cb3a9095c2649a89c50056bb93ba41f86cc45c91706097d244fc65b75e3d"
COINBASE = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD"}
DEX = {
    "ETH": ("WETH", "0xd0b53d9277642d899df5c87a3966a349a798f224",
            "0x4200000000000000000000000000000000000006"),
    "BTC": ("cbBTC", "0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef",
            "0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf"),
}
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
RULES = ("market_guard", "breakout_guard", "breadth_guard")
COSTS = (("low", .001, .02), ("mid", .0025, .05), ("stress", .005, .1))
PERIODS = (("2022-01-01","2023-01-01"),("2023-01-01","2024-01-01"),
           ("2024-01-01","2025-01-01"),("2025-01-01","2026-01-01"),
           ("2026-01-01","2026-12-28"))

def canonical_json(obj):
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate JSON key {key}")
        result[key] = value
    return result

def load_json(text):
    return json.loads(text, object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def epoch(date):
    return int(dt.datetime.fromisoformat(date).replace(tzinfo=dt.timezone.utc).timestamp())

def iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")

def price(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError("nonpositive or invalid numeric field")
    return float(value)

def read_asset(root, label, name, pool=None, token=None):
    path = root / (name + ".jsonl")
    mp = root / (name + ".meta.json")
    meta = load_json(mp.read_text(encoding="utf-8"))
    rows = [load_json(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if meta["count"] != len(rows) or not rows:
        raise ValueError("source count mismatch")
    if meta["observed_at_ms"] < CUTOFF * 1000:
        raise ValueError("source retrieval predates cutoff")
    if pool is None:
        if (meta["provider"] != "api-exchange-coinbase-com" or meta["product_id"] != name
            or meta["granularity"] != DAY or meta["next_start"] is not None
            or not meta["source_url"].startswith(f"https://api.exchange.coinbase.com/products/{name}/candles?")):
            raise ValueError("wrong Coinbase source or incomplete pagination")
        tkey = "time"
    else:
        if (meta["provider"] != "geckoterminal-com" or meta["network"] != "base"
            or meta["pool_address"] != pool or meta["token"] != token or meta["currency"] != "token"
            or meta["timeframe"] != "day" or meta["aggregate"] != 1
            or meta["base"]["address"] != token or meta["quote"]["address"] != USDC
            or not meta["source_url"].startswith(f"https://api.geckoterminal.com/api/v2/networks/base/pools/{pool}/ohlcv/day?")):
            raise ValueError("wrong Base pool/asset/quote identity")
        tkey = "timestamp"
    bars, excluded = {}, 0
    seen = set()
    for r in rows:
        ts = r[tkey]
        if type(ts) is not int or ts % DAY or ts in seen or ts > CUTOFF:
            raise ValueError("unaligned, duplicated or future bar")
        seen.add(ts)
        if tkey == "time" and r["time_iso"] != iso(ts)+"T00:00:00Z":
            raise ValueError("timestamp ISO mismatch")
        if ts + DAY > CUTOFF:
            excluded += 1
            continue
        op, hi, lo, cl, vo = (price(r[k]) for k in ("open","high","low","close","volume"))
        if lo > min(op,cl) or hi < max(op,cl) or lo > hi:
            raise ValueError("invalid OHLC envelope")
        bars[ts] = (op,hi,lo,cl,vo)
    times = sorted(bars)
    if not times:
        raise ValueError("no completed rows")
    gaps = sum((b-a)//DAY-1 for a,b in zip(times,times[1:]))
    return bars, {"asset":label,"source_symbol":name,"source_url":meta["source_url"],
        "raw_rows":len(rows),"completed_bars":len(bars),"excluded_uncompleted":excluded,
        "first":iso(times[0]),"last":iso(times[-1]),"missing_interior_days":gaps,
        "normalized_jsonl_sha256":sha(path),"metadata_sha256":sha(mp),
        "connector_request_id":meta["connector_request_id"],
        "observed_at_ms":meta["observed_at_ms"],"upstream_request_count":meta.get("request_count"),
        "next_cursor":meta.get("next_start",meta.get("next_before_timestamp")),
        "expected_buckets":meta.get("expected_buckets")}

def contiguous(bars, start, end):
    return all(ts in bars for ts in range(start,end,DAY))

def choose(rule, held, history):
    if any(len(x)<200 for x in history.values()):
        raise ValueError("insufficient warmup")
    def sma(a,n): return sum(history[a][-n:])/n
    def positive(a): return history[a][-1]/history[a][-64]-1
    def top(eligible): return max(eligible,key=lambda a:(positive(a),a),default=None)
    def trend(a,n): return history[a][-1]>sma(a,n)
    if rule == "market_guard":
        if not trend("BTC",200): return None
        if held: return held if trend(held,200) else None
        return top([a for a in history if trend(a,200) and positive(a)>0])
    if rule == "breakout_guard":
        if held: return None if history[held][-1]<min(history[held][-21:-1]) else held
        return top([a for a in history if positive(a)>0 and history[a][-1]>max(history[a][-56:-1])])
    if rule == "breadth_guard":
        if sum(trend(a,100) for a in history)*3 < len(history)*2: return None
        if held: return held if trend(held,100) else None
        return top([a for a in history if trend(a,100) and positive(a)>0])
    if rule == "cash": return None
    if rule.startswith("buy_hold_"): return rule.removeprefix("buy_hold_")
    raise ValueError("unknown rule")

def bootstrap_bound(logs, block, seed, reps=10000):
    if len(logs)<block or not logs or reps<1:
        return None
    n=len(logs)
    q,r=divmod(n,block)
    doubled=logs+logs
    whole=[sum(doubled[i:i+block]) for i in range(n)]
    remainder=[sum(doubled[i:i+r]) for i in range(n)] if r else None
    rnd=random.Random(seed)
    means=[]
    for _ in range(reps):
        total=sum(rnd.choices(whole,k=q))
        if r: total+=rnd.choice(remainder)
        means.append(total/n)
    means.sort()
    # Predeclared 90 candidates * 2 block lengths; no post-hoc reduction for skipped rows.
    ix=max(0,math.ceil(.05/(90*2)*reps)-1)
    return math.expm1(means[ix])

def simulate(data, start, end, rule, fee, flat, seed, *, reps=10000, diagnostics=False):
    if not all(contiguous(rows,start-200*DAY,end) for rows in data.values()):
        raise ValueError("insufficient contiguous warmup/scoring period")
    history={a:[rows[t][3] for t in range(start-200*DAY,start,DAY)] for a,rows in data.items()}
    active=rule in RULES
    cash,units,held,basis=100.,0.,None,None
    pending=choose(rule,held,history)
    peak,dd,locked=100.,0.,False
    costs,turnover,cycles,wins,losses=0.,0.,0,0.,0.
    last_equity=100.; logs=[]; equity_trace=[]; fills=[]
    def marked(ts, idx):
        if held is None: return cash
        return cash+max(0.,units*data[held][ts][idx]*(1-fee)-flat)
    def risk(mark):
        nonlocal peak,dd,locked
        peak=max(peak,mark)
        dd=max(dd,1-mark/peak)
        if active and dd>=.08: locked=True
    for ts in range(start,end,DAY):
        # Evaluate observable open first. A newly triggered lock can cancel a pending buy,
        # but a new sell can only be scheduled at the close for the next day's open.
        risk(marked(ts,0))
        target=pending
        if locked and held is None: target=None
        if held is not None and target is None:
            op=data[held][ts][0]; gross=units*op; charge=gross*fee+flat; proceeds=gross-charge
            if proceeds>=0:
                pnl=proceeds-basis
                wins+=max(0.,pnl); losses+=max(0.,-pnl); cycles+=1
                cash+=proceeds;costs+=charge;turnover+=gross
                if diagnostics: fills.append({"date":iso(ts),"side":"SELL","asset":held,"proceeds":proceeds,"cost":charge,"pnl":pnl})
                held,units,basis=None,0.,None
        elif held is None and target is not None and not locked:
            budget=min(20.,cash*.2,cash)
            if budget>flat:
                op=data[target][ts][0];gross=(budget-flat)/(1+fee);charge=budget-gross
                units=gross/op; cash-=budget; held=target; basis=budget
                costs+=charge;turnover+=gross
                if diagnostics: fills.append({"date":iso(ts),"side":"BUY","asset":held,"debit":budget,"cost":charge})
        # A rule is not allowed to switch from one held asset directly into another.
        elif held is not None and target not in (None,held):
            raise ValueError("same-open rotation prohibited")
        risk(marked(ts,0))
        equity=marked(ts,3);risk(equity)
        if not math.isfinite(equity) or equity<=0: raise ValueError("invalid account equity")
        logs.append(math.log(equity/last_equity));last_equity=equity
        if diagnostics: equity_trace.append(equity)
        for a in history: history[a].append(data[a][ts][3])
        pending=None if locked else choose(rule,held,history)
    daily=math.expm1(sum(logs)/len(logs))
    pf=wins/losses if losses>0 else None  # infinity not encoded or treated as a pass
    b7=bootstrap_bound(logs,7,seed,reps) if active else None
    b30=bootstrap_bound(logs,30,seed+1,reps) if active else None
    out={"status":"COMPLETED","rule":rule,"days":len(logs),"ending_equity":last_equity,
         "account_net_return":last_equity/100-1,"geometric_daily_net":daily,
         "max_observed_open_close_drawdown":dd,"soft_lock_triggered":locked,"closed_cycles":cycles,
         "closed_cycle_profit_factor":pf,"realized_closed_pnl":wins-losses,"modeled_paid_cost":costs,
         "turnover":turnover,"end_open_asset":held,"end_open_units":units,"end_cash":cash,
         "adjusted_7day_lower":b7,"adjusted_30day_lower":b30,
         "all_numeric_pass":bool(active and cycles>=100 and pf is not None and pf>=1.5 and dd<=.10
            and daily>0 and b7 is not None and b30 is not None and b7>0 and b30>0)}
    if diagnostics: out.update(fills=fills,equity_trace=equity_trace)
    return out

def analyze(root, protocol, *, reps=10000):
    if sha(protocol)!=PROTOCOL: raise ValueError("frozen protocol hash mismatch")
    cex, dex, sources={}, {}, []
    for a,name in COINBASE.items():
        rows,rec=read_asset(root,a,name)
        cex[a]=rows;sources.append(rec)
    for a,(name,pool,token) in DEX.items():
        rows,rec=read_asset(root,a,name,pool,token)
        dex[a]=rows;sources.append(rec)
    attempts=[];count=0;paired={}
    for dataset_name, data in (("COINBASE_CEX_PRIMARY_PROXY",cex),("BASE_DEX_INDEXED_DAILY",dex)):
        times=sorted(set.intersection(*(set(x) for x in data.values())))
        paired[dataset_name]={"common_completed_days":len(times),"first":iso(times[0]),"last":iso(times[-1]),
            "missing_interior_days":sum((b-a)//DAY-1 for a,b in zip(times,times[1:])),
            "assets":sorted(data)}
        for s,e in PERIODS:
            start,end=epoch(s),epoch(e)
            available=all(contiguous(rows,start-200*DAY,end) for rows in data.values())
            for cost,fee,flat in COSTS:
                for rule in (*RULES,"cash",*("buy_hold_"+a for a in sorted(data))):
                    count+=1
                    keys={"dataset":dataset_name,"period_start":s,"period_end_exclusive":e,"rule":rule,"cost":cost,
                        "fee_fraction_assumption":fee,"flat_per_leg_assumption":flat,"is_candidate":rule in RULES}
                    if not available:
                        attempts.append({**keys,"status":"INSUFFICIENT_CONTIGUOUS_INPUT","all_numeric_pass":False})
                    else:
                        attempts.append({**keys,**simulate(data,start,end,rule,fee,flat,100000+count*17,reps=reps)})
    candidates=[x for x in attempts if x["is_candidate"]]
    done=[x for x in candidates if x["status"]=="COMPLETED"]
    return {"classification":"RETROSPECTIVE_CEX_PROXY_AND_SEPARATE_INDEXED_DEX_NOT_PROFITABILITY_PROOF",
        "frozen_protocol_sha256":PROTOCOL,"source_records":sources,"common_coverage":paired,
        "summary":{"candidate_attempts":len(candidates),"candidate_completed":len(done),
            "candidate_skipped":len(candidates)-len(done),"positive":sum(x["account_net_return"]>0 for x in done),
            "negative":sum(x["account_net_return"]<0 for x in done),"zero":sum(x["account_net_return"]==0 for x in done),
            "numerical_passes":sum(x["all_numeric_pass"] for x in done),
            "bootstrap_replicates":sum((x["adjusted_7day_lower"] is not None)+(x["adjusted_30day_lower"] is not None) for x in done)*reps,
            "benchmark_completed":sum(x["status"]=="COMPLETED" and not x["is_candidate"] for x in attempts),
            "qualified_prospective_days":0,"financial_decision":"NO_GO","live_trading":"DISABLED",
            "complete_execution_costs_verified":False,"fresh_untouched_oos":False},
        "attempts":attempts}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs",type=Path,required=True)
    parser.add_argument("--protocol",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    with args.output.open("x", encoding="utf-8") as file:
        file.write(canonical_json(analyze(args.inputs,args.protocol)))

if __name__=="__main__":
    main()
