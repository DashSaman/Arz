"""Frozen six-hour participation study. Read private archives only."""
from __future__ import annotations

import argparse
from decimal import Decimal as D, ROUND_CEILING
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import statistics

from arz.accounting import Portfolio
from arz.risk import Risk
from scripts import strat01_binance_holdout as h
from scripts import strat01_four_hour_spot as spot
from scripts import strat01_range_release as prior
from scripts.strat01_binance_holdout import require
from scripts.strat01_candidate_evidence_intake import bootstrap
from scripts.strat01_spot_flow import SpotLimits

PLAN = h.PLAN.with_name("2026-12-31-participation.json")
PLAN_SHA = "cfb06f619cb08ccbbb41e668f9357557415a9612217454cf9d2a2c58fc973a4e"
SYMBOLS = ("AAVEUSDT", "ALGOUSDT", "FILUSDT", "GRTUSDT", "ICPUSDT", "VETUSDT")
MODELS = ("breadth_flip", "small_prints", "utc_persistence")
COMPARISONS = 352
HOUR, SCALE = h.HOUR, h.SCALE
SOURCES = {
    "scripts/strat01_binance_holdout.py": "244f96c54003714a6d09268a3c2c99d879cbdbd632b8bf3129235bc17af1e4d1",
    "scripts/strat01_range_release.py": "009f4ecb5274262eb57a9126291a31679c926d65b6b10ec1292b901d77aa693d",
    "scripts/strat01_four_hour_spot.py": "a55293ae42ca44e408fdf6ce3bd01b8094ad9039218176c9be255ea25a5b46dc",
    "scripts/strat01_candidate_evidence_intake.py": "1d0a43b11b21d5977bc968f90f18fe03ef40ec1d049818f999b0961680db6602",
    "scripts/strat01_spot_flow.py": "e2c974de98dfc2538f685b4750d7707dcff8bff025b66a9268ac417835d3f5a3",
    "src/arz/risk.py": "cad442c0757fd10ea22988583dcf2f7f5d5380b02af05e9fe9da307f3f3934ba",
    "src/arz/accounting.py": "82c7aab146144be158106ba628da7b970c56bcd15c63133400b85702dabefd13",
}


def check_sources():
    for path, sha in SOURCES.items():
        spot.pinned(spot.ROOT/path, sha)


def validate(markets, first, hours):
    require(set(markets) == set(SYMBOLS) and hours > 0 and first % HOUR == 0,
            "Wrong roster or sample")
    for seq in markets.values():
        require(len(seq) == hours and all(
            b.t == first+i*HOUR and b.trades > 0 and b.volume > 0 and b.quote > 0
            and 0 <= b.taker_quote <= b.quote and 0 < b.low <= min(b.open, b.close)
            <= max(b.open, b.close) <= b.high for i,b in enumerate(seq)),
            "Invalid or noncontiguous hourly input")


def choose(markets, i):
    """Only positions strictly before i are visible. Never rank across models."""
    require(set(markets) == set(SYMBOLS) and type(i) is int and i >= 28*24 and i % 6 == 0
            and all(i <= len(a) for a in markets.values()), "Invalid decision boundary")
    result, advances, prints, times = {}, {}, {}, {}
    earlier = 0
    for s in SYMBOLS:
        a = markets[s]
        earlier += a[i-7].close > a[i-12].open
        if a[i-1].close > a[i-6].open:
            advances[s] = Fraction(a[i-1].close, a[i-6].open)

        if all(2*sum(b.taker_quote for b in part) > sum(b.quote for b in part)
               for part in (a[i-6:i-3], a[i-3:i])):
            counts, sizes = [], []
            for j in range(15):
                end = i-24*j
                slot = a[end-6:end]
                counts.append(sum(b.trades for b in slot))
                sizes.append(Fraction(sum(b.quote for b in slot), counts[-1]))
            typical = Fraction(sum(sorted(counts[1:])[6:8]), 2)
            if 2*counts[0] >= 3*typical and 5*sizes[0] <= 4*statistics.median(sizes[1:]):
                prints[s] = counts[0]/typical

        ratios = [Fraction(a[i-24*j+13].open, a[i-24*j+1].open) for j in range(1,29)]
        middle = statistics.median(ratios)
        if sum(x > 1 for x in ratios) >= 19 and middle > Fraction(10041,10000):
            times[s] = middle

    # Iteration follows the alphabetical roster, including ties.
    if earlier <= 1 and len(advances) >= 5:
        result["breadth_flip"] = min(advances, key=advances.get)
    if prints:
        result["small_prints"] = max(prints, key=prints.get)
    if times:
        result["utc_persistence"] = max(times, key=times.get)
    return result


