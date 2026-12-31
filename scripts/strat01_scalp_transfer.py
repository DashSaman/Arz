"""One fixed historical transfer of the four-hour challenge. No market client."""
from __future__ import annotations

import argparse
from collections import deque
import csv
from decimal import Decimal as D, ROUND_CEILING, localcontext
import hashlib
import io
import json
from pathlib import Path
import statistics
from typing import NamedTuple
import zipfile

from scripts import strat01_binance_holdout as h
from scripts import strat01_four_hour_spot as spot
from scripts import strat01_spot_scalp as scalp
from scripts.strat01_binance_holdout import require

PLAN = spot.PLAN.with_name("2026-12-31-scalp-transfer.json")
PLAN_SHA = "8aec5576e669a7ac8f7fa498465c8cc7776fbc80636f0e7fd3e3843909810200"
SYMBOLS = ("ADAUSDT", "BNBUSDT", "DOGEUSDT", "XLMUSDT")
WIDTH = 240


class Minute(NamedTuple):
    t: int
    close: int
    quote: int


def minute(row, expected):
    require(len(row) == 12 and spot.integer(row[0]) == expected * 1000
            and spot.integer(row[6]) == expected * 1000 + 59999, "Off-grid source minute")
    if spot.integer(row[8]) == 0:
        require(all(spot.ticks(row[k]) == 0 for k in (5, 7, 9, 10)), "Contradictory empty bar")
        return None
    bar, = spot.normalize([row], 1000, expected + 60, with_flow=True)
    return Minute(expected, bar.close, bar.quote)


def load(root, index_sha):
    pins = json.loads(spot.pinned(root / "grid-receipts.json", index_sha))
    names = {(s, i): f"{s}-1m-{h.month(i)}.zip" for i in range(-6, 0) for s in SYMBOLS}
    require(set(pins) == {"spot-rules.json"} | {n + suffix for n in names.values()
                                               for suffix in ("", ".CHECKSUM")}, "Index mismatch")
    info = json.loads(spot.pinned(root / "spot-rules.json", pins["spot-rules.json"]["sha256"]))
    rules = h.rules_from(info, SYMBOLS)
    markets = {s: [] for s in SYMBOLS}
    for (symbol, i), name in names.items():
        check = name + ".CHECKSUM"
        expected = spot.pinned(root / check, pins[check]["sha256"]).decode("ascii").split()
        require(expected == [pins[name]["sha256"], name], "Invalid published checksum")
        payload = spot.pinned(root / name, expected[0])
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            member = name[:-4] + ".csv"
            require(z.namelist() == [member] and z.getinfo(member).file_size <= 16000000,
                    "Unexpected ZIP member")
            rows = csv.reader(io.StringIO(z.read(member).decode("ascii")))
            first = h.epoch(i)
            markets[symbol].extend(minute(r, first + j * 60) for j, r in enumerate(rows))
            require(len(markets[symbol]) == (h.epoch(i+1) - h.epoch(-6)) // 60,
                    "Incomplete month")
    return markets, rules


def can_exit(rule, units, reference, factor):
    """Check a sale at a lower reference before buying. No future inputs or guarantee."""
    require(type(factor) is int and factor in (1, 2), "Unknown cost case")
    require(all(type(v) is D and v.is_finite() and v > 0 for v in (units, reference)),
            "Invalid sale preflight")
    price = reference * D(".9") * (1 - D(factor) / 2000) ** 2
    return h.valid_lot(rule, units, price) and units * price <= h.CAP


class ProxyMark(NamedTuple):
    """Explicit execution assumptions on a trade close, never an observed order book."""
    mid: D
    bid: D
    ask: D
    capacity: D

    @property
    def ask_qty(self):
        return self.capacity / self.ask

    @property
    def bid_qty(self):
        return self.capacity / self.bid

    def liquid(self):
        return self.capacity >= 50


def proxy(close, prior_quote, factor):
    price = D(close) / spot.SCALE
    wedge = D(factor) / 2000
    return ProxyMark(price, price * (1-wedge), price * (1+wedge),
                     D(prior_quote) / (1000 * spot.SCALE))


class Guarded(scalp.Virtual):
    def execute(self, q, rule, side):
        units, gross, fee, ok = super().execute(q, rule, side)
        if ok and side == "buy":
            ok = can_exit(rule, units, q.mid, self.factor)
        return units, gross, fee, ok


def history(data, offset, factor):
    return [{s: proxy(rows[i].close, rows[i-1].quote if i > offset else 0, factor)
             for s, rows in data.items()} for i in range(offset, offset+WIDTH+1)]


def play(ledger, marks, rules, carry):
    # Shared boundary has already been processed, including any rejected sale.
    if carry:
        require(len(ledger.equity) == WIDTH+1 and ledger.pending == ledger.held, "Invalid carry")
        ledger.equity = ledger.equity[-1:]
        ledger.entered = -1
    for i in range(int(carry), WIDTH+1):
        ledger.step(marks[:i+1], rules)


