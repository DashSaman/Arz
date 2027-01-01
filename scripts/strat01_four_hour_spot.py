"""Private, read-only replay of one pinned Binance Spot minute sample. No order or network path."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics
from typing import NamedTuple
import zipfile

from scripts.strat01_coinbase_hourly_aggregate import iso, serialize

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "research/strat01/2026-12-31-four-hour-spot.json"
PLAN_SHA = "b7f1789208015bed5488093e3355dfdcec38821f2665531ed81a5ffe3126efc3"
INPUTS = PLAN.with_name(PLAN.stem + "-inputs.json")
INPUTS_SHA = "11fecf2b7467a00398366dba931cfdf4419504e590ae156076900415523804a6"
FINE_PLAN = PLAN.with_name("2026-12-31-four-hour-refinement.json")
FINE_PLAN_SHA = "c775c29138a74052bfef1be339c17942f20190354947f5e1c9f0811ae01ac237"
FINE_INPUTS = FINE_PLAN.with_name(FINE_PLAN.stem + "-inputs.json")
FINE_INPUTS_SHA = "2adc62a3636b1d3e49ff083c2286909cee8b19a714af7f7e9338966e21a32c2b"
SWITCH_PLAN = PLAN.with_name("2026-12-31-four-hour-switch.json")
SWITCH_SHA = "4a54eaa51e46670cec1efb8e19810ed6dd65f4f7fa07f349aba8d54342bba91b"
ATTRIBUTION = PLAN.with_name("2026-12-31-four-hour-attribution.json")
ATTRIBUTION_SHA = "2c9a576e59a53e789a78a6fac0da0ab415407d0486ec5aa7067b4727d89846c5"
COST_BPS = {"gross": (0, 0), "fee_only": (10, 0), "price_only": (0, 5),
            "both": (10, 5), "double": (20, 10)}
START, TARGET, MINUTES, MAX_CYCLES = 10, 18000, 240, 360
STEP = 60
SCALE = 10**8
NUM = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?")


class Bar(NamedTuple):
    t: int
    open: int
    high: int
    low: int
    close: int
    volume: int = 0
    trades: int = 0
    quote: int | None = None
    taker_quote: int | None = None


def pinned(path, expected):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError(f"Invalid source {path.name}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Source digest mismatch {path.name}")
    return raw


def ticks(value):
    if type(value) is not str or NUM.fullmatch(value) is None:
        raise ValueError("Invalid spot decimal")
    whole, _, part = value.partition(".")
    return int(whole)*SCALE + int(part.ljust(8, "0"))


def integer(value):
    if type(value) is int or (type(value) is str and re.fullmatch(r"[0-9]{1,18}", value)):
        return int(value)
    raise ValueError("Invalid time or count")


def normalize(rows, scale, as_of, step=STEP, *, with_flow=False):
    """Use exchange close inclusive in source units. Drop only the still-open tail."""
    result = []
    for i, row in enumerate(rows):
        if type(row) is not list or len(row) != 12 or scale not in (1000, 1000000):
            raise ValueError("Invalid kline layout")
        opened, closed = integer(row[0]), integer(row[6])
        t = opened // scale
        if (opened < 0 or opened % (step*scale) or closed != opened+step*scale-1
                or (result and t != result[-1].t+step) or t > as_of):
            raise ValueError("Misaligned, missing, duplicate or future minute")
        if t+step > as_of:
            if i != len(rows)-1:
                raise ValueError("Multiple unclosed rows")
            continue
        o, h, low, c, volume = map(ticks, row[1:6])
        if not (0 < low <= min(o,c) <= max(o,c) <= h and volume > 0 and integer(row[8]) > 0):
            raise ValueError("Unusable price or untraded minute")
        trades = integer(row[8])
        quote = taker_quote = None
        if with_flow:
            quote, taker_base, taker_quote = map(ticks, (row[7], row[9], row[10]))
            if not (0 < quote and taker_base <= volume and taker_quote <= quote):
                raise ValueError("Invalid spot flow totals")
            for base, amount in ((taker_base, taker_quote), (volume-taker_base, quote-taker_quote)):
                # Allow up to one quote tick of rounding per reported trade.
                if ((base == 0) != (amount == 0)
                        or not (low*base-trades*SCALE <= amount*SCALE <= h*base+trades*SCALE)):
                    raise ValueError("Spot flow outside candle range")
        result.append(Bar(t, o, h, low, c, volume, trades, quote, taker_quote))
    return result


def read_sample(root, pins, symbol, recent, *, with_flow=False):
    name = symbol + ("-recent.json" if recent else "-1m-2026-11.zip")
    ref = pins[name]
    raw = pinned(root/name, ref["sha256"])
    if recent:
        rows, scale = json.loads(raw), 1000
    else:
        checksum = name+".CHECKSUM"
        reference = pinned(root/checksum, pins[checksum]["sha256"]).decode("ascii").split()
        if reference != [ref["sha256"], name]:
            raise ValueError("Published archive checksum mismatch")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            csv_name = name[:-4]+".csv"
            if z.namelist() != [csv_name] or z.getinfo(csv_name).file_size > 16_000_000:
                raise ValueError("Unexpected archive member")
            rows = list(csv.reader(io.StringIO(z.read(csv_name).decode("ascii"))))
        scale = 1000000
    # Anchor availability before sending the request, never to the replay machine clock.
    as_of = int(datetime.fromisoformat(ref["start_utc"]).timestamp())
    if not isinstance(rows, list) or len(rows) != (1000 if recent else 43200):
        raise ValueError("Unexpected source size")
    series = normalize(rows, scale, as_of, with_flow=with_flow)
    if not series or (not recent and (series[0].t != 1793491200 or series[-1].t+STEP != 1796083200)):
        raise ValueError("Unexpected sample boundaries")
    return series, {"file":name,"input_sha256":ref["sha256"],"received_utc":ref["received_utc"],
                    "omitted_open_rows":len(rows)-len(series),
                    "age_seconds_at_receipt":round(datetime.fromisoformat(ref["received_utc"]).timestamp()
                                                   - series[-1].t - STEP, 3)}


def decisions(seq):
    # First 20 closes end at index 19. One entire extra minute passes before index 21.
    total = sum(row.close for row in seq[:19])
    rules = []
    for i in range(19, len(seq)):
        total += seq[i].close
        rules.append((i+2, seq[i].close*20 > total))
        total -= seq[i-19].close
    return rules


def replay(seq, rules, start, end):
    """Reset only for an independent challenge. Each trade uses the entire simulated balance."""
    gross, cycles, entry = 1., 0, None
    # rules[j] observes j..j+19 and acts at j+21, excluding the terminal open.
    for i, want in rules[start:end-22]:
        if want and entry is None:
            entry = seq[i].open
        elif not want and entry is not None:
            gross *= seq[i].open / entry
            cycles += 1
            entry = None
    if entry is not None:
        gross *= seq[end-1].close / entry
        cycles += 1
    return gross, cycles


def net(gross, cycles, factor):
    return after_cost(gross, cycles, factor/1000, factor/2000)


def after_cost(gross, cycles, fee, slip):
    # On a buy reserve the fee inside the cash budget. Slippage is in the price.
    cost = (1-slip)*(1-fee)/((1+slip)*(1+fee))
    return START * gross * cost**cycles


def balances(gross, cycles):
    """Same entries and exits in every scenario. Fee and price effects compound."""
    values = {key: after_cost(gross, cycles, fee/10000, slip/10000)
              for key, (fee, slip) in COST_BPS.items()}
    if not (values["gross"] >= values["price_only"] >= values["fee_only"]
            >= values["both"] >= values["double"] >= 0 and math.isfinite(values["gross"])):
        raise ArithmeticError("Cost scenarios do not reconcile")
    return values


def break_even_bps(gross, cycles):
    """Single symmetric proportional wedge per leg. No assumed real fee."""
    if (type(cycles) is not int or cycles < 0 or type(gross) not in (int, float) or not math.isfinite(gross)
            or gross <= 0 or (cycles == 0 and gross != 1)):
        raise ValueError("Invalid closed path")
    if cycles == 0 or gross < 1:
        return None
    return 10000 * math.tanh(math.log(gross) / (2 * cycles))


def attribute_sample(seq, baseline):
    """Count strict wins on overlapping starts and a fixed disjoint subset."""
    if (len(seq) < MINUTES or len(seq) != baseline["minutes"]
            or any(b.t - a.t != STEP for a, b in zip(seq, seq[1:]))
            or iso(seq[0].t) != baseline["start_utc"]):
        raise ValueError("Attribution sample does not match the baseline")
    rules = decisions(seq)
    result = {key: {"count": 0, "cash_wins": dict.fromkeys(COST_BPS, 0),
                    "cash_and_hold_wins": dict.fromkeys(COST_BPS, 0)}
              for key in ("rolling", "disjoint")}
    last_start = len(seq) - MINUTES
    for i in range(last_start + 1):
        end = i + MINUTES
        gross, cycles = replay(seq, rules, i, end)
        sma = balances(gross, cycles)
        hold = balances(seq[end-1].close / seq[i].open, 1)
        groups = ("rolling", "disjoint") if i % MINUTES == 0 else ("rolling",)
        for key in groups:
            tally = result[key]
            tally["count"] += 1
            for case, value in sma.items():
                if value > START:
                    tally["cash_wins"][case] += 1
                    tally["cash_and_hold_wins"][case] += int(value > hold[case])

    for key, start in (("last", last_start), ("continuous", 0)):
        growth, n = replay(seq, rules, start, len(seq))
        result[key] = {"cycles": n, "break_even_bps": break_even_bps(growth, n),
                       "sma": balances(growth, n), "hold": balances(seq[-1].close / seq[start].open, 1)}
    if (any(result[k]["count"] != baseline[k+"_windows"] for k in ("rolling", "disjoint"))
            or result["last"]["cycles"] != baseline["last_sma_cycles"]
            or result["continuous"]["cycles"] != baseline["continuous"]["sma_closed"]):
        raise ValueError("Window or trade counts changed")
    for case, suffix in (("both", "_1x"), ("double", "_2x")):
        if result["rolling"]["cash_wins"][case] != baseline["outcomes"]["sma"+suffix]["above_start"]:
            raise ValueError("Win count changed")
        for account in ("sma", "hold"):
            field = account + suffix
            if (not math.isclose(result["last"][account][case], baseline["outcomes"][field]["last_end"],
                                 rel_tol=1e-12)
                    or not math.isclose(result["continuous"][account][case], baseline["continuous"][field],
                                        rel_tol=1e-12)):
                raise ValueError("Ending balance changed")
    return result


def ceiling(seq, k=MAX_CYCLES):
    """Relax all intraminute paths, including repeated use of the same low/high.

    Raise every buy by R=max(high/low). No trade inside one adjusted minute
    can profit. Therefore holding cash or units, with at most one switch per
    minute, suffices for the adjusted optimum. A real path of n<=k round trips
    gains at most R**n over that optimum. Round outward on every upper operation.
    """
    if type(k) is not int or not 1 <= k <= MAX_CYCLES:
        raise ValueError("Invalid trade bound")
    r = math.nextafter(max(row.high/row.low for row in seq), math.inf)
    cash, units, low, best = 1., 0., seq[0].low, 1.
    for row in seq:
        low = min(low, row.low)
        best = max(best, row.high / low)
        old = cash
        cash = max(cash, math.nextafter(units*row.high, math.inf))
        adjusted = math.nextafter(row.low*r, 0)
        units = max(units, math.nextafter(old/adjusted, math.inf))
    return best, inflate(cash,r,k)


def inflate(cash, r, k):
    if type(k) is not int or k < 0:
        raise ValueError("Invalid power")
    power = 1.
    while k:
        if k & 1:
            power = math.nextafter(power*r, math.inf)
        r = math.nextafter(r*r, math.inf)
        k //= 2
    return math.nextafter(cash*power, math.inf)


def summary(seq, values):
    best = max(values)
    return {"best_end":best, "best_start_utc":iso(seq[values.index(best)].t),
            "worst_end":min(values), "median_end":statistics.median(values), "last_end":values[-1],
            "above_start":sum(v>START for v in values), "above_target":sum(v>TARGET for v in values),
            "disjoint_above_target":sum(v>TARGET for v in values[::MINUTES])}


def reconcile(parent, children):
    if (not children or parent.open != children[0].open or parent.close != children[-1].close
            or parent.high != max(x.high for x in children) or parent.low != min(x.low for x in children)
            or parent.volume != sum(x.volume for x in children) or parent.trades != sum(x.trades for x in children)):
        raise ValueError("Subperiods do not reconcile to parent OHLC, volume and trades")


def trade_sequence(parent, records):
    """For ties within a millisecond, require contiguous underlying exchange trade IDs."""
    begin = parent.t*1000
    events = []
    last = None
    for row in records:
        ts, group, first, final = (integer(row[k]) for k in ("T","a","f","l"))
        if ts >= begin+1000:
            break
        if ts < begin or final < first or (last and (group != last[0]+1 or first != last[1]+1 or ts < last[2])):
            raise ValueError("Reordered or missing aggregate trades")
        price, quantity = ticks(row["p"]), ticks(row["q"])
        if price <= 0 or quantity <= 0:
            raise ValueError("Empty aggregate trade")
        events.append(Bar(parent.t,price,price,price,price,quantity,final-first+1))
        last = group, final, ts
    reconcile(parent, events)
    return events


def refinements(root, seq):
    """Refine the fixed ETH sample only. Never change strategy signals or challenge boundaries."""
    pins = json.loads(pinned(FINE_INPUTS, FINE_INPUTS_SHA))
    plan = json.loads(pinned(FINE_PLAN, FINE_PLAN_SHA))
    if plan["parent_protocol_sha256"] != PLAN_SHA:
        raise ValueError("Incompatible refinement")
    result = {}
    groups = sorted(k for k in pins if k.startswith("ETHUSDT-agg-"))
    records = [row for key in groups for row in json.loads(pinned(root/key, pins[key]["sha256"]))]
    used = False
    for parent in seq:
        if parent.high*1000 < parent.low*1017:
            continue
        name = f"ETHUSDT-1s-{parent.t*1000}.json"
        seconds = normalize(json.loads(pinned(root/name,pins[name]["sha256"])),1000,parent.t+STEP,1)
        if len(seconds) != 60 or seconds[0].t != parent.t:
            raise ValueError("Incomplete seconds")
        reconcile(parent, seconds)
        expanded = []
        for second in seconds:
            if second.high*1000 >= second.low*1017:
                if used:
                    raise ValueError("Unexpected second outside fixed refinement")
                expanded.extend(trade_sequence(second, records))
                used = True
            else:
                expanded.append(second)
        reconcile(parent, expanded)
        result[parent.t] = expanded
    if not used or len(result) != 6:
        raise ValueError("Unexpected refinement coverage")
    return result


def tighten(window, parts, initial):
    if not any(row.t in parts for row in window):
        return initial
    expanded = [piece for row in window for piece in parts.get(row.t, (row,))]
    return min(initial, math.nextafter(START*ceiling(expanded)[1], math.inf))


def measure(seq, parts=None):
    if len(seq) < MINUTES or any(b.t-a.t != STEP for a,b in zip(seq,seq[1:])):
        raise ValueError("A complete continuous sample is required")
    rules = decisions(seq)
    count = len(seq)-MINUTES+1
    outcomes = {k:[] for k in ("cash","sma_1x","sma_2x","hold_1x","hold_2x")}
    single, upper, closed, tightened = [], [], [], []
    for i in range(count):
        j = i+MINUTES
        gross, cycles = replay(seq, rules, i, j)
        hold = seq[j-1].close/seq[i].open
        closed.append(cycles)
        outcomes["cash"].append(START)
        for k in (1,2):
            outcomes[f"sma_{k}x"].append(net(gross,cycles,k))
            outcomes[f"hold_{k}x"].append(net(hold,1,k))
        trip, bound = ceiling(seq[i:j])
        single.append(START*trip)
        upper.append(math.nextafter(START*bound, math.inf))
        if parts:
            tightened.append(tighten(seq[i:j], parts, upper[-1]))
        if max(x[-1] for x in outcomes.values()) > upper[-1]:
            raise ArithmeticError("Strategy exceeded the hindsight bound")
    gross, n = replay(seq, rules, 0, len(seq))
    continuous = {"sma_closed":n,"cash":START}
    for k in (1,2):
        continuous[f"sma_{k}x"] = net(gross,n,k)
        continuous[f"hold_{k}x"] = net(seq[-1].close/seq[0].open,1,k)
    return {"start_utc":iso(seq[0].t), "end_exclusive_utc":iso(seq[-1].t+STEP),
            "minutes":len(seq), "rolling_windows":count, "disjoint_windows":len(seq)//MINUTES,
            "last_window_utc":iso(seq[-MINUTES].t), "last_sma_cycles":closed[-1],
            "max_sma_cycles":max(closed), "continuous":continuous,
            "outcomes":{k:summary(seq,v) for k,v in outcomes.items()},
            "single_trip_gross_hindsight":summary(seq,single),
            "upper_360_inconclusive_if_above_target":summary(seq,upper),
            **({"refined_upper_360":summary(seq,tightened)} if parts else {})}


def switched_ceiling(pairs, k=MAX_CYCLES):
    """One budget. Relax within-slice ordering, with no profit on an adjusted churn."""
    if type(k) is not int or not 1 <= k <= MAX_CYCLES:
        raise ValueError("Invalid trade bound")
    r = math.nextafter(max(max(a.high/a.low,b.high/b.low) for a,b in pairs), math.inf)
    cash, btc, eth = 1., 0., 0.
    for a,b in pairs:
        cash = max(cash, math.nextafter(btc*a.high,math.inf), math.nextafter(eth*b.high,math.inf))
        btc = max(btc, math.nextafter(cash/math.nextafter(a.low*r,0),math.inf))
        eth = max(eth, math.nextafter(cash/math.nextafter(b.low*r,0),math.inf))
    return math.nextafter(START*inflate(cash,r,k),math.inf)


def shared_windows(left, right, parts):
    if (len(left) < MINUTES or len(left) != len(right)
            or any(a.t != b.t or a.t != left[0].t+i*STEP for i,(a,b) in enumerate(zip(left,right)))):
        raise ValueError("Cross-market timing mismatch")
    pairs = [(a, sub) for a,b in zip(left,right) for sub in parts.get(b.t,(b,))]
    offsets = [0]
    for b in right:
        offsets.append(offsets[-1]+len(parts.get(b.t,(b,))))
    values = [switched_ceiling(pairs[start:end]) for start,end in zip(offsets,offsets[MINUTES:])]
    return {"rolling_windows":len(values),"disjoint_windows":len(left)//MINUTES,
            "upper_360_inconclusive_if_above_target":summary(left,values)}


def switching(root):
    plan = json.loads(pinned(SWITCH_PLAN,SWITCH_SHA))
    report = json.loads(pinned(root/"spot-refined.json",plan["parent_result_sha256"]))
    pins = json.loads(pinned(INPUTS,INPUTS_SHA))
    shared = {}
    for recent in (False,True):
        btc,_ = read_sample(root,pins,"BTCUSDT",recent)
        eth,_ = read_sample(root,pins,"ETHUSDT",recent)
        parts = {} if recent else refinements(root,eth)
        shared["recent" if recent else "2026-11"] = shared_windows(btc,eth,parts)
    return {**report,"switch_plan_sha256":SWITCH_SHA,"shared_budget_upper_bounds":shared}


def attribution(root):
    plan = json.loads(pinned(ATTRIBUTION, ATTRIBUTION_SHA))
    parent = json.loads(pinned(root/"spot-replay.json", plan["parent_result_sha256"]))
    pins = json.loads(pinned(INPUTS, INPUTS_SHA))
    samples = {}
    for symbol in json.loads(pinned(PLAN, PLAN_SHA))["symbols"]:
        for recent in (False, True):
            seq, meta = read_sample(root, pins, symbol, recent)
            name = meta["file"]
            samples[name] = attribute_sample(seq, parent["samples"][name])
    return {**parent, "samples": samples, "scope": "POST_HOC_FIXED_PATH_COST_DIAGNOSTIC_ONLY",
            "diagnostic": plan["id"], "diagnostic_sha256": ATTRIBUTION_SHA,
            "parent_result_sha256": plan["parent_result_sha256"], "fee_and_price_bps_per_leg": COST_BPS}


def run(root, refine=False):
    plan = json.loads(pinned(PLAN, PLAN_SHA))
    pins = json.loads(pinned(INPUTS, INPUTS_SHA))
    samples = {}
    for symbol in plan["symbols"]:
        for recent in (False, True):
            series, info = read_sample(root, pins, symbol, recent)
            parts = refinements(root, series) if refine and symbol == "ETHUSDT" and not recent else None
            samples[info["file"]] = {**info, **measure(series, parts)}
    return {"protocol":plan["id"], "protocol_sha256":PLAN_SHA, "manifest_sha256":INPUTS_SHA,
            "venue":"BINANCE_SPOT", "currency":"USDT", "start":START, "target_exclusive":TARGET,
            **({"refinement_sha256":FINE_PLAN_SHA, "refinement_inputs_sha256":FINE_INPUTS_SHA} if refine else {}),
            "scope":"OVERLAPPING_HISTORICAL_CHALLENGES_AND_HINDSIGHT_BOUNDS_ONLY",
            "samples":samples, "paper_days":0, "actual_net_pnl":None, "actual_cost_verified":False,
            "financial_decision":"NO-GO", "live_trading":"DISABLED", "authorized_capital":0}


def write(output, result):
    data = serialize(result).encode("utf-8")
    with output.open("xb") as f:
        f.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-inputs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--refine", action="store_true", help="Check finer pinned ETH timestamps")
    mode.add_argument("--switch", action="store_true", help="Use spot-refined.json and both markets")
    mode.add_argument("--attribute", action="store_true", help="Explain costs using spot-replay.json and the pinned minutes")
    args = parser.parse_args()
    if args.attribute:
        result = attribution(args.private_inputs)
    elif args.switch:
        result = switching(args.private_inputs)
    else:
        result = run(args.private_inputs, args.refine)
    write(args.out, result)
