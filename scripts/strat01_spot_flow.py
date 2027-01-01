"""Private, read-only Spot flow experiment. Never creates a paper or live order."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import statistics

from arz.accounting import Portfolio
from arz.risk import Risk
from scripts import strat01_four_hour_spot as spot
from scripts.strat01_candidate_evidence_intake import bootstrap

PLAN = spot.PLAN.with_name("2026-12-31-spot-flow.json")
PLAN_SHA = "fa5b3cff5e44eac53ce7b43df44ea7af6129fbf156f35097ff73084ff512c29d"
SYMBOLS = ("BTCUSDT", "ETHUSDT")
INITIAL = 100.0
DAY = 86400
SCALE = spot.SCALE


@dataclass(frozen=True)
class SpotLimits:
    """Only numeric constraints consumed by Risk. No DEX market identity."""
    slippage_bps: int
    max_slippage_bps: int = 50
    gas_usd: float = 0.
    max_gas_usd: float = 0.
    min_order: int = 5
    max_order: int = 25
    reserve: int = 10
    max_volume_fraction: float = .001
    max_trades_day: int = 4
    max_fees_day: int = 2
    daily_loss: float = .03
    max_drawdown: float = .08


def validate(markets):
    if set(markets) != set(SYMBOLS):
        raise ValueError("Both pinned symbols are required")
    btc, eth = (markets[k] for k in SYMBOLS)
    if len(btc) < 2 or len(btc) != len(eth) or btc[0].t % 60:
        raise ValueError("Incomplete paired sample")
    for rows in (btc, eth):
        for i, b in enumerate(rows):
            if (b.t != btc[0].t + i*60 or type(b.quote) is not int or type(b.taker_quote) is not int
                    or b.quote <= 0 or not 0 <= b.taker_quote <= b.quote
                    or not 0 < b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high):
                raise ValueError("Invalid minute, gap or missing quote flow")


def signal(markets, boundary):
    """The first unobserved index is boundary. No future OHLC or volume."""
    if boundary < 60:
        return None
    hour = markets[SYMBOLS[0]][boundary-1].t + 60
    if hour % 3600 or not 1 <= (hour % DAY)//3600 <= 19:
        return None
    qualified = []
    for symbol in SYMBOLS:
        bars = markets[symbol][boundary-60:boundary]
        if bars[-1].close >= bars[0].open:
            share = Fraction(sum(b.taker_quote for b in bars), sum(b.quote for b in bars))
            if share <= Fraction(45, 100):
                qualified.append((share, symbol))
    return min(qualified)[1] if qualified else None


def time_metrics(start, end, marks):
    """Report only uninterrupted whole UTC days. Never stitch partial samples."""
    complete = start % DAY == end % DAY == 0
    values = [INITIAL] + (marks if complete else [])
    if complete and len(marks)*DAY != end-start:
        raise ValueError("Missing daily mark")
    returns = [b/a-1 for a, b in zip(values, values[1:])]
    logs = [math.log1p(x) for x in returns]
    sd = statistics.stdev(returns) if len(returns) >= 30 else 0
    folds = []
    for i in range(0, len(returns), 10):
        j = min(i+10, len(returns))
        folds.append({"from": spot.iso(start+i*DAY), "until": spot.iso(start+j*DAY),
                      "initial": values[i], "end": values[j], "total": values[j]/values[i]-1})
    return {"days": len(returns), "daily_ending_equity": values[1:], "folds": folds,
            "daily_geometric": (values[-1]/INITIAL)**(1/len(returns))-1 if returns else None,
            "sharpe": math.sqrt(365)*statistics.fmean(returns)/sd if sd > 1e-12 else None,
            "corrected_lower": {str(b): bootstrap(logs, 244, b) for b in (7, 30)}}


def fixed_debit_check(fills, factor):
    """Reconcile complete single-fill cycles. Freeze times and quote debits.

    With nonnegative fee and adverse price, net proceeds for a debit never
    exceed debit times the exit/entry ratio. This is a fixed-path diagnostic
    only. It does not simulate changes to sizing, liquidity or future stops.
    """
    if not fills or len(fills) % 2:
        return None
    with localcontext() as ctx:
        ctx.prec = 48
        fee = Decimal(factor)/1000
        slip = fee/2
        net = gross = Decimal(100)
        for buy, sell in zip(fills[::2], fills[1::2]):
            if (buy["side"] != "buy" or sell["side"] != "sell"
                    or buy["asset"] != sell["asset"] or buy["units"] != sell["units"]):
                return None
            debit = Decimal(str(buy["debit"]))
            entry, exit_price = Decimal(str(buy["reference"])), Decimal(str(sell["reference"]))
            units = debit / (1 + fee) / (entry * (1 + slip))
            net += units * exit_price * (1 - slip) * (1 - fee) - debit
            gross += debit * (exit_price / entry - 1)
        return {"recomputed_end": float(net), "frictionless_end": float(gross)}


def account(markets, factor):
    validate(markets)
    if type(factor) is not int or factor not in (1, 2):
        raise ValueError("Unknown cost case")
    fee, slip = factor/1000, factor/2000
    limits = SpotLimits(slippage_bps=5*factor)
    risk = Risk(limits)
    wallet = Portfolio(INITIAL)
    reference = markets[SYMBOLS[0]]
    start, end = reference[0].t, reference[-1].t + 60
    equity, drawdown = INITIAL, 0.
    marks, fills, rejections, pnls, signals = [], [], [], [], []
    held = pending = due = entry_cash = halt_at = None
    buys = 0

    def observe(clock, value):
        nonlocal drawdown, halt_at
        risk.update(clock, value)
        drawdown = max(drawdown, 1-value/risk.peak)
        if risk.halt_reason and halt_at is None:
            halt_at = clock

    for i, bar in enumerate(reference):
        t = bar.t
        if risk.day != t//DAY:
            buys = 0
        # The previous mark defines the new day's opening balance. No intraday reset.
        observe(t, equity)
        if held and i >= due:
            b = markets[held][i]
            price = b.open/SCALE * (1-slip)
            units = wallet.units
            if units*price > limits.max_order:
                # A partial reduction must leave a saleable remainder.
                units = min(limits.max_order/price, units-limits.min_order/price)
            gross = units*price
            reason = risk.check("sell", gross, wallet.cash, wallet.units*price,
                                markets[held][i-1].quote/SCALE, gross*fee)
            if reason:
                rejections.append({"ts": t, "asset": held, "side": "sell", "reason": reason})
            else:
                fill = wallet.sell(units, price, fee, 0.)
                risk.record_fill(fill["commission"])
                fills.append({**fill, "asset": held, "ts": t, "reference": b.open/SCALE})
                if wallet.units == 0:
                    pnls.append(wallet.cash-entry_cash)
                    held = due = entry_cash = None

        if pending is not None and i == pending[0]:
            if held or risk.halt_reason or buys >= 2:
                raise ArithmeticError("Ineligible scheduled entry")
            _, asset = pending
            b = markets[asset][i]
            debit = min(20., wallet.cash*.2, wallet.cash-limits.reserve)
            gross = debit/(1+fee)
            price = b.open/SCALE * (1+slip)
            reason = risk.check("buy", gross, wallet.cash, 0., markets[asset][i-1].quote/SCALE, gross*fee)
            if reason:
                rejections.append({"ts": t, "asset": asset, "side": "buy", "reason": reason})
            else:
                entry_cash = wallet.cash
                fill = wallet.buy(gross, price, fee, 0.)
                risk.record_fill(fill["commission"])
                fills.append({**fill, "asset": asset, "ts": t, "signal": t-60,
                              "reference": b.open/SCALE, "debit": debit})
                buys += 1
                held, due = asset, i + 240
            pending = None

        # A completed minute is available at its end. Use the high before
        # the low for a conservative envelope. Do not trade at those extrema.
        if held:
            b = markets[held][i]
            for price in (b.high, b.low, b.close):
                equity = wallet.equity(price/SCALE * (1-slip)*(1-fee))
                observe(t+59, equity)
            if risk.halt_reason:
                due = min(due, i+2)
        else:
            equity = wallet.cash
            observe(t+59, equity)
        if (t+60) % DAY == 0:
            marks.append(equity)
        if (t+60) % 3600 == 0:
            selected = signal(markets, i+1)
            if selected:
                if held or risk.halt_reason or buys >= 2:
                    state = "BLOCKED"
                elif i+2 >= len(reference):
                    state = "UNOBSERVED_ENTRY"
                else:
                    state, pending = "SCHEDULED", (i+2, selected)
                signals.append({"ts": t+60, "asset": selected, "state": state})

    if not math.isclose(sum(pnls)+INITIAL, entry_cash if held else wallet.cash, abs_tol=1e-9):
        raise ArithmeticError("Whole-account cash mismatch")
    gains = sum(x for x in pnls if x > 0)
    losses = -sum(x for x in pnls if x < 0)
    pf = gains/losses if losses else None
    holds = {k: INITIAL-20 + 2*spot.net(seq[-1].close/seq[1].open, 1, factor)
             for k, seq in markets.items()}
    daily = time_metrics(start, end, marks)
    diagnostic = fixed_debit_check(fills, factor) if not held else None
    if diagnostic is not None and not math.isclose(diagnostic["recomputed_end"], equity, rel_tol=1e-12):
        raise ArithmeticError("Independent fixed-debit reconciliation failed")
    checks = {"net_positive": equity > INITIAL, "beats_holds": equity > max(holds.values()),
              "pf": pf is not None and pf >= 1.5, "drawdown": drawdown <= .10,
              "closed": len(pnls) >= 100,
              "bounds": all(v is not None and v > 0 for v in daily["corrected_lower"].values())}
    return {"start_utc": spot.iso(start), "end_exclusive_utc": spot.iso(end), "factor": factor,
            "initial": INITIAL, "end": equity, "cash": wallet.cash, "units": wallet.units, "held": held,
            "closed": len(pnls), "cycle_pnl": pnls, "profit_factor": pf,
            "total_return": equity/INITIAL-1, "drawdown": drawdown, "halt": risk.halt_reason,
            "halt_minute_utc": spot.iso(halt_at//60*60) if halt_at is not None else None,
            "commission": wallet.total_commission, "signals": signals, "fills": fills,
            "rejections": rejections, "hold_end": holds, **daily, "checks": checks,
            "post_hoc_fixed_debits": diagnostic, "paper_days": 0, "qualified": False}


def study(root):
    plan = json.loads(spot.pinned(PLAN, PLAN_SHA))
    pins = json.loads(spot.pinned(spot.INPUTS, spot.INPUTS_SHA))
    samples = {}
    for recent in (False, True):
        bars, inputs = {}, {}
        for symbol in SYMBOLS:
            bars[symbol], inputs[symbol] = spot.read_sample(root, pins, symbol, recent, with_flow=True)
        samples["recent" if recent else "2026-11"] = {
            "inputs": inputs, "minutes": len(bars[SYMBOLS[0]]),
            "accounts": [account(bars, f) for f in (1, 2)]}
    return {"id": plan["id"], "plan_sha256": PLAN_SHA, "manifest_sha256": spot.INPUTS_SHA,
            "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope": "BINANCE_SPOT_SEEN_HISTORY_ONLY_ASSUMED_COSTS", "currency": "USDT",
            "samples": samples, "new_independent_holdout": False, "actual_cost_verified": False,
            "actual_pnl": None, "paper_days": 0, "financial_decision": "NO-GO",
            "live_trading": "DISABLED", "authorized_capital": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-inputs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(spot.ROOT):
        parser.error("Use a new private output path outside the repository")
    spot.write(args.out, study(args.private_inputs))