def rolling(data):
    """Upper bound. Insert and remove the very same upward-rounded ratio."""
    count = over = 0
    best = when = prev = None
    ratios = deque()
    with localcontext() as ctx:
        ctx.prec, ctx.rounding = 48, ROUND_CEILING
        product = D(10)
        for group in zip(*data.values(), strict=True):
            if None in group:
                ratios.clear()
                prev, product = None, D(10)
                continue
            if prev:
                ratio = max(D(1), max(D(b.close) / a.close for a, b in zip(prev, group)))
                ratios.append(ratio)
                product *= ratio
                if len(ratios) > WIDTH:
                    product /= ratios.popleft()
                if len(ratios) == WIDTH:
                    count += 1
                    over += product > 18000
                    if best is None or product > best:
                        best, when = product, group[0].t + 60
            prev = group
    return {"available": count, "max_upper": str(best) if count else None,
            "end_utc": spot.iso(when) if count else None, "over_target_upper": over}

def passive(marks, s, rule, factor):
    # The passive control has no interim decisions. It can fail either filter.
    hold = Guarded(factor)
    qty, buy, fee, ok = hold.execute(marks[1][s], rule, "buy")
    if not ok:
        return {"end": "10", "state": "no_entry"}
    hold.units = qty
    _, sale, charge, valid = hold.execute(marks[-1][s], rule, "sell")
    return {"end": str(10-buy-fee+sale-charge) if valid else None,
            "state": "closed" if valid else "open"}


def account(trial):
    summary = trial.summary()
    losses = -sum(x for x in trial.pnls if x < 0)
    gains = sum(x for x in trial.pnls if x > 0)
    summary.pop("equity")
    return {**summary, "mark": str(trial.equity[-1]) if trial.equity else None,
            "cash": str(trial.cash), "units": str(trial.units), "closed": len(trial.pnls),
            "profit_factor": str(gains/losses) if losses else None}


def simulate(data, rules, factor):
    windows, ends, marks_at_end = [], [], []
    path = Guarded(factor)
    full = True
    better = 0
    size = len(data[SYMBOLS[0]])
    for offset in range(0, size-WIDTH, WIDTH):
        first = h.epoch(-6) + (offset+1)*60
        unavailable = [s for s, rows in data.items() if None in rows[offset:offset+WIDTH+1]]
        if unavailable:
            full = False
            windows.append({"start": spot.iso(first), "end_if_flat": None,
                            "untraded_minute": unavailable})
            continue
        marks = history(data, offset, factor)
        trial = Guarded(factor)
        play(trial, marks, rules, False)
        holds = {s: passive(marks, s, rules[s], factor) for s in SYMBOLS}
        windows.append({"start": spot.iso(first), **account(trial), "holds": holds})
        if not trial.held:
            ends.append(trial.cash)
            better += trial.cash > 10 and all(
                v["state"] == "closed" and trial.cash > D(v["end"]) for v in holds.values())
        if full:
            previous_events = len(path.events)
            play(path, marks, rules, offset > 0)
            for event in path.events[previous_events:]:
                event["block"] = offset // WIDTH
            marks_at_end.append(str(path.equity[-1]))

    continuous = {**account(path), "blocks": len(marks_at_end), "block_marks": marks_at_end,
                  "covers_all_blocks": full}
    if not marks_at_end:
        continuous["end_if_flat"] = None
    pf = continuous["profit_factor"]
    continuous["screen_passed"] = bool(full and marks_at_end and not path.held and path.cash > 10
                                       and not path.halted and path.dd <= D(".1")
                                       and len(path.pnls) >= 100 and pf and D(pf) >= D("1.5"))
    return {"factor": factor, "continuous": continuous, "available": sum(
            "untraded_minute" not in row for row in windows), "flat_ends": len(ends),
            "wins": sum(v > 10 for v in ends), "beats_cash_and_all_holds": better,
            "median": str(statistics.median(ends)) if ends else None,
            "best": str(max(ends)) if ends else None, "windows": windows}


def study(root, index_sha):
    plan = json.loads(spot.pinned(PLAN, PLAN_SHA))
    spot.pinned(Path(scalp.__file__), plan["kernel"])
    data, rules = load(root, index_sha)
    n = len(data[SYMBOLS[0]])
    return {"id": plan["id"], "plan_sha256": PLAN_SHA, "index_sha256": index_sha,
            "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope": "BINANCE_SPOT_HISTORICAL_MODELED_ONLY", "symbols": SYMBOLS, "minutes": n,
            "untraded": {s: rows.count(None) for s, rows in data.items()},
            "tail_steps": (n-1) % WIDTH, "rolling": rolling(data),
            "results": [simulate(data, rules, f) for f in (1, 2)],
            "actual_cost_verified": False, "actual_pnl": None, "paper_days": 0,
            "live_trading": "DISABLED", "authorized_capital": 0, "financial_decision": "NO-GO"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private-inputs", required=True, type=Path)
    cli.add_argument("--index-sha256", required=True)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(spot.ROOT):
        cli.error("Use a new private file outside Git")
    spot.write(args.out, study(args.private_inputs, args.index_sha256))
