"""Paired, offline Binance Spot test of changes in asset-specific volatility."""
import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
from statistics import median

from scripts import strat01_binance_holdout as h
from scripts import strat01_participation as p
from scripts.strat01_binance_holdout import require

PLAN = h.PLAN.with_name("2026-12-31-residual-rotation.json")
PLAN_SHA = "c36383f5e3716817b3597c4105dfc9d3de7f1f733190cd2759feb18b9380aaa0"
EARLY_SHA = "46226b145d1d3357679bb493fd726358f679c8846ed5abdb7440852d376b0a6d"
SYMBOLS = p.SYMBOLS
MODELS = ("fast", "slow")
COMPARISONS = 994
EARLY = (-7, -4, 0)
KNOWN = (0, 6, 12, 18, 24, 30, 35)
CASES = (("quote", 1, 1, False), ("quote", 2, 1, False),
         ("base", 1, 1, False), ("base", 2, 1, False))
STRESS = (("quote", 1, 2, False), ("quote", 1, 1, True), ("quote", 1, 2, True))


def plan():
    config = json.loads(p.spot.pinned(PLAN, PLAN_SHA))
    require(tuple(config["symbols"]) == SYMBOLS and tuple(config["models"]) == MODELS,
            "Protocol mismatch")
    p.spot.pinned(Path(p.__file__), config["engine_sha256"])
    p.check_sources()
    return config


def earlier(root, digest):
    require(digest == EARLY_SHA, "Unregistered input manifest")
    pins = json.loads(p.spot.pinned(root/"early.json", digest))
    expected = {f"{s}-1h-{h.month(i)}.zip{suffix}" for s in SYMBOLS
                for i in range(-8, 0) for suffix in ("", ".CHECKSUM")}
    require(set(pins) == expected, "Wrong historical roster")
    for name, meta in pins.items():
        symbol = name.split("-")[0]
        require(meta["url"] == "https://data.binance.vision/data/spot/monthly/klines/"
                +symbol+"/1h/"+name, "Unexpected archive source")
    series = {s: [bar for i in range(-8, 0) for bar in h.archive(root, pins, s, i)]
              for s in SYMBOLS}
    p.validate(series, h.epoch(-8), (h.epoch(0)-h.epoch(-8))//h.HOUR)
    return series


def select(markets, boundary):
    """Return both picks or neither. Index boundary is the first unseen hour."""
    require(type(boundary) is int and boundary >= 193 and boundary % 6 == 0
            and set(markets) == set(SYMBOLS) and all(len(b) >= boundary for b in markets.values()),
            "Invalid decision boundary or markets")
    start = boundary-193
    first = markets[SYMBOLS[0]][start].t
    require((first+193*h.HOUR) % (6*h.HOUR) == 0, "Invalid UTC decision time")
    changes = []
    for s in SYMBOLS:
        bars = markets[s][start:boundary]
        require(all(x.t == first+i*h.HOUR and x.close > 0 for i,x in enumerate(bars)),
                "Gap or invalid close")
        changes.append([(y.close-x.close)/x.close for x,y in zip(bars, bars[1:])])
    common = list(map(median, zip(*changes, strict=True)))
    scores = {}
    for s, values in zip(SYMBOLS, changes, strict=True):
        if markets[s][boundary-1].close <= markets[s][boundary-25].close:
            continue
        residual = [x-y for x,y in zip(values, common, strict=True)]
        base = math.fsum(x*x for x in residual[:-24])
        up = math.fsum(x*x for x in residual[-24:] if x > 0)
        down = math.fsum(x*x for x in residual[-24:] if x < 0)
        recent = 7*(up+down)
        if recent > base > 0 and up > 2*down:
            scores[s] = recent/base
    if len(scores) < 2 or max(scores.values()) == min(scores.values()):
        return {}
    # The registered symbol ordering breaks ties alphabetically at either end.
    return {"fast": max(scores, key=scores.get), "slow": min(scores, key=scores.get)}


def beats_control(fast, slow):
    return (len(fast) in (len(CASES), len(CASES)+len(STRESS)) and len(slow) == len(CASES)
            and all(x["passed"] for x in fast)
            and all(x["end"] > y["end"] for x,y in zip(fast[:4], slow, strict=True)))


def replay(inputs, decisions, model, bounds, stress):
    markets, rules, precision = inputs
    origin = markets[SYMBOLS[0]][0].t
    start, end = ((h.epoch(k)-origin)//h.HOUR for k in (bounds[0], bounds[-1]))
    schedule = {i:pair[model] for i,pair in decisions.items() if start <= i < end}
    results = []
    for currency, factor, delay, thin in CASES + (STRESS if stress else ()):
        a = p.simulate(markets, rules, precision, start, end, schedule, factor, currency,
                       comparisons=COMPARISONS, delay=delay, thin=thin)
        a["delay_hours"], a["thin"] = delay, thin
        a["panels"] = p.prior.panels(a, bounds)
        a["residual_gross_mark"] = str(sum(
            (Decimal(qty)*markets[s][end-1].close/h.SCALE for s,qty in a["dust"].items()),
            Decimal(0)))
        results.append(a)
    return results


def study(known, early=None, digest=None):
    config = plan()
    require((early is None) == (digest is None), "Provide both earlier directory and digest")
    markets, rules, precision = p.load(known, config["known_index_sha256"], True)
    if early is None:
        # Standalone fallback when the earlier sample cannot be validated.
        spans = {"context_only": (1, *KNOWN[1:])}
        offset = 0
    else:
        older = earlier(early, digest)
        markets = {s: older[s]+markets[s] for s in SYMBOLS}
        spans = {"earlier": EARLY, "known": KNOWN, "continuous": EARLY[:-1]+KNOWN}
        offset = -8
    hours = (h.epoch(35)-h.epoch(offset))//h.HOUR
    p.validate(markets, h.epoch(offset), hours)
    start = (h.epoch(offset+1)-h.epoch(offset))//h.HOUR
    decisions = {}
    for i in range(start, hours, 6):
        pair = select(markets, i)
        if pair:
            decisions[i] = pair
    paths, checks = {}, {}
    for name, bounds in spans.items():
        for model in MODELS:
            stress = model == "fast" and name in ("earlier", "continuous")
            paths[model+"/"+name] = replay((markets, rules, precision), decisions, model,
                                          bounds, stress)
        checks[name] = beats_control(paths["fast/"+name], paths["slow/"+name])
    return {"id": config["id"], "plan_sha256": PLAN_SHA,
            "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "early_index_sha256": digest, "known_index_sha256": config["known_index_sha256"],
            "symbols": SYMBOLS, "hours_each": hours, "comparisons": COMPARISONS,
            "scope": "EXPLORATORY_HISTORICAL_SPOT_ONLY", "paths": paths,
            "span_checks": checks, "historical_screen": early is not None and all(checks.values()),
            "financial_decision": "NO-GO", "live_trading": "DISABLED", "authorized_capital": 0,
            "actual_cost_verified": False, "actual_pnl": None, "qualified_days": 0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--known", type=Path, required=True)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--early", type=Path)
    group.add_argument("--context-only", action="store_true")
    cli.add_argument("--index-sha256")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(p.spot.ROOT) or args.out.exists():
        cli.error("Choose a new private output file outside the repository")
    p.spot.write(args.out, study(args.known, args.early, args.index_sha256))
