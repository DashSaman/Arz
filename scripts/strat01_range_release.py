"""One preregistered consolidation breakout. Read-only private archive replay."""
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
from scripts.strat01_binance_holdout import require
from scripts.strat01_candidate_evidence_intake import bootstrap
from scripts.strat01_spot_flow import SpotLimits

PLAN = h.PLAN.with_name("2026-12-31-range-release.json")
PLAN_SHA = "6be10e4efc1e11c8234ec82995ad8bdf35a646315fb0e7ae0148a2cc25879cf1"
PARENT_SHA = "244f96c54003714a6d09268a3c2c99d879cbdbd632b8bf3129235bc17af1e4d1"
SYMBOLS = ("ATOMUSDT", "AVAXUSDT", "BCHUSDT", "DOTUSDT", "ETCUSDT", "TRXUSDT")
HOUR, SCALE = h.HOUR, h.SCALE
WARMUP, SPLIT, FINAL = 1, 11, 35


def validate(markets, first, hours):
    require(set(markets) == set(SYMBOLS) and first % HOUR == 0 and hours > 0,
            "Unexpected Spot market grid")
    for seq in markets.values():
        require(len(seq) == hours and all(
            b.t == first+j*HOUR and b.trades > 0 and b.volume > 0 and b.quote > 0
            and 0 < b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high
            for j, b in enumerate(seq)), "Missing, duplicated or untraded hour")


def choose(markets, boundary):
    """boundary is the first unavailable hourly candle. The test bar is excluded from history."""
    require(type(boundary) is int and boundary >= 388 and boundary % 4 == 0
            and set(markets) == set(SYMBOLS) and all(len(seq) >= boundary for seq in markets.values()),
            "Invalid decision boundary")
    winner, best = None, None
    end = boundary - 4
    for symbol in SYMBOLS:
        bars = markets[symbol]
        ceiling = max(b.high for b in bars[end-48:end])
        close = bars[boundary-1].close
        if close <= ceiling:
            continue
        quiet = Fraction(ceiling, min(b.low for b in bars[end-48:end]))
        widths = []
        for j in range(1, 8):
            prior = bars[end-48*(j+1):end-48*j]
            widths.append(Fraction(max(b.high for b in prior), min(b.low for b in prior)))
        if quiet > statistics.median(widths):
            continue
        volumes = sorted(sum(b.quote for b in bars[end-24*j:boundary-24*j]) for j in range(1, 15))
        if 4 * sum(b.quote for b in bars[end:boundary]) < 3 * (volumes[6]+volumes[7]):
            continue
        score = Fraction(close, ceiling)
        if best is None or score > best:
            winner, best = symbol, score
    return winner


def can_sell(rule, units, ticks, factor):
    """Check lot and sale notional before entry. Do not use any future market price."""
    require(type(factor) is int and factor in (1, 2) and type(ticks) is int and ticks > 0
            and type(units) is D and units.is_finite() and units >= 0, "Invalid sale check")
    return h.valid_lot(rule, units, h.price_at(ticks, factor, -1)*D(".9"))