def purchase(rule, quantum, price, budget, rate, currency):
    """Return gross units, salable units, quote fee, base fee and segregated remainder."""
    require(currency in ("quote", "base"), "Invalid fee currency")
    if currency == "quote":
        qty = h.affordable(rule, price, budget, rate)
        return qty, qty, h.commission(rule, qty*price, rate), D(0), D(0)
    qty = (budget // (price*rule.step))*rule.step
    fee = (qty*rate).quantize(quantum, rounding=ROUND_CEILING)
    net = max(D(0), ((qty-fee)//rule.step)*rule.step)
    return qty, net, D(0), fee, qty-fee-net


def hold(seq, rule, quantum, start, end, factor, currency, delay=1):
    price = h.price_at(seq[start+delay].open, factor, 1)
    qty, net, fee, _, dust = purchase(rule, quantum, price, D(20), D(factor)/1000, currency)
    require(h.valid_lot(rule,qty,price) and net > 0, "Unsupported passive entry")
    value = h.START - qty*price - fee + h.liquidation(seq[end-1].close,rule,factor,net)
    return float(value), str(dust)


def metrics(daily, cycles, dd, holds, halt, held, comparisons=COMPARISONS):
    values = [float(h.START)] + daily
    returns = [b/a-1 for a,b in zip(values,values[1:])]
    sd = statistics.stdev(returns) if len(returns) > 1 else 0
    logs = [math.log1p(x) for x in returns]
    bounds = {str(b):bootstrap(logs, comparisons, b) for b in (7,30)}
    losses = -sum(x for x in cycles if x < 0)
    pf = float(sum(x for x in cycles if x > 0)/losses) if losses else None
    end = daily[-1]
    growth = (end/100)**(1/len(daily))-1
    checks = {"cash":end > 100, "geometric":growth > 0, "passive":end > max(holds.values()),
              "cycles":len(cycles) >= 100, "risk":not halt, "flat":held is None,
              "pf":pf is not None and pf >= 1.5, "drawdown":dd <= .1,
              "bounds":all(x is not None and x > 0 for x in bounds.values())}
    return {"days":len(daily), "end":end, "total_return":end/100-1, "daily_geometric":growth,
            "drawdown":dd, "profit_factor":pf, "closed":len(cycles), "wins":sum(x > 0 for x in cycles),
            "sharpe":math.sqrt(365)*statistics.fmean(returns)/sd if sd > 1e-12 else None,
            "corrected_lower":bounds, "checks":checks, "passed":all(checks.values())}


def simulate(markets, rules, precision, start, end, schedule, factor, currency, *,
             symbols=SYMBOLS, comparisons=COMPARISONS, delay=1, thin=False):
    require(type(factor) is int and factor in (1,2) and currency in ("base","quote"),
            "Invalid cost case")
    require(type(delay) is int and delay in (1,2) and type(thin) is bool
            and type(comparisons) is int and comparisons >= COMPARISONS, "Invalid execution case")
    require(symbols in (SYMBOLS, ("BTCUSDT",))
            and set(markets) == set(rules) == set(precision) == set(symbols), "Market mismatch")
    ref = markets[symbols[0]]
    require(672 <= start < end <= len(ref) and ref[start].t % 86400 == 0
            and (end-start) % 24 == 0, "Invalid sample")
    require(all(type(i) is int and start <= i < end and i % 6 == 0 and s in symbols
                for i,s in schedule.items()), "Invalid schedule")
    risk = Risk(SpotLimits(slippage_bps=10*factor, max_volume_fraction=.000001 if thin else .001))
    port = Portfolio(float(h.START))
    rate = D(factor)/1000
    cash = equity = h.START
    units = gross_move = quote_fees = base_cost = dust_cost = adverse = D(0)
    entered_cash = held = due = halt_time = pending = None
    trigger = None
    dd = 0.
    dust = {}
    fills, rejected, daily, cycles, signals = [], [], [], [], []

    def mark(ts, value):
        nonlocal dd, halt_time
        risk.update(ts, float(value))
        dd = max(dd, 1-float(value)/risk.peak)
        if risk.halt_reason and halt_time is None:
            halt_time = spot.iso(ts)

    for j in range(start, end):
        t = ref[j].t
        mark(t, equity)
        buy = None
        if pending and j == pending[0]:
            buy, pending = pending[1], None
        if j in schedule:
            eligible = held is None and not risk.halt_reason
            signals.append({"ts":t, "symbol":schedule[j], "eligible":eligible})
            if eligible:
                pending = j+delay, schedule[j]
        sell = held is not None and j >= due
        if sell or buy:
            s = held if sell else buy
            seq, rule = markets[s], rules[s]
            side = "sell" if sell else "buy"
            raw = seq[j].open
            price = h.price_at(raw, factor, -1 if sell else 1)
            if sell:
                qty = net = prior.sale_size(rule, units, price)
                qfee = h.commission(rule, qty*price, rate)
                bfee = remainder = D(0)
            else:
                debit = h.budget(seq, j-delay, cash)
                qty, net, qfee, bfee, remainder = purchase(
                    rule, precision[s], price, debit, rate, currency)
            gross = qty*price
            fee_equivalent = qfee + bfee*price
            reason = risk.check(side, float(gross), float(cash), float(units*price),
                                seq[j-1].quote/SCALE, float(fee_equivalent))
            if not reason and not h.valid_lot(rule, qty, price):
                reason = "lot_or_notional"
            if not reason and not sell and (remainder < 0 or not prior.can_sell(rule,net,raw,factor)):
                reason = "sale_headroom"
            attempt = {"ts":t,"symbol":s,"side":side,"trigger":trigger if sell else "entry"}
            if reason:
                rejected.append({**attempt,"reason":reason})
            else:
                reference = D(raw)/SCALE
                # Attribute the fee and remainder on the buy at its actual modeled price.
                gross_move += net*reference*(1 if sell else -1)
                adverse += net*abs(price-reference)
                quote_fees += qfee
                base_cost += bfee*price
                dust_cost += remainder*price
                risk.record_fill(float(fee_equivalent))
                if sell:
                    port.sell(port.units if qty == units else float(qty), float(price), float(qfee/gross), 0)
                    units -= qty
                    cash += gross-qfee
                    if not units:
                        cycles.append(cash-entered_cash)
                        held = due = entered_cash = trigger = None
                else:
                    require(held is None and gross+qfee <= debit and net > 0
                            and net+bfee+remainder == qty, "Invalid purchase")
                    # Portfolio checks the effective all-in price per salable unit.
                    port.buy(float(gross), float(gross/net), float(qfee/gross), 0)
                    entered_cash, held, units, due, trigger = cash, s, net, j+12, "time"
                    cash -= gross+qfee
                    if remainder:
                        dust[s] = dust.get(s,D(0)) + remainder
                require(cash >= 10 and units >= 0 and abs(port.cash-float(cash)) < 1e-7
                        and abs(port.units-float(units)) < 1e-7, "Portfolio mismatch")
                fills.append({**attempt,"units":str(qty),"reference":str(reference),
                              "price":str(price),"gross":str(gross),"fee":str(qfee or bfee),
                              "fee_asset":s[:-4] if bfee else "USDT","residual":str(remainder),
                              "remaining":str(units),"cash":str(cash)})
        if held:
            b = markets[held][j]
            for ticks in (b.high,b.low,b.close):
                equity = cash + h.liquidation(ticks, rules[held], factor, units)
                mark(t+HOUR-1, equity)
            if risk.halt_reason and j+1+delay < due:
                due, trigger = j+1+delay, "risk"
        else:
            equity = cash
            mark(t+HOUR-1,equity)
        if (t+HOUR) % 86400 == 0:
            daily.append(float(equity))

    fees = quote_fees + base_cost
    require(len(daily)*24 == end-start and cash == h.START+gross_move-adverse-fees-dust_cost,
            "Unreconciled cash or calendar grid")
    require(h.START+sum(cycles) == (entered_cash if held else cash), "Cycle mismatch")
    if not held:
        require(abs(port.realized_pnl-float(sum(cycles))) < 1e-7, "Net mismatch")
    controls = {s:hold(seq,rules[s],precision[s],start,end,factor,currency,delay)
                for s,seq in markets.items()}
    holds = {s:x[0] for s,x in controls.items()}
    return {**metrics(daily,cycles,dd,holds,risk.halt_reason,held,comparisons),
            "start":spot.iso(ref[start].t), "end_exclusive":spot.iso(ref[end-1].t+HOUR),
            "factor":factor, "buy_fee":currency, "cash":str(cash),"held":held,"units":str(units),
            "inventory_mark":str(equity-cash),"gross_move":str(gross_move) if not held else None,
            "quote_fees":str(quote_fees),"base_fee_value":str(base_cost),"fees":str(fees),
            "adverse":str(adverse),"dust_cost":str(dust_cost),"dust":{s:str(v) for s,v in dust.items()},
            "halt":risk.halt_reason,"halt_utc":halt_time,"hold_end":holds,
            "hold_dust":{s:x[1] for s,x in controls.items()},"daily_equity":daily,
            "cycles":list(map(str,cycles)),"fills":fills,"rejections":rejected,"signals":signals}


def load(root, digest, final):
    last = 35 if final else 11
    index = root / ("reserved.json" if final else "first.json")
    pins = json.loads(spot.pinned(index,digest))
    first = json.loads(spot.pinned(root/"first.json","817d9f6d0bd3e552f5f7610172034099ecbb47277261b62507799c2069f103e7"))
    expected = {f"{s}-1h-{h.month(i)}.zip{ext}" for s in SYMBOLS
                for i in range(last) for ext in ("", ".CHECKSUM")}
    require(set(pins) == expected | {"spot-rules.json"} and all(pins.get(k) == v for k,v in first.items()),
            "Incorrect input roster or changed development archives")
    info = json.loads(spot.pinned(root/"spot-rules.json", pins["spot-rules.json"]["sha256"]))
    rules = h.rules_from(info, SYMBOLS)
    precision = {}
    for pair in info["symbols"]:
        n = pair["baseCommissionPrecision"]
        require(type(n) is int and 0 <= n <= 12, "Invalid base fee precision")
        precision[pair["symbol"]] = D(1).scaleb(-n)
    data = {s:[bar for i in range(last) for bar in h.archive(root,pins,s,i)] for s in SYMBOLS}
    validate(data,h.epoch(0),(h.epoch(last)-h.epoch(0))//HOUR)
    return data, rules, precision


def study(root, digest, final):
    config = json.loads(spot.pinned(PLAN, PLAN_SHA))
    require(tuple(config["symbols"]) == SYMBOLS and tuple(config["models"]) == MODELS,
            "Protocol mismatch")
    check_sources()
    data, rules, precision = load(root, digest, final)
    count = len(data[SYMBOLS[0]])
    split = (("reserved", [11,17,23,29,35]), ("continuous", [1,6,11,17,23,29,35])) if final else (
        ("development", [1,6,11]),)
    signals = {i:choose(data,i) for i in range((h.epoch(1)-h.epoch(0))//HOUR,count,6)}
    paths = {}
    for model in MODELS:
        for name,boundaries in split:
            start = (h.epoch(boundaries[0])-h.epoch(0))//HOUR
            schedule = {i:x[model] for i,x in signals.items() if i >= start and model in x}
            results = [simulate(data,rules,precision,start,count,schedule,factor,currency)
                       for currency in ("quote","base") for factor in (1,2)]
            for account in results:
                account["panels"] = prior.panels(account,boundaries)
            paths[model+"/"+name] = results
    return {"id":config["id"], "plan_sha256":PLAN_SHA, "index_sha256":digest,
            "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "symbols":SYMBOLS,"bars_each":count,"paths":paths,"comparisons":COMPARISONS,
            "historical_screen":{m:bool(final and all(a["passed"] for n,_ in split
                                  for a in paths[m+"/"+n])) for m in MODELS},
            "scope":"BINANCE_SPOT_HISTORICAL_PRICE_PROXIES","qualified_days":0,
            "actual_pnl":None,"actual_cost_verified":False,"financial_decision":"NO-GO",
            "live_trading":"DISABLED","authorized_capital":0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private-inputs", required=True, type=Path)
    cli.add_argument("--index-sha256", required=True)
    cli.add_argument("--final", action="store_true")
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(spot.ROOT):
        cli.error("Select a new private file outside the repository")
    spot.write(args.out, study(args.private_inputs, args.index_sha256, args.final))
