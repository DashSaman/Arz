"""Frozen multi-asset Binance Spot study. Only reads private local files."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_CEILING
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import zipfile

from arz.risk import Risk
from scripts import strat01_four_hour_spot as spot
from scripts.strat01_spot_flow import SpotLimits
from scripts.strat01_candidate_evidence_intake import bootstrap

PLAN = spot.PLAN.with_name("2026-12-31-binance-holdout.json")
PLAN_SHA = "192136bfb8a092f8a1498b3a9ff707f2057787bde96b2556f49c7417c34954bf"
SYMBOLS = ("LINKUSDT", "LTCUSDT", "SOLUSDT", "XRPUSDT")
MODELS = ("trend_pullback", "relative_recovery", "volume_expansion")
HOUR, SCALE = 3600, spot.SCALE
START, MINIMUM, CAP = D(100), D(5), D(25)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def month(i):
    return f"{2024+i//12}-{1+i%12:02}"


def epoch(i):
    return int(datetime(2024+i//12, 1+i%12, 1, tzinfo=timezone.utc).timestamp())


@dataclass(frozen=True)
class Rule:
    minimum: D
    maximum: D
    step: D
    notional: D
    max_notional: D
    quantum: D


def rules_from(info, symbols):
    """Snapshot proxies only. The actual engine's rolling reference is unavailable."""
    rules = {}
    for pair in info["symbols"]:
        s = pair["symbol"]
        require(s in symbols and s not in rules and pair["quoteAsset"] == "USDT"
                and pair["baseAsset"]+"USDT" == s and pair["status"] == "TRADING"
                and pair["isSpotTradingAllowed"] is True and "MARKET" in pair["orderTypes"],
                "Unexpected or unavailable Spot symbol")
        precision = pair["quoteCommissionPrecision"]
        require(type(precision) is int and 0 <= precision <= 12, "Invalid quote fee precision")
        filters = {f["filterType"]: f for f in pair["filters"]}
        require(len(filters) == len(pair["filters"])
                and {"LOT_SIZE", "MARKET_LOT_SIZE", "NOTIONAL"} <= filters.keys(),
                "Missing or duplicate market filter")
        lot, market, notional = (filters[k] for k in ("LOT_SIZE", "MARKET_LOT_SIZE", "NOTIONAL"))
        step = D(lot["stepSize"])
        require(step > 0 and D(market["stepSize"]) in (0, step)
                and notional["applyMinToMarket"] is True, "Unsupported order filter")
        rule = Rule(max(D(lot["minQty"]), D(market["minQty"])),
                    min(D(lot["maxQty"]), D(market["maxQty"])), step,
                    max(MINIMUM,D(notional["minNotional"])), D(notional["maxNotional"]),
                    D(1).scaleb(-precision))
        require(all(v.is_finite() and v > 0 for v in vars(rule).values())
                and rule.minimum <= rule.maximum and rule.notional <= rule.max_notional,
                "Invalid market bounds")
        rules[s] = rule
    require(set(rules) == set(symbols), "Market roster mismatch")
    return rules


def commission(rule, gross, rate):
    return (gross * rate).quantize(rule.quantum, rounding=ROUND_CEILING)