def sale_size(rule, units, price):
    # If two reductions are needed, reserve a valid last lot at this reference.
    cap = min(h.CAP, rule.max_notional)
    size = min(rule.maximum, (cap//(price*rule.step))*rule.step)
    if units <= size:
        return units
    lots = (rule.notional/(price*rule.step)).to_integral_value(rounding=ROUND_CEILING)
    return max(D(0), min(size, units-max(rule.minimum, lots*rule.step)))


def simulate(markets, rules, start, end, schedule, factor):
    require(type(factor) is int and factor in (1, 2), "Invalid cost multiple")
    ref = markets[SYMBOLS[0]]
    require(set(rules) == set(SYMBOLS) and 388 <= start < end <= len(ref)
            and ref[start].t % 86400 == 0 and (end-start) % 24 == 0, "Incomplete scoring interval")
    require(all(type(i) is int and start <= i < end and i % 4 == 0 and s in SYMBOLS
                for i, s in schedule.items()), "Invalid schedule")
    risk = Risk(SpotLimits(slippage_bps=10*factor))
    port = Portfolio(float(h.START))
    rate = D(factor)/1000
    cash = equity = h.START
    units = gross_move = fees = adverse = D(0)
    entered_cash = held = due = trigger = halt_time = pending = None
    dd = 0.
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
        buy = pending
        pending = None
        if j in schedule:
            eligible = held is None and not risk.halt_reason and buy is None
            signals.append({"ts":t, "symbol":schedule[j], "eligible":eligible})
            if eligible:
                pending = schedule[j]
        sell = held is not None and j >= due
        if sell or buy:
            s = held if sell else buy
            seq, rule = markets[s], rules[s]
            side = "sell" if sell else "buy"
            raw = seq[j].open
            price = h.price_at(raw, factor, -1 if sell else 1)
            if sell:
                qty = sale_size(rule, units, price)
            else:
                debit = h.budget(seq, j-1, cash)
                qty = h.affordable(rule, price, debit, rate)
            gross = qty*price
            fee = h.commission(rule, gross, rate)
            reason = risk.check(side, float(gross), float(cash), float(units*price),
                                seq[j-1].quote/SCALE, float(fee))
            if not reason and not h.valid_lot(rule, qty, price):
                reason = "lot_or_notional"
            if not reason and not sell and not can_sell(rule, qty, raw, factor):
                reason = "sale_headroom"
            attempt = {"ts":t, "symbol":s, "side":side, "trigger":trigger if sell else "breakout"}
            if reason:
                rejected.append({**attempt, "reason":reason})
            else:
                reference = D(raw)/SCALE
                gross_move += qty*reference*(1 if sell else -1)
                fees += fee
                adverse += qty*abs(price-reference)
                risk.record_fill(float(fee))
                if sell:
                    port.sell(port.units if qty == units else float(qty), float(price), float(fee/gross), 0)
                    units -= qty
                    cash += gross-fee
                    if not units:
                        cycles.append(cash-entered_cash)
                        held = due = entered_cash = trigger = None
                else:
                    require(held is None and gross+fee <= debit, "Overspend or overlapping buy")
                    port.buy(float(gross), float(price), float(fee/gross), 0)
                    entered_cash, held, units, due, trigger = cash, s, qty, j+72, "time"
                    cash -= gross+fee
                require(cash >= 10 and units >= 0 and abs(port.cash-float(cash)) < 1e-7
                        and abs(port.units-float(units)) < 1e-7, "Independent portfolio mismatch")
                fills.append({**attempt, "units":str(qty), "reference":str(reference),
                              "price":str(price), "gross":str(gross), "fee":str(fee), "cash":str(cash)})
        if held:
            seq = markets[held]
            b = seq[j]
            for ticks in (b.high, b.low, b.close):
                equity = cash + h.liquidation(ticks, rules[held], factor, units)
                mark(t+HOUR-1, equity)
            # End of hour j -> boundary j+1 -> open j+2 after one full hour.
            if j+2 < due:
                if risk.halt_reason:
                    due, trigger = j+2, "risk"
                elif b.close < min(x.low for x in seq[j-12:j]):
                    due, trigger = j+2, "channel"
        else:
            equity = cash
            mark(t+HOUR-1, equity)
        if (t+HOUR) % 86400 == 0:
            daily.append(float(equity))

    require(len(daily)*24 == end-start and cash == h.START+gross_move-adverse-fees,
            "Cash-flow or daily grid mismatch")
    require(h.START+sum(cycles) == (entered_cash if held else cash), "Trade cycle mismatch")
    if not held:
        require(abs(port.realized_pnl-float(sum(cycles))) < 1e-7, "Net result mismatch")
    final_mark = equity-cash
    holds = {s:h.hold(seq, rules[s], start, end, factor) for s, seq in markets.items()}
    return {**metrics(daily, cycles, dd, holds, risk.halt_reason, held),
            "start":spot.iso(ref[start].t), "end_exclusive":spot.iso(ref[end-1].t+HOUR),
            "factor":factor, "cash":str(cash), "held":held, "units":str(units),
            "inventory_mark":str(final_mark), "gross_move":str(gross_move) if not held else None,
            "fees":str(fees), "adverse":str(adverse), "halt":risk.halt_reason, "halt_utc":halt_time,
            "hold_end":holds, "daily_equity":daily, "cycles":list(map(str,cycles)),
            "fills":fills, "rejections":rejected, "signals":signals}

def metrics(daily, cycles, dd, holds, halt, held):
    values = [float(h.START)] + daily
    returns = [b/a-1 for a, b in zip(values, values[1:])]
    sd = statistics.stdev(returns) if len(returns) >= 30 else 0.
    logs = [math.log1p(x) for x in returns]
    lower = {str(b):bootstrap(logs, 280, b) for b in (7, 30)}
    losses = -sum(x for x in cycles if x < 0)
    pf = float(sum(x for x in cycles if x > 0)/losses) if losses else None
    end = daily[-1]
    growth = (end/100)**(1/len(daily))-1
    checks = {"cash":end > 100, "geometric":growth > 0, "passive":end > max(holds.values()),
              "cycles":len(cycles) >= 100, "risk":not halt, "flat":held is None,
              "pf":pf is not None and pf >= 1.5, "drawdown":dd <= .1,
              "bounds":all(x is not None and x > 0 for x in lower.values())}
    return {"days":len(daily), "end":end, "total_return":end/100-1, "daily_geometric":growth,
            "drawdown":dd, "profit_factor":pf, "closed":len(cycles), "wins":sum(x>0 for x in cycles),
            "sharpe":math.sqrt(365)*statistics.fmean(returns)/sd if sd > 1e-12 else None,
            "corrected_lower":lower, "checks":checks, "passed":all(checks.values())}


def panels(account, boundaries):
    """Read shared boundary marks. Never reinitialize a wallet between these views."""
    base = h.epoch(boundaries[0])
    marks = [100.] + account["daily_equity"]
    cuts = [(h.epoch(i)-base)//86400 for i in boundaries]
    require(cuts[-1] == len(marks)-1, "Panel truncation")
    return [{"from":h.month(k), "days":j-i, "initial":marks[i], "end":marks[j],
             "return":marks[j]/marks[i]-1} for k, i, j in zip(boundaries, cuts, cuts[1:])]


def load(root, digest, final):
    last = FINAL if final else SPLIT
    index = root / ("reserved.json" if final else "first.json")
    pins = json.loads(spot.pinned(index, digest))
    first = json.loads(spot.pinned(root/"first.json", "4f4f54abc32d0598feb615bebbdd8091990397e657b8763aa00bc517f03e94cf"))
    expected = {f"{s}-1h-{h.month(i)}.zip{ext}" for s in SYMBOLS
                for i in range(last) for ext in ("", ".CHECKSUM")}
    require(set(pins) == expected | {"spot-rules.json"} and all(pins.get(k) == v for k,v in first.items()),
            "Unexpected archive index or changed development inputs")
    raw = spot.pinned(root/"spot-rules.json", pins["spot-rules.json"]["sha256"])
    rules = h.rules_from(json.loads(raw), SYMBOLS)
    data = {s:[bar for i in range(last) for bar in h.archive(root, pins, s, i)] for s in SYMBOLS}
    validate(data, h.epoch(0), (h.epoch(last)-h.epoch(0))//HOUR)
    return data, rules


def study(root, digest, final):
    config = json.loads(spot.pinned(PLAN, PLAN_SHA))
    require(tuple(config["symbols"]) == SYMBOLS, "Protocol mismatch")
    spot.pinned(Path(h.__file__), PARENT_SHA)
    data, rules = load(root, digest, final)
    count = len(data[SYMBOLS[0]])
    paths = {}
    split = (("reserved", [11,17,23,29,35]), ("continuous", [1,6,11,17,23,29,35])) if final else (
        ("development", [1,6,11]),)
    for name, cuts in split:
        start = (h.epoch(cuts[0])-h.epoch(0))//HOUR
        signals = {t:s for t in range(start, count, 4) if (s := choose(data, t))}
        results = [simulate(data, rules, start, count, signals, factor) for factor in (1,2)]
        for account in results:
            account["panels"] = panels(account, cuts)
        paths[name] = results
    return {"id":config["id"], "plan_sha256":PLAN_SHA, "index_sha256":digest,
            "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "symbols":SYMBOLS, "bars_each":count, "paths":paths, "historical_screen":bool(
                final and all(a["passed"] for group in paths.values() for a in group)),
            "scope":"BINANCE_SPOT_HISTORICAL_PRICE_PROXIES", "qualified_days":0,
            "actual_pnl":None, "actual_cost_verified":False, "financial_decision":"NO-GO",
            "live_trading":"DISABLED", "authorized_capital":0}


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
