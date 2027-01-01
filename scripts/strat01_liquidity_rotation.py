"""Registered historical Spot accounts with capacity-limited and scheduled reductions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from decimal import Decimal as D, ROUND_CEILING
import hashlib
import json
import math
from pathlib import Path
import statistics

from arz.accounting import Portfolio
from arz.risk import Risk
from scripts import strat01_binance_holdout as h
from scripts import strat01_participation as p
from scripts import strat01_residual_rotation as v1
from scripts.strat01_binance_holdout import require
from scripts.strat01_spot_flow import SpotLimits

PLAN = v1.PLAN.with_name("2027-01-01-liquidity-rotation.json")
PLAN_SHA = "a15d54ae9165b7fa17f7239680a023eda6c3bee488233393036dd8c65d653497"
TRANSFER_SHA = "0fb3d23c0cc95cbabd82930da19d3cd433e9e10721b8284a5b9985949f824847"
TRANSFER = ("ARBUSDT", "HBARUSDT", "INJUSDT", "NEARUSDT", "SUIUSDT", "UNIUSDT")
SELECTORS = ("fast", "liquid")
EXITS = ("whole", "adaptive", "staged")
CASES = v1.CASES + v1.STRESS
COMPARISONS, REPS = 1162, 50000
GUARD_PLAN = PLAN.with_name("2027-01-01-liquidity-exit-safety.json")
GUARD_SHA = "1fb9a9795fa538184cd97c1db7c590406756315f7a226ef0991197d3a76d6836"
GUARD_COMPARISONS = 1190


def plan():
    config = json.loads(p.spot.pinned(PLAN, PLAN_SHA))
    require(tuple(config["transfer"]) == TRANSFER, "Unexpected transfer roster")
    p.spot.pinned(Path(v1.__file__), config["rotation_sha256"])
    v1.plan()
    return config


def select(markets, i):
    """Use closed bars only. The expected sale slot is fixed across delay stresses."""
    symbols = tuple(sorted(markets))
    require(symbols in (p.SYMBOLS, TRANSFER) and type(i) is int and i >= 336 and i % 6 == 0
            and all(i <= len(seq) for seq in markets.values()), "Invalid cohort or clock")
    boundary = markets[symbols[0]][i-1].t + h.HOUR
    require(boundary % (6*h.HOUR) == 0, "Non-UTC grid")
    changes = {}
    for s in symbols:
        bars = markets[s][i-336:i]
        require(all(b.t == boundary-(336-j)*h.HOUR and b.close > 0 and b.quote > 0 and b.trades > 0
                    for j,b in enumerate(bars)), "Unusable hourly history")
        changes[s] = [(y.close-x.close)/x.close for x,y in zip(bars[-193:-1], bars[-192:], strict=True)]
    common = list(map(statistics.median, zip(*changes.values(), strict=True)))
    expansion, liquidity = {}, {}
    for s, returns in changes.items():
        seq = markets[s]
        if seq[i-1].close <= seq[i-25].close:
            continue
        residual = [x-y for x,y in zip(returns, common, strict=True)]
        base = math.fsum(x*x for x in residual[:-24])
        up = math.fsum(x*x for x in residual[-24:] if x > 0)
        down = math.fsum(x*x for x in residual[-24:] if x < 0)
        recent = 7*(up+down)
        if recent > base > 0 and up > 2*down:
            expansion[s] = recent/base
            # Twice the median, exactly in quote ticks. No future turnover.
            slots = sorted(seq[i+12-24*k].quote for k in range(1, 15))
            liquidity[s] = min(2*seq[i-1].quote, slots[6]+slots[7])
    if len(set(expansion.values())) < 2:
        return {}
    return {"fast": max(expansion, key=expansion.get),
            "liquid": max(expansion, key=lambda s:(liquidity[s], expansion[s]))}


def sell_size(rule, units, price, capacity, style, stage):
    """Take one feasible lot. Reserve headroom for the planned second order."""
    require(style in (*EXITS, "guarded") and (not stage or style in ("staged", "guarded"))
            and all(x.is_finite() and x > 0 for x in (units, price, capacity)), "Invalid sale")
    if style == "whole":
        return p.prior.sale_size(rule, units, price)
    limits = replace(rule, max_notional=min(rule.max_notional, capacity))
    qty = p.prior.sale_size(limits, units, price)
    if stage or (style == "guarded" and qty < units):
        buffer = (rule.notional/(price*D(".9")*rule.step)).to_integral_value(rounding=ROUND_CEILING)
        qty = min(qty, units-max(rule.minimum, buffer*rule.step))
    if stage:
        qty = min(qty, (units//(2*rule.step))*rule.step)
    if not h.valid_lot(rule, qty, price) or qty*price > capacity:
        return D(0)
    if qty < units:
        remainder = units-qty
        floor_price = price*D(".9") if stage or style == "guarded" else price
        if remainder < rule.minimum or remainder*floor_price < rule.notional:
            return D(0)
    return qty


def performance(daily, cycles, dd, holds, halt, held, comparisons):
    returns = [b/a-1 for a,b in zip([100.]+daily, daily)]
    logs = [math.log1p(x) for x in returns]
    lower = {str(b):p.bootstrap(logs, comparisons, b, reps=REPS) for b in (7,30)}
    sd = statistics.stdev(returns) if len(returns) > 1 else 0
    loss = -sum(x for x in cycles if x < 0)
    pf = float(sum(x for x in cycles if x > 0)/loss) if loss else None
    end = daily[-1]
    growth = (end/100)**(1/len(daily))-1
    checks = {"cash":end > 100, "geometric":growth > 0, "passive":end > max(holds.values()),
              "cycles":len(cycles) >= 100, "risk":not halt, "flat":held is None,
              "pf":pf is not None and pf >= 1.5, "drawdown":dd <= .1,
              "bounds":all(x is not None and x > 0 for x in lower.values())}
    return {"days":len(daily), "end":end, "total_return":end/100-1, "daily_geometric":growth,
            "drawdown":dd, "profit_factor":pf, "closed":len(cycles), "wins":sum(x > 0 for x in cycles),
            "sharpe":math.sqrt(365)*statistics.fmean(returns)/sd if sd > 1e-12 else None,
            "corrected_lower":lower, "checks":checks, "passed":all(checks.values())}


def simulate(markets, rules, precision, start, end, schedule, style, case):
    currency, factor, delay, thin = case
    require(style in (*EXITS, "guarded") and type(factor) is int and type(delay) is int and type(thin) is bool
            and case in CASES, "Invalid execution case")
    symbols = tuple(sorted(markets))
    require(symbols in (p.SYMBOLS, TRANSFER) and set(rules) == set(precision) == set(symbols),
            "Market mismatch")
    ref = markets[symbols[0]]
    require(672 <= start < end <= len(ref) and ref[start].t % 86400 == 0 and (end-start)%24 == 0
            and all(len(v) == len(ref) for v in markets.values()), "Invalid sample")
    require(all(type(i) is int and start <= i < end and i%6 == 0 and s in symbols
                for i,s in schedule.items()), "Invalid schedule")
    fraction = D(".000001") if thin else D(".001")
    risk = Risk(SpotLimits(slippage_bps=10*factor, max_volume_fraction=float(fraction)))
    port = Portfolio(float(h.START))
    rate = D(factor)/1000
    cash = equity = h.START
    units = gross_move = quote_fees = base_cost = dust_cost = adverse = D(0)
    entered_cash = held = due = halt_time = pending = opened = None
    trigger = None
    dd = 0.
    dust = {}
    fills, rejected, daily, cycles, signals, durations = [], [], [], [], [], []
    partial = 0

    def mark(ts, value):
        nonlocal dd, halt_time
        risk.update(ts, float(value))
        dd = max(dd, 1-float(value)/risk.peak)
        if risk.halt_reason and halt_time is None:
            halt_time = p.spot.iso(ts)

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
        stage = (held is not None and style in ("staged", "guarded") and not risk.halt_reason
                 and j == opened+6 and j < due)
        sell = held is not None and (stage or j >= due)
        if sell or buy:
            s = held if sell else buy
            seq, rule = markets[s], rules[s]
            raw = seq[j].open
            price = h.price_at(raw, factor, -1 if sell else 1)
            side = "sell" if sell else "buy"
            capacity = D(seq[j-1].quote)*fraction/h.SCALE
            if sell:
                qty = net = sell_size(rule, units, price, capacity, style, stage)
                qfee = h.commission(rule, qty*price, rate)
                bfee = remainder = D(0)
            else:
                debit = h.budget(seq, j-delay, cash)
                qty, net, qfee, bfee, remainder = p.purchase(
                    rule, precision[s], price, debit, rate, currency)
            gross = qty*price
            fee_equivalent = qfee + bfee*price
            reason = risk.check(side, float(gross), float(cash), float(units*price),
                                seq[j-1].quote/h.SCALE, float(fee_equivalent))
            if sell and not qty and style != "whole":
                reason = "no_feasible_stage" if stage else "no_feasible_reduction"
            if not reason and not h.valid_lot(rule, qty, price):
                reason = "lot_or_notional"
            if not reason and not sell and (remainder < 0 or not p.prior.can_sell(rule, net, raw, factor)):
                reason = "sale_headroom"
            attempt = {"ts":t, "symbol":s, "side":side,
                       "trigger": "stage" if stage else trigger if sell else "entry"}
            if reason:
                rejected.append({**attempt, "reason":reason})
            else:
                reference = D(raw)/h.SCALE
                gross_move += net*reference*(1 if sell else -1)
                adverse += net*abs(price-reference)
                quote_fees += qfee
                base_cost += bfee*price
                dust_cost += remainder*price
                risk.record_fill(float(fee_equivalent))
                if sell:
                    require(0 < qty <= units, "Short sale")
                    port.sell(port.units if qty == units else float(qty), float(price), float(qfee/gross), 0)
                    units -= qty
                    cash += gross-qfee
                    if units:
                        partial += 1
                    else:
                        cycles.append(cash-entered_cash)
                        durations.append(j-opened)
                        held = opened = due = entered_cash = trigger = None
                else:
                    require(held is None and gross+qfee <= debit and net > 0
                            and net+bfee+remainder == qty, "Invalid purchase")
                    port.buy(float(gross), float(gross/net), float(qfee/gross), 0)
                    entered_cash, held, units, opened, due, trigger = cash, s, net, j, j+12, "time"
                    cash -= gross+qfee
                    if remainder:
                        dust[s] = dust.get(s,D(0))+remainder
                require(cash >= 10 and units >= 0 and abs(port.cash-float(cash)) < 1e-7
                        and abs(port.units-float(units)) < 1e-7, "Portfolio mismatch")
                fills.append({**attempt, "units":str(qty), "reference":str(reference),
                              "price":str(price), "gross":str(gross), "fee":str(qfee or bfee),
                              "fee_asset":s[:-4] if bfee else "USDT", "residual":str(remainder),
                              "remaining":str(units), "cash":str(cash)})
        if held:
            b = markets[held][j]
            for ticks in (b.high,b.low,b.close):
                equity = cash + h.liquidation(ticks, rules[held], factor, units)
                mark(t+h.HOUR-1, equity)
            if risk.halt_reason and j+1+delay < due:
                due, trigger = j+1+delay, "risk"
        else:
            equity = cash
            mark(t+h.HOUR-1, equity)
        if (t+h.HOUR)%86400 == 0:
            daily.append(float(equity))

    fees = quote_fees+base_cost
    require(len(daily)*24 == end-start and cash == h.START+gross_move-adverse-fees-dust_cost,
            "Unreconciled cash or calendar grid")
    require(h.START+sum(cycles) == (entered_cash if held else cash), "Cycle mismatch")
    if not held:
        require(abs(port.realized_pnl-float(sum(cycles))) < 1e-7, "Net mismatch")
    controls = {s:p.hold(seq,rules[s],precision[s],start,end,factor,currency,delay)
                for s,seq in markets.items()}
    holds = {s:x[0] for s,x in controls.items()}
    residual = sum((q*markets[s][end-1].close/h.SCALE for s,q in dust.items()), D(0))
    comparisons = GUARD_COMPARISONS if style == "guarded" else COMPARISONS
    return {**performance(daily,cycles,dd,holds,risk.halt_reason,held,comparisons),
            "start":p.spot.iso(ref[start].t), "end_exclusive":p.spot.iso(ref[end-1].t+h.HOUR),
            "factor":factor, "buy_fee":currency, "delay_hours":delay, "thin":thin,
            "cash":str(cash), "held":held, "units":str(units), "open_hours":end-opened if held else None,
            "inventory_mark":str(equity-cash), "gross_move":str(gross_move) if not held else None,
            "quote_fees":str(quote_fees), "base_fee_value":str(base_cost), "fees":str(fees),
            "adverse":str(adverse), "dust_cost":str(dust_cost), "dust":{s:str(v) for s,v in dust.items()},
            "residual_gross_mark":str(residual), "halt":risk.halt_reason, "halt_utc":halt_time,
            "hold_end":holds, "hold_dust":{s:x[1] for s,x in controls.items()}, "daily_equity":daily,
            "cycles":list(map(str,cycles)), "fills":fills, "rejections":rejected, "signals":signals,
            "partial_sales":partial, "holding_hours":durations}


def verify_control(current, original):
    for key in ("cash", "units", "held", "inventory_mark", "daily_equity", "fees", "adverse",
                "fills", "signals", "cycles", "rejections", "hold_end", "halt", "halt_utc", "drawdown"):
        require(current[key] == original[key], "Baseline diverged at "+key)


def validate(markets, symbols, first, last):
    count = (h.epoch(last)-h.epoch(first))//h.HOUR
    require(tuple(sorted(markets)) == symbols, "Incorrect cohort")
    for seq in markets.values():
        require(len(seq) == count and all(
            b.t == h.epoch(first)+i*h.HOUR and b.trades > 0 and b.volume > 0 and b.quote > 0
            and 0 <= b.taker_quote <= b.quote
            and 0 < b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high
            for i,b in enumerate(seq)), "Invalid, missing or untraded hour")


def transfer_inputs(root, digest, config):
    require(digest == TRANSFER_SHA, "Unregistered transfer manifest")
    pins = json.loads(p.spot.pinned(root/"transfer.json", digest))
    expected = {f"{s}-1h-{h.month(i)}.zip{ext}" for s in TRANSFER
                for i in range(10, 35) for ext in ("", ".CHECKSUM")}
    require(set(pins) == expected, "Incorrect archive set")
    for name, item in pins.items():
        symbol = name.split("-")[0]
        require(item["url"] == "https://data.binance.vision/data/spot/monthly/klines/"
                +symbol+"/1h/"+name, "Wrong input venue")
    info = json.loads(p.spot.pinned(root/"filters.json", config["filters_sha256"]))
    symbols = [s for s in info["symbols"] if s["symbol"] in TRANSFER]
    rules = h.rules_from({"symbols":symbols}, TRANSFER)
    precision = {}
    for pair in symbols:
        places = pair["baseCommissionPrecision"]
        require(type(places) is int and 0 <= places <= 12, "Invalid fee precision")
        precision[pair["symbol"]] = D(1).scaleb(-places)
    markets = {s:[b for i in range(10,35) for b in h.archive(root, pins, s, i)] for s in TRANSFER}
    validate(markets, TRANSFER, 10, 35)
    return markets, rules, precision


def legacy_inputs(known, early):
    markets, rules, precision = p.load(known, v1.plan()["known_index_sha256"], True)
    first = v1.earlier(early, v1.EARLY_SHA)
    markets = {s:first[s]+markets[s] for s in p.SYMBOLS}
    validate(markets, p.SYMBOLS, -8, 35)
    return markets, rules, precision


def screen(paths):
    primary = paths["liquid/staged"]
    require(set(paths) == {s+"/"+e for s in SELECTORS for e in EXITS}
            and all(len(v) == len(CASES) for v in paths.values()), "Incomplete experiment")
    return (all(a["passed"] for a in primary)
            and all(primary[j]["end"] > paths[k][j]["end"]
                    for j in (0,1) for k in ("fast/whole", "fast/staged", "liquid/whole")))


def init_worker(inputs, schedules, bounds):
    global _shared
    _shared = inputs, schedules, bounds


def worker(task):
    inputs, schedules, bounds = _shared
    selector, style, case = task
    seq = next(iter(inputs[0].values()))
    start = (h.epoch(bounds[0])-seq[0].t)//h.HOUR
    account = simulate(*inputs, start, len(seq), schedules[selector], style, case)
    account["panels"] = p.prior.panels(account, bounds)
    return account


def study(known, early, transfer, digest, workers, *, exit_safety=False):
    config = plan()
    if exit_safety:
        diagnostic = json.loads(p.spot.pinned(GUARD_PLAN, GUARD_SHA))
        require(diagnostic["parent"] == config["id"], "Wrong safety protocol")
    require(type(workers) is int and 1 <= workers <= 6, "Invalid worker count")
    if transfer is None:
        require(known is not None and early is not None and digest is None, "Need legacy inputs")
        inputs = legacy_inputs(known, early)
        bounds = v1.EARLY[:-1]+v1.KNOWN
        original = json.loads(p.spot.pinned(early/"result.json", config["baseline_sha256"]))
    else:
        require(known is None and early is None and digest is not None, "Need transfer inputs")
        inputs = transfer_inputs(transfer, digest, config)
        bounds = (11,17,23,29,35)
    markets = inputs[0]
    seq = next(iter(markets.values()))
    start = (h.epoch(bounds[0])-seq[0].t)//h.HOUR
    schedules = {s:{} for s in SELECTORS}
    for i in range(start, len(seq), 6):
        pair = select(markets, i)
        for selector, symbol in pair.items():
            schedules[selector][i] = symbol
    arms = [("liquid", "guarded")] if exit_safety else [(s,e) for s in SELECTORS for e in EXITS]
    tasks = [(s,e,c) for s,e in arms for c in CASES]
    args = inputs, schedules, bounds
    if workers == 1:
        init_worker(*args)
        rows = list(map(worker, tasks))
    else:
        with ProcessPoolExecutor(workers, initializer=init_worker, initargs=args) as pool:
            rows = list(pool.map(worker, tasks))
    paths = {s+"/"+e:[] for s,e in arms}
    for (selector, style, _), result in zip(tasks, rows, strict=True):
        paths[selector+"/"+style].append(result)
    if transfer is None and not exit_safety:
        for actual, previous in zip(paths["fast/whole"], original["paths"]["fast/continuous"], strict=True):
            verify_control(actual, previous)
    changed = sum(schedules["fast"][i] != s for i,s in schedules["liquid"].items())
    return {"id":diagnostic["id"] if exit_safety else config["id"],
            "plan_sha256":GUARD_SHA if exit_safety else PLAN_SHA, "transfer_index_sha256":digest,
            "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "cohort":"legacy" if transfer is None else "transfer", "symbols":sorted(markets),
            "hours_each":len(seq), "decisions":len(schedules["fast"]), "changed_picks":changed,
            "comparisons":GUARD_COMPARISONS if exit_safety else COMPARISONS, "draws":REPS,
            "cohort_screen":False if exit_safety else screen(paths), "paths":paths,
            "scope":"POSTHOC_EXIT_SAFETY_ONLY" if exit_safety else "EXPLORATORY_HISTORICAL_SPOT_ONLY",
            "financial_decision":"NO-GO",
            "authorized_capital":0, "live_trading":"DISABLED", "actual_pnl":None,
            "qualified_days":0, "actual_cost_verified":False}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--known", type=Path)
    group.add_argument("--transfer", type=Path)
    cli.add_argument("--early", type=Path)
    cli.add_argument("--index-sha256")
    cli.add_argument("--exit-safety", action="store_true", help="Run only the post hoc remainder check")
    cli.add_argument("--workers", type=int, default=1, choices=range(1,7))
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(p.spot.ROOT) or args.out.exists():
        cli.error("Choose a new output file outside Git")
    p.spot.write(args.out, study(args.known, args.early, args.transfer, args.index_sha256,
                                 args.workers, exit_safety=args.exit_safety))
