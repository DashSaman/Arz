#!/usr/bin/env python3
"""Frozen retrospective cross-asset idiosyncratic shock study. Offline only."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import random
import statistics
from urllib.parse import parse_qs, urlsplit

UTC = timezone.utc
DAY, STEP = 86400, 21600
ASSETS = ("BTC-USD", "ETH-USD")
CANDIDATES = ("peer_shock_recovery", "turnover_shock_recovery")
BENCHMARKS = ("cash_only", "btc_passive20", "eth_passive20", "btc_stop20", "eth_stop20")
MODELS = CANDIDATES + BENCHMARKS
COSTS = {"fee_floor_sensitivity": (.001, 0.), "mid_assumed": (.0025, .02), "heavy_assumed": (.005, .05)}
PERIODS = (
    ("development-era-diagnostic-2018-20", "2018-01-01", "2021-01-01"),
    ("earlier-fixed-holdout-2021-23", "2021-01-01", "2024-01-01"),
    ("later-fixed-holdout-2024-26", "2024-01-01", "2026-12-28"),
)
INITIAL, CAP, FRACTION, RESERVE, MIN_GROSS = 100., 20., .2, 10., 5.
WARMUP_DAYS, MIN_DAYS = 35, 120
SOFT_DD, HARD_DD = .08, .10
BLOCKS, REPS, SEED, MULTIPLICITY = (7, 30), 20_000, 20261228, 36
PROTOCOL_SHA = "0642a7bad2e8a46fec4b517a643d64c218aa3e5bbe6360ca4458f56dd71c7a37"
PROTOCOL = Path(__file__).resolve().parents[1] / "research/strat01/2026-12-28-primary-six-hour-shock-protocol.json"
BASELINE = "b7630d0b9053427a1bfed0f1b9956871a1daca79"
CSV_FIELDS = ["time", "open", "high", "low", "close", "volume"]
SOURCE_PINS = {
    "BTC-USD": ("4c01bfad35b06b8a27b78b537fd1182a1ed749a48e0339449672ad67f496c299",
                "faccdb1c17db12457f8171c10c82ab2b002c6286c52a77d8bc5fb06cd8ce3bdf"),
    "ETH-USD": ("a8bdee79d86333f67ff7d054264f5cc8ec0ed0936d0e4efb529785e50481ab0d",
                "852e3ad10a7a31002fa7888f9b4b301a5e4230c2131c2f09cb086506aafd3e25"),
}


def epoch(s):
    if type(s) is int:
        return s
    if type(s) is not str:
        raise ValueError("UTC time must be text or integer")
    if s.endswith("+00:00"):
        s = s[:-6] + "Z"
    if s.endswith(".000Z"):
        s = s[:-5] + "Z"
    formats = ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d")
    for fmt in formats:
        try:
            return int(datetime.strptime(s, fmt).replace(tzinfo=UTC).timestamp())
        except ValueError:
            pass
    raise ValueError("Invalid UTC timestamp")


def iso(t):
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


FIRST, END = epoch("2018-01-01"), epoch("2026-12-28")


def req(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(xs):
        out = {}
        for k, v in xs:
            req(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)


def canonical(obj):
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


@dataclass(frozen=True)
class Bar:
    ts: int
    op: float
    hi: float
    lo: float
    cl: float
    vol: float


def numeric(x, lo=1e-12):
    try:
        v = float(x)
    except (ValueError, TypeError, OverflowError) as e:
        raise ValueError("invalid numeric field") from e
    req(math.isfinite(v) and lo <= v <= 1e15, "nonfinite or out-of-domain numeric field")
    return v


def safe_hash(x):
    return type(x) is str and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def source_page_ok(p, asset):
    req(type(p) is dict, "malformed page receipt")
    req(p.get("product_id") == asset and p.get("granularity") == STEP, "wrong receipt identity")
    req(p.get("provider") == "Coinbase Exchange via authorized data connector"
        and p.get("data_scope") == "HISTORICAL_COINBASE_USD_SPOT_NOT_TOOBIT_NO_EXECUTION", "wrong documented provider/scope")
    u = urlsplit(p.get("source_url", ""))
    req(u.scheme == "https" and u.netloc == "api.exchange.coinbase.com"
        and u.path == f"/products/{asset}/candles" and not u.fragment, "wrong source URL")
    req(safe_hash(p.get("normalized_csv_sha256")), "unbound normalized page hash")
    req(type(p.get("provider_reported_observed_at_ms")) is int and p["provider_reported_observed_at_ms"] >= END * 1000,
        "source observation before requested data cutoff")
    req(p.get("connector_reported_http_status") in (None,200) and
        p.get("provider_reported_next_start") is None, "incomplete or unsuccessful source page receipt")
    req(type(p.get("expected_buckets")) is int and type(p.get("emitted_rows")) is int,
        "bad page counts")
    s = epoch(p["requested_start"])
    e = epoch(p["requested_end_inclusive"])
    req(s % STEP == 0 and e % STEP == 0 and FIRST <= s <= e < END, "bad page bounds")
    req(epoch(p["provider_reported_start"]) == s and epoch(p["provider_reported_end"]) == e,
        "provider page range differs")
    query=parse_qs(u.query,strict_parsing=True)
    req(set(query)=={"granularity","start","end"} and query["granularity"]==[str(STEP)]
        and len(query["start"])==len(query["end"])==1 and epoch(query["start"][0])==s
        and s<=epoch(query["end"][0])<=e,"wrong public source URL range")
    req(p["expected_buckets"] == (e-s)//STEP+1 and 0 <= p["emitted_rows"] <= p["expected_buckets"],
        "bad page count relation")
    return s,e,p["emitted_rows"]


def load_asset(root, asset):
    path = root / (asset + ".csv")
    meta_path = root / (asset + ".meta.json")
    raw = path.read_bytes()
    mb = meta_path.read_bytes()
    req((sha(raw),sha(mb))==SOURCE_PINS[asset],"combined source or metadata differs from frozen authorized input")
    m = strict_json(mb)
    req(type(m) is dict and m.get("product_id") == asset and m.get("granularity") == STEP
        and m.get("source_class")=="PRIMARY_COINBASE_USD_SPOT_HISTORICAL_ONLY",
        "wrong combined market identity")
    req(m.get("csv_sha256") == sha(raw), "normalized combined SHA mismatch")
    req(epoch(m["requested_start"]) == FIRST and epoch(m["requested_end"]) == END-STEP,
        "wrong requested combined range")
    req(type(m["expected_buckets"]) is int and m["expected_buckets"] == (END-FIRST)//STEP,
        "wrong combined expected count")
    req(type(m["pages"]) is list and bool(m["pages"]), "missing page receipts")
    pages = [source_page_ok(p, asset) for p in m["pages"]]
    page_bytes=[]
    for i,receipt in enumerate(m["pages"],1):
        req(type(receipt.get("page")) is int and receipt["page"]==i,"page order mismatch")
        pp=root/"pages"/f"{asset}.{i}.csv"
        pm=pp.with_suffix(".csv.meta.json")
        pb=pp.read_bytes()
        req(sha(pb)==receipt["normalized_csv_sha256"] and strict_json(pm.read_bytes())==receipt,
            "normalized page bytes or metadata mismatch")
        page_bytes.append(pb)
    req(raw==(",".join(CSV_FIELDS)+"\n").encode()+b"".join(page_bytes),
        "combined export is not exact concatenation of hashed pages")
    req(pages[0][0] == FIRST and pages[-1][1] == END-STEP and
        all(a[1] + STEP == b[0] for a,b in zip(pages,pages[1:])), "receipt pages not exact contiguous range")
    r = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
    req(r.fieldnames == CSV_FIELDS, "CSV schema mismatch")
    bars, zeros = {}, []
    prev = None
    n = 0
    per_page = [0]*len(pages)
    page_idx = 0
    seen = set()
    for row in r:
        req(set(row) == set(CSV_FIELDS) and all(type(v) is str and v != "" for v in row.values()),
            "malformed CSV record")
        ts_str = row["time"]
        req(ts_str.isascii() and ts_str.isdigit() and len(ts_str)==10, "bad Unix seconds")
        ts = int(ts_str)
        req(FIRST <= ts < END and ts % STEP == 0 and (prev is None or ts > prev),
            "unaligned/future/duplicated/out-of-order row")
        prev = ts
        n += 1
        seen.add(ts)
        while ts > pages[page_idx][1]:
            page_idx += 1
        req(pages[page_idx][0] <= ts, "row outside receipt page")
        per_page[page_idx] += 1
        op, hi, lo, cl, vo = (numeric(row[k], 0 if k=="volume" else 1e-12) for k in CSV_FIELDS[1:])
        req(lo <= min(op,cl) <= max(op,cl) <= hi, "invalid OHLC envelope")
        if vo == 0:
            zeros.append(ts)
            continue
        bars[ts] = Bar(ts,op,hi,lo,cl,vo)
    req(n>0 and type(m["emitted_rows"]) is int and n == m["emitted_rows"] == sum(x[2] for x in pages),
        "emitted row count mismatch")
    req(per_page == [x[2] for x in pages], "emitted rows do not match page intervals")
    missing = [ts for ts in range(FIRST,END,STEP) if ts not in seen]
    req([epoch(t) for t in m["missing_bucket_opens_utc"]]==missing and
        [epoch(t) for t in m["zero_volume_bucket_opens_utc"]]==zeros,"coverage receipt mismatch")
    return bars, {
        "product":asset, "combined_csv_sha256":sha(raw), "combined_metadata_sha256":sha(mb),
        "expected_rows":m["expected_buckets"], "emitted_rows":n, "usable_rows":len(bars),
        "missing_source_timestamps_utc":[iso(t) for t in missing],
        "excluded_zero_volume_timestamps_utc":[iso(t) for t in zeros],
        "page_receipt_count":len(pages), "page_receipts":m["pages"],
    }


def complete_days(data):
    req(set(data) == set(ASSETS), "requires exact two markets")
    return {d for d in range(FIRST,END,DAY)
            if all(t in data[a] for a in ASSETS for t in range(d,d+DAY,STEP))}


def window(name,start,end,days):
    req(start % DAY == end % DAY == 0 and FIRST <= start < end <= END, "bad era")
    candidates = []
    eligible = []
    missing, warmup_unavailable = [], []
    for d in range(start,end,DAY):
        if d not in days:
            missing.append(d)
            continue
        if not all(d-i*DAY in days for i in range(1,WARMUP_DAYS+1)):
            warmup_unavailable.append(d)
            continue
        eligible.append(d)
    for d in eligible:
        if candidates and candidates[-1][1] == d:
            candidates[-1] = (candidates[-1][0],d+DAY)
        else:
            candidates.append((d,d+DAY))
    best = min(candidates,key=lambda x:(-(x[1]-x[0]),x[0]),default=None)
    score = best if best and best[1]-best[0]>=MIN_DAYS*DAY else None
    return {
        "id":name,"era_start":iso(start),"era_end_exclusive":iso(end),
        "era_days":(end-start)//DAY,"incomplete_days_utc":[iso(t) for t in missing],
        "warmup_unavailable_complete_days_utc":[iso(t) for t in warmup_unavailable],
        "eligible_fragments":[{"start_utc":iso(s),"end_utc_exclusive":iso(e),"days":(e-s)//DAY} for s,e in candidates],
        "selected_start_utc":iso(score[0]) if score else None,
        "selected_end_exclusive_utc":iso(score[1]) if score else None,
        "scored_days":(score[1]-score[0])//DAY if score else 0,
        "selected_coverage_rule":"longest by timestamp only; earliest tie; at least 120 scoring days",
    }


def pair_returns(data, asset, boundary):
    peer = next(x for x in ASSETS if x != asset)
    a, b = data[asset],data[peer]
    now, prev = boundary-STEP,boundary-DAY-STEP
    ra = math.log(a[now].cl/a[prev].cl)
    rb = math.log(b[now].cl/b[prev].cl)
    return ra,rb,ra-rb


def log_ratio(data, asset, boundary):
    peer = next(x for x in ASSETS if x != asset)
    return math.log(data[asset][boundary-STEP].cl/data[peer][boundary-STEP].cl)


def turnover(data,asset,boundary):
    return sum(data[asset][t].cl*data[asset][t].vol       # approximate not trade-level exact
               for t in range(boundary-DAY,boundary,STEP))


def candidate_signal(model,data,boundary):
    req(model in CANDIDATES and boundary%DAY==0,"bad candidate boundary")
    options=[]
    for asset in ASSETS:
        ra,rb,d = pair_returns(data,asset,boundary)
        hist=[pair_returns(data,asset,boundary-i*DAY)[2] for i in range(1,31)]
        stdev=statistics.pstdev(hist)
        if stdev<=0 or d>-0.03 or d>statistics.mean(hist)-2*stdev:
            continue
        if data[asset][boundary-STEP].cl <= data[asset][boundary-2*STEP].cl:
            continue
        if model==CANDIDATES[0]:
            eligible=rb>=0
        else:
            med=statistics.median(turnover(data,asset,boundary-i*DAY) for i in range(1,31))
            eligible=turnover(data,asset,boundary)>=1.5*med and (ra+rb)/2>=-0.01
        if not eligible:
            continue
        ratio=log_ratio(data,asset,boundary)
        target=(log_ratio(data,asset,boundary-DAY)+ratio)/2
        options.append((d,ASSETS.index(asset),asset,ratio,target))
    if not options:
        return None
    _,_,asset,ratio,target=min(options)
    return asset,ratio,target


@dataclass(frozen=True)
class Pending:
    side: str
    asset: str
    signal: int
    due: int
    ratio: float | None = None
    target: float | None = None


def block_bounds(logs,block,reps=REPS):
    req(block in BLOCKS and type(reps) is int and reps>0,"invalid bootstrap")
    n=len(logs)
    if n<4*block:
        return None,None,0
    req(all(math.isfinite(x) for x in logs),"bad log return")
    q,rem=divmod(n,block)
    wrapped=logs+logs[:block-1]
    full=[sum(wrapped[i:i+block]) for i in range(n)]
    tail=[sum(wrapped[i:i+rem]) for i in range(n)] if rem else None
    rnd=random.Random(SEED)
    values=[]
    for _ in range(reps):
        z=sum(rnd.choices(full,k=q))+(rnd.choice(tail) if tail is not None else 0)
        values.append(z/n)
    values.sort()
    def lo(alpha):
        return math.expm1(values[max(0,math.floor(alpha*(reps+1))-1)])
    return lo(.05),lo(.05/MULTIPLICITY),reps


def replay(model,cost,data,start,end,bootstrap=True):
    req(model in MODELS and cost in COSTS and start%DAY==0 and end%DAY==0 and start<end,"bad replay")
    # Explicitly require all complete scoring/warmup bars even if a rule holds cash.
    req(all(t in data[a] for a in ASSETS for t in range(start-WARMUP_DAYS*DAY,end,STEP)),
        "not contiguous warmup+scoring")
    rel,fixed=COSTS[cost]
    cash=INITIAL
    held=None
    units=0.
    entry_debit=0.
    entry_time=None
    anchor=target=None
    last_exit=None
    pending=None
    lock=False
    lock_time=None
    peak=INITIAL
    dd_bound=0.
    dd_open_close=0.
    peak_open_close=INITIAL
    cycles=[]
    buys=sells=held_bars=0
    total_cost=total_turnover=0.
    maximum_debit=0.
    minimum_skip=risk_veto=infeasible=0
    buy_signals=sell_signals=0
    attempts=[]
    marked_daily=[INITIAL]
    use_lock=model in CANDIDATES or model.endswith("stop20")

    def equity(price=None):
        if held is None:
            return cash
        gross=units*price
        return cash+max(0.,gross*(1-rel)-fixed)

    def lock_at(when):
        nonlocal lock,lock_time,pending,risk_veto
        if not use_lock or lock or dd_bound<SOFT_DD:
            return
        lock=True
        lock_time=when
        if pending and pending.side=="BUY":
            pending=None
            risk_veto+=1
        if held is not None and pending is None:
            pending=Pending("SELL",held,when,when+STEP)

    def observe_oc(val):
        nonlocal peak,dd_bound,peak_open_close,dd_open_close
        req(math.isfinite(val) and val>0,"invalid marked account equity")
        peak=max(peak,val)
        dd_bound=max(dd_bound,1-val/peak)
        peak_open_close=max(peak_open_close,val)
        dd_open_close=max(dd_open_close,1-val/peak_open_close)

    def before_bar_risk(t):
        nonlocal pending
        val=equity(data[held][t].op) if held else equity()
        observe_oc(val)
        lock_at(t)
        if use_lock and lock and held and pending is None:
            pending=Pending("SELL",held,t,t+STEP)

    for t in range(start,end,STEP):
        before_bar_risk(t)
        if pending and pending.due<t:
            raise ValueError("missed pending instruction")
        if pending and pending.due==t:
            order=pending
            pending=None
            req(t>order.signal and t==order.due and order.due-order.signal==STEP,"noncausal fill")
            if order.side=="BUY":
                if lock:
                    risk_veto+=1
                else:
                    req(held is None and units==0,"no overlapping position")
                    debit=min(CAP,FRACTION*cash,max(0.,cash-RESERVE))
                    gross=(debit-fixed)/(1+rel)
                    if gross<MIN_GROSS:
                        minimum_skip+=1
                    else:
                        px=data[order.asset][t].op
                        units=gross/px
                        cash-=debit
                        held=order.asset
                        entry_debit=debit
                        entry_time=t
                        anchor,target=order.ratio,order.target
                        buys+=1
                        total_cost+=debit-gross
                        total_turnover+=gross
                        maximum_debit=max(maximum_debit,debit)
                        attempts.append(("BUY",order.signal,t,held,debit))
                        req(cash>=RESERVE-1e-9 and debit<=CAP+1e-9 and units>0,"account cap")
            elif order.side=="SELL":
                req(held==order.asset and units>0,"sell without corresponding spot inventory")
                gross=units*data[held][t].op
                charge=gross*rel+fixed
                proceeds=gross-charge
                if proceeds<=0:
                    infeasible+=1
                else:
                    cycles.append(proceeds-entry_debit)
                    cash+=proceeds
                    total_turnover+=gross
                    total_cost+=charge
                    sells+=1
                    attempts.append(("SELL",order.signal,t,held,proceeds))
                    held=None
                    units=0.
                    entry_debit=0.
                    entry_time=None
                    anchor=target=None
                    last_exit=t
            else:
                raise ValueError("invalid action")
        # Mark immediately after the fill using known opening price; may trigger lock.
        before_bar_risk(t)
        if t%DAY==0 and pending is None and not lock:
            due=t+STEP
            if model in CANDIDATES:
                if held:
                    ratio=log_ratio(data,held,t)
                    if ratio>=target or ratio<=anchor-.03 or due-entry_time>=4*DAY:
                        pending=Pending("SELL",held,t,due)
                        sell_signals+=1
                elif last_exit is None or due-last_exit>=2*DAY:
                    signal=candidate_signal(model,data,t)
                    if signal:
                        asset,anchor_log,target_log=signal
                        pending=Pending("BUY",asset,t,due,anchor_log,target_log)
                        buy_signals+=1
            elif model!="cash_only" and t==start:
                asset=ASSETS[0 if model.startswith("btc") else 1]
                pending=Pending("BUY",asset,t,due)
                buy_signals+=1
        # Whole interval held only after opening fill. Potential adverse intrabar envelope
        # is evaluated on completion: it can never trigger a retroactive sell.
        if held:
            b=data[held][t]
            held_bars+=1
            hi,lo,cl=equity(b.hi),equity(b.lo),equity(b.cl)
            peak=max(peak,hi)
            dd_bound=max(dd_bound,1-lo/peak)
        else:
            cl=equity()
        observe_oc(cl)
        lock_at(t+STEP)
        if (t+STEP)%DAY==0:
            marked_daily.append(cl)
    req(len(marked_daily)==(end-start)//DAY+1,"missing daily marks")
    req(buys-sells==int(held is not None) and len(cycles)==sells,"position/cycle mismatch")
    final=marked_daily[-1]
    # Daily marks are modeled liquidation value, not realized holdings.
    logs=[math.log(b/a) for a,b in zip(marked_daily,marked_daily[1:])]
    req(math.isclose(sum(logs),math.log(final/INITIAL),rel_tol=1e-9,abs_tol=1e-12),"daily reconciliation")
    req(math.isclose(cash,INITIAL+sum(cycles)-entry_debit,rel_tol=1e-9,abs_tol=1e-9),
        "cash/cycles reconciliation")
    gain=sum(max(0,x) for x in cycles)
    loss=sum(-min(0,x) for x in cycles)
    pf=gain/loss if loss else None
    intervals={}
    actual=0
    if bootstrap and model in CANDIDATES:
        for block in BLOCKS:
            nominal,adjusted,n=block_bounds(logs,block)
            intervals[str(block)]={"nominal":nominal,"adjusted":adjusted,"replications":n}
            actual+=n
    annual=[]
    i=0
    while i<len(logs):
        year=datetime.fromtimestamp(start+i*DAY,UTC).year
        j=i+1
        while j<len(logs) and datetime.fromtimestamp(start+j*DAY,UTC).year==year:
            j+=1
        annual.append({"year":year,"start":iso(start+i*DAY),"end_exclusive":iso(start+j*DAY),
                       "days":j-i,"total_geometric":marked_daily[j]/marked_daily[i]-1})
        i=j
    # Hash derived transaction/mark traces, never publish granular prices or vendor OHLC.
    marks_digest=sha(canonical(marked_daily).encode())
    action_digest=sha(canonical(attempts).encode())
    if not math.isclose(math.prod(1+x["total_geometric"] for x in annual), final/INITIAL,rel_tol=1e-9):
        raise ValueError("annual path mismatch")
    return {
        "start":iso(start),"end_exclusive":iso(end),"days":len(logs),"status":"SCORED",
        "ending_equity_after_modeled_liquidation_cost":final,"cash":cash,
        "ending_inventory_asset":held,"ending_inventory_units":units if held else 0.,
        "ending_inventory_acquisition_debit":entry_debit,
        "net_total_account_return":final/INITIAL-1,"net_geometric_daily_return":math.expm1(sum(logs)/len(logs)),
        "conservative_possible_intrabar_drawdown_bound":dd_bound,
        "open_close_drawdown":dd_open_close,"soft_lock":lock,
        "lock_timestamp":iso(lock_time) if lock_time is not None else None,
        "buys":buys,"closed_cycles":sells,"wins":sum(x>0 for x in cycles),"losses":sum(x<0 for x in cycles),
        "zero_cycles":sum(x==0 for x in cycles),"closed_cycle_gross_gain":gain,"closed_cycle_gross_loss":loss,
        "profit_factor":pf,"largest_positive_cycle_share_of_gross_winning_pnl":max([0.]+cycles)/gain if gain else None,
        "closed_cycle_net_total":sum(cycles),"recorded_modeled_paid_cost":total_cost,
        "turnover_gross":total_turnover,"maximum_all_in_buy_debit":maximum_debit,
        "exposure_fraction":held_bars/((end-start)//STEP),
        "minimum_gross_skips":minimum_skip,"risk_vetoed_entries":risk_veto,"infeasible_sell_attempts":infeasible,
        "daily_buy_signals":buy_signals,"daily_sell_signals":sell_signals,
        "unfilled_terminal_instruction":None if pending is None else {"side":pending.side,"asset":pending.asset,"signal":iso(pending.signal),"due":iso(pending.due)},
        "daily_mark_sha256":marks_digest,"modeled_action_trace_sha256":action_digest,
        "annual_continuous_segments":annual,"daily_block_lower_bounds":intervals,"actual_bootstrap_draws":actual,
    }


def numeric_pass(row,matched):
    bh=[matched[x]["ending_equity_after_modeled_liquidation_cost"] for x in ("cash_only","btc_passive20","eth_passive20")]
    bs=row["daily_block_lower_bounds"]
    gate={
        "positive_geometric_daily":row["net_geometric_daily_return"]>0,
        "closed_cycles_at_least_100":row["closed_cycles"]>=100,
        "profit_factor_at_least_1_5":row["profit_factor"] is not None and row["profit_factor"]>=1.5,
        "possible_intrabar_drawdown_bound_at_most_10pct":row["conservative_possible_intrabar_drawdown_bound"]<=HARD_DD,
        "both_adjusted_block_bounds_positive":all(bs.get(str(k),{}).get("adjusted") is not None and bs[str(k)]["adjusted"]>0 for k in BLOCKS),
        "strict_excess_over_cash_and_both_capped_passives":row["ending_equity_after_modeled_liquidation_cost"]>max(bh),
    }
    return gate,all(gate.values())


def run(root):
    req(sha(PROTOCOL.read_bytes())==PROTOCOL_SHA,"frozen protocol bytes mismatch")
    data,receipts={},[]
    for asset in ASSETS:
        data[asset],receipt=load_asset(root,asset)
        receipts.append(receipt)
    days=complete_days(data)
    windows=[window(name,epoch(start),epoch(end),days) for name,start,end in PERIODS]
    rows=[]
    for w in windows:
        for cost in COSTS:
            group=[]
            for model in MODELS:
                base={"window":w["id"],"cost":cost,"model":model,"category":"candidate" if model in CANDIDATES else "benchmark"}
                if not w["scored_days"]:
                    group.append({**base,"status":"INSUFFICIENT_COMPLETE_DATA","numeric_pass":False})
                    continue
                r=replay(model,cost,data,epoch(w["selected_start_utc"]),epoch(w["selected_end_exclusive_utc"]))
                group.append({**base,**r})
            completed={x["model"]:x for x in group if x["status"]=="SCORED"}
            for r in group:
                if r["category"]=="candidate" and r["status"]=="SCORED":
                    r["numerical_diagnostics"],r["numeric_pass"]=numeric_pass(r,completed)
                    r["excess_over_cash"] = r["net_total_account_return"] - completed["cash_only"]["net_total_account_return"]
                    r["excess_over_btc_passive20"] = r["net_total_account_return"] - completed["btc_passive20"]["net_total_account_return"]
                    r["excess_over_eth_passive20"] = r["net_total_account_return"] - completed["eth_passive20"]["net_total_account_return"]
            rows+=group
    req(len(rows)==63 and len({(r["window"],r["model"],r["cost"]) for r in rows})==63,"row count error")
    scored=[r for r in rows if r["status"]=="SCORED"]
    cand=[r for r in scored if r["category"]=="candidate"]
    stress=[r for r in cand if r["cost"]=="heavy_assumed"]
    joint={m:all(r.get("numeric_pass") is True for r in rows if r["model"]==m) for m in CANDIDATES}
    return {
        "schema_version":1,"id":"ARZ-PRIMARY-SIX-HOUR-CROSS-ASSET-SHOCK-20261228-V1","baseline_main":BASELINE,
        "protocol_sha256":PROTOCOL_SHA,"script_sha256":sha(Path(__file__).read_bytes()),
        "source_class":"CEX_PRIMARY_USD_SPOT_PROXY_NOT_TOOBIT_NOT_BASE_DEX",
        "source_receipts":receipts,"expected_days":(END-FIRST)//DAY,"complete_paired_days":len(days),
        "complete_paired_bars":len(set(data[ASSETS[0]])&set(data[ASSETS[1]])),
        "windows":windows,"rows":rows,
        "summary":{"planned_rows":len(rows),"scored_rows":len(scored),"skipped_rows":len(rows)-len(scored),
                   "planned_candidate_rows":18,"scored_candidates":len(cand),
                   "positive_candidates":sum(r["net_total_account_return"]>0 for r in cand),
                   "negative_candidates":sum(r["net_total_account_return"]<0 for r in cand),
                   "zero_candidates":sum(r["net_total_account_return"]==0 for r in cand),
                   "heavy_positive":sum(r["net_total_account_return"]>0 for r in stress),
                   "heavy_negative":sum(r["net_total_account_return"]<0 for r in stress),
                   "heavy_zero":sum(r["net_total_account_return"]==0 for r in stress),
                   "heavy_completed":len(stress),"all_numeric_gate_passes":sum(r["numeric_pass"] for r in cand),
                   "planned_block_bounds":36,"evaluated_block_bounds":sum(len(r.get("daily_block_lower_bounds",{})) for r in cand),
                   "actual_bootstrap_draws":sum(r["actual_bootstrap_draws"] for r in cand),
                   "joint_rule_numeric_pass":joint},
        "limitations":["historical proxy and prior calendar knowledge, not untouched OOS; later eras use unchanged fixed rules",
                       "window selection by timestamps only; account restarts never pooled",
                       "hypothetical cost sensitivities and 6h opening price, not venue-specific executable costs/fills",
                       "conservative high-before-low possible drawdown bound; actual order and intrabar extremes unknown",
                       "block resampling descriptive due nonstationarity/path dependence, not independent samples",
                       "no actual Toobit data, eligible venue/account, verified route costs, qualified settled trades or prospective days"],
        "financial_decision":"NO-GO","cost_status":"COST_UNVERIFIED","authorized_real_capital_usd":0,
        "live_trading":"DISABLED","qualified_prospective_days":0,
    }


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    args.output.write_text(canonical(run(args.source_dir)),encoding="utf-8")


if __name__=="__main__":
    main()