def affordable(rule, price, budget, rate):
    qty = (budget / (1+rate) // (price*rule.step)) * rule.step
    while qty > 0 and qty*price + commission(rule, qty*price, rate) > budget:
        qty -= rule.step
    return qty


def valid_lot(rule, qty, price):
    return (rule.minimum <= qty <= rule.maximum and qty % rule.step == 0
            and rule.notional <= qty*price <= rule.max_notional)


def synchronized(markets):
    require(set(markets) == set(SYMBOLS), "Unexpected roster")
    reference = markets[SYMBOLS[0]]
    require(reference and reference[0].t % HOUR == 0, "Invalid first hour")
    for seq in markets.values():
        require(len(seq) == len(reference) and all(
            b.t == reference[0].t+i*HOUR and b.quote and b.volume > 0
            for i, b in enumerate(seq)), "Unsynchronized, missing, duplicate or untraded hour")


def archive(root, pins, symbol, i):
    name = f"{symbol}-1h-{month(i)}.zip"
    ref = pins[name]
    raw = spot.pinned(root/name, ref["sha256"])
    checksum = name+".CHECKSUM"
    expected = spot.pinned(root/checksum, pins[checksum]["sha256"]).decode("ascii").split()
    require(expected == [ref["sha256"], name], "Invalid archive checksum")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        member = name[:-4]+".csv"
        require(z.namelist() == [member] and z.getinfo(member).file_size <= 1_000_000,
                "Unexpected Spot archive member")
        rows = list(csv.reader(io.StringIO(z.read(member).decode("ascii"))))
    bars = spot.normalize(rows, 1000 if i < 12 else 1000000, epoch(i+1), HOUR, with_flow=True)
    require(len(bars) == len(rows) == (epoch(i+1)-epoch(i))//HOUR
            and bars[0].t == epoch(i), "Incomplete month")
    return bars


def load(root, index, digest, months):
    require(months in (18, 34), "Unsupported sample")
    pins = json.loads(spot.pinned(index, digest))
    expected = {f"{s}-1h-{month(i)}.zip{ext}" for s in SYMBOLS
                for i in range(months) for ext in ("", ".CHECKSUM")}
    require(set(pins) == expected | {"spot-rules.json"}, "Incorrect archive index")
    raw = spot.pinned(root/"spot-rules.json", pins["spot-rules.json"]["sha256"])
    rules = rules_from(json.loads(raw), SYMBOLS)
    markets = {s: [b for i in range(months) for b in archive(root,pins,s,i)] for s in SYMBOLS}
    synchronized(markets)
    return markets, rules


def choose(markets, i, model):
    """At the opening boundary i, bar i-1 is the last available observation."""
    require(model in MODELS and i >= 174 and all(i <= len(a) for a in markets.values()),
            "Unknown model or insufficient past")
    ranks = {}
    if model == "relative_recovery":
        lagged = {s: a[i-3].close/a[i-27].close - 1 for s,a in markets.items()}
        center = statistics.median(lagged.values())
    for s in SYMBOLS:
        a = markets[s]
        last = a[i-1].close
        if model == "trend_pullback":
            week = a[i-168:i]
            if (a[i-169].close < last < a[i-13].close
                    and last*sum(b.volume for b in week) > SCALE*sum(b.quote for b in week)):
                ranks[s] = last/a[i-169].close-1
        elif model == "relative_recovery":
            if center-lagged[s] >= .02 and last > a[i-3].close:
                ranks[s] = center-lagged[s]
        else:
            recent = a[i-6:i]
            high, low = max(b.high for b in recent), min(b.low for b in recent)
            normal = statistics.median(sum(b.quote for b in a[i-24*j-6:i-24*j]) for j in range(1,8))
            volume = sum(b.quote for b in recent)
            if high > low and 4*(high-last) <= high-low and last > recent[0].open and 2*volume >= 3*normal:
                ranks[s] = volume/normal
    return max(ranks, key=ranks.get) if ranks else None


def budget(seq, boundary, cash):
    # All inputs are available before the one-hour execution delay.
    window = seq[boundary-169:boundary]
    sigma = statistics.stdev(math.log(b.close/a.close) for a,b in zip(window, window[1:]))
    risk_cap = D(".30")/max(D(".015"), D(str(sigma*math.sqrt(10))))
    return min(D(20), cash/5, cash-10, risk_cap)


def price_at(ticks, factor, side):
    # The observed OHLC reference is a trade proxy. No claim about the touch.
    return D(ticks)/SCALE * (1 + D(side*factor)/1000)


def liquidation(seq_price, rule, factor, units):
    gross = units*price_at(seq_price, factor, -1)
    return gross-commission(rule, gross, D(factor)/1000)


def hold(seq, rule, start, end, factor):
    price, fee = price_at(seq[start+1].open, factor, 1), D(factor)/1000
    units = affordable(rule, price, D(20), fee)
    gross = units * price
    require(valid_lot(rule, units, price), "Unsupported passive entry")
    return float(START-gross-commission(rule,gross,fee)+liquidation(seq[end-1].close,rule,factor,units))

def simulate(markets, rules, start, end, schedule, factor):
    """Continuous cash ledger. The risk lock survives all reporting boundaries."""
    require(type(factor) is int and factor in (1, 2), "Unknown cost case")
    ref = markets[SYMBOLS[0]]
    require(174 <= start < end <= len(ref) and ref[start].t % 86400 == 0
            and (end-start) % 24 == 0, "Invalid scoring window")
    require(all(i % 12 == 0 and start <= i < end and sym in SYMBOLS
                for i,sym in schedule.items()), "Invalid decision schedule")
    rate = D(factor)/1000
    risk = Risk(SpotLimits(slippage_bps=10*factor))
    cash = equity = START
    units = D(0)
    held = due = entry_cash = halt_at = None
    peak_dd = 0.
    fills, rejections, cycles, daily, decisions = [], [], [], [], []
    total_fees, total_execution = D(0), D(0)

    def observe(clock, value):
        nonlocal peak_dd, halt_at
        risk.update(clock, float(value))
        peak_dd = max(peak_dd, 1-float(value)/risk.peak)
        if risk.halt_reason and halt_at is None:
            halt_at = clock

    for j in range(start, end):
        t = ref[j].t
        observe(t, equity)
        if j in schedule:
            decisions.append({"ts": t, "symbol": schedule[j],
                              "eligible": held is None and not risk.halt_reason})
        opening = j-1 in schedule and decisions[-1]["eligible"]
        closing = held is not None and j >= due
        if closing or opening:
            symbol = held if closing else schedule[j-1]
            seq, rule = markets[symbol], rules[symbol]
            side = "sell" if closing else "buy"
            price = price_at(seq[j].open, factor, -1 if closing else 1)
            if closing:
                qty = units
                if qty*price > CAP:
                    limit = (CAP//(price*rule.step))*rule.step
                    remainder = (rule.notional/(price*rule.step)).to_integral_value(rounding=ROUND_CEILING)
                    qty = min(limit, units-remainder*rule.step)
            else:
                allocation = budget(seq, j-1, cash)
                qty = affordable(rule, price, allocation, rate)
            gross = qty*price
            fee = commission(rule,gross,rate)
            reason = risk.check(side, float(gross), float(cash), float(units*price),
                                seq[j-1].quote/SCALE, float(fee))
            if not reason and not valid_lot(rule,qty,price):
                reason = "lot_or_notional"
            if reason:
                rejections.append({"ts":t,"symbol":symbol,"side":side,"reason":reason})
            else:
                cost = qty*abs(price-D(seq[j].open)/SCALE)
                total_execution += cost
                total_fees += fee
                risk.record_fill(float(fee))
                if closing:
                    cash += gross-fee
                    units -= qty
                    if not units:
                        cycles.append(cash-entry_cash)
                        held = due = entry_cash = None
                else:
                    require(not held and gross+fee <= allocation, "Double entry or overspend")
                    entry_cash = cash
                    cash -= gross+fee
                    held, units, due = symbol, qty, j+10
                require(cash >= 10 and units >= 0, "Balance limit")
                fills.append({"ts":t,"side":side,"symbol":symbol,"units":str(qty),
                              "price":str(price),"gross":str(gross),"fee":str(fee),
                              "adverse_cost":str(cost),"cash":str(cash)})
        if held:
            b = markets[held][j]
            for mark in (b.high, b.low, b.close):
                equity = cash+liquidation(mark,rules[held],factor,units)
                observe(t+HOUR-1, equity)
            if risk.halt_reason:
                due = min(due, j+2)
        else:
            equity = cash
            observe(t+HOUR-1, equity)
        if (t+HOUR)%86400 == 0:
            daily.append(float(equity))

    require(abs(START+sum(cycles)-(entry_cash if held else cash)) < D("1e-14"), "Cycle reconciliation")
    require(len(daily)*24 == end-start, "Missing UTC days")
    values = [float(START)] + daily
    returns = [b/a-1 for a,b in zip(values, values[1:])]
    logs = [math.log1p(x) for x in returns]
    sd = statistics.stdev(returns) if len(daily) >= 30 else 0
    bounds = {str(b): bootstrap(logs, 268, b) for b in (7,30)}
    losses = -sum(x for x in cycles if x < 0)
    pf = float(sum(x for x in cycles if x > 0)/losses) if losses else None
    holds = {s: hold(seq,rules[s],start,end,factor) for s,seq in markets.items()}
    checks = {"net_positive": equity > START, "beats_holds": float(equity) > max(holds.values()),
              "pf": pf is not None and pf >= 1.5, "drawdown": peak_dd <= .10,
              "closed": len(cycles) >= 100, "flat": held is None, "unstopped": not risk.halt_reason,
              "bounds": all(v is not None and v > 0 for v in bounds.values())}
    return {"start":spot.iso(ref[start].t),"end_exclusive":spot.iso(ref[end-1].t+HOUR),
            "factor":factor,"days":len(daily),"end":float(equity),"cash":str(cash),
            "held":held,"units":str(units),"total_return":float(equity/START-1),
            "daily_geometric":float(equity/START)**(1/len(daily))-1,
            "sharpe":math.sqrt(365)*statistics.fmean(returns)/sd if sd > 1e-12 else None,
            "closed":len(cycles),"wins":sum(x>0 for x in cycles),"profit_factor":pf,
            "drawdown":peak_dd,"halt":risk.halt_reason,"halt_utc":spot.iso(halt_at) if halt_at else None,
            "total_fees":str(total_fees),"total_adverse_cost":str(total_execution),
            "hold_end":holds,"corrected_lower":bounds,"checks":checks,"passed":all(checks.values()),
            "daily_equity":daily,"cycles":[str(x) for x in cycles],"fills":fills,
            "rejections":rejections,"signals":decisions}


def fold_marks(account):
    # Return panels carry the same equity and risk state through each boundary.
    values = [100.] + account["daily_equity"]
    cuts = [(epoch(k)-epoch(1))//86400 for k in (1,6,12,18)]
    return [{"start":month(k), "initial":values[i], "end":values[j],
             "total_return":values[j]/values[i]-1} for k,i,j in zip((1,6,12),cuts,cuts[1:])]


def study(root, index, digest, final):
    plan = json.loads(spot.pinned(PLAN, PLAN_SHA))
    n = 34 if final else 18
    markets, rules = load(root, index, digest, n)
    end = len(markets[SYMBOLS[0]])
    result = {}
    paths = (("holdout",18),("continuous",1)) if final else (("development",1),)
    for name, first in paths:
        result[name] = {}
        start = (epoch(first)-epoch(0))//HOUR
        for model in MODELS:
            decisions = {i: s for i in range(start,end,12) if (s := choose(markets,i,model))}
            accounts = [simulate(markets,rules,start,end,decisions,f) for f in (1,2)]
            if name == "development":
                for account in accounts:
                    account["folds"] = fold_marks(account)
            result[name][model] = accounts
    return {"id":plan["id"], "plan_sha256":PLAN_SHA, "index_sha256":digest,
            "code_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope":"BINANCE_SPOT_HISTORICAL_MODELED_ONLY","months":n,"bars_per_symbol":end,
            "paths":result,"numerical_survivors":[k for k in MODELS if final and all(
                a["passed"] for path in result.values() for a in path[k])],
            "actual_cost_verified":False,"actual_pnl":None,"paper_days":0,
            "live_trading":"DISABLED","authorized_capital":0,"financial_decision":"NO-GO"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private-inputs", type=Path, required=True)
    cli.add_argument("--index", type=Path, required=True)
    cli.add_argument("--index-sha256", required=True)
    cli.add_argument("--final", action="store_true")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(spot.ROOT):
        cli.error("Use a new private path outside Git")
    spot.write(args.out, study(args.private_inputs, args.index, args.index_sha256, args.final))
