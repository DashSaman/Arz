"""Replay a single preregistered veto on pinned Base opportunities, offline only."""
from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import statistics

from arz.accounting import Portfolio
from arz.config import Config
from arz.risk import Risk
from scripts import mission03_quant_reaudit as ledger
from scripts import strat01_geometric_robustness as stats

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "research/strat01/2026-12-31-trend-confirmation.json"
PIN = "f5f66dbba24b72ff1af4435702deaac03b5f73cf2c6217c590f659866da5d6d5"
STEP = stats.BAR_SECONDS


def read_pin(path, expected):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 5_000_000:
        raise ValueError(f"Invalid report source: {path.name}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Saved source changed: {path.name}")
    return raw


def confirmed(trend, entry, min_order):
    """The shadow bar starting t-8h was already closed at t-4h."""
    observed = trend.get(entry - 2*STEP)
    return observed is not None and observed >= min_order


def checked_marks(rows, trend):
    a, b = stats.equity_marks(rows), stats.equity_marks(trend)
    if [t for t, _ in a] != [t for t, _ in b]:
        raise ValueError("Misaligned trend and entry accounts")
    return {int(x["ts"]): float(x["position_value"]) for x in trend}


def hold(row, factor):
    # Recover terminal inventory value, then rescale quantity for higher entry slippage.
    if float(row["actual_notional"]) != 20 or row["liquidated_terminally"] != "False":
        raise ValueError("Unrecognized passive control")
    inventory = float(row["ending_equity"]) - 80 + float(row["entry_fees"])
    return inventory * 1.001 / (1 + factor*.001) - 20 - factor*.02


def performance(start, curve, trades):
    marks = [(start+(i+1)*STEP, v) for i, v in enumerate(curve)]
    logs, _, _ = stats.full_calendar_log_returns(marks)
    simple = list(map(math.expm1, logs))
    sigma = statistics.stdev(simple) if len(logs) >= 30 else None
    sharpe = statistics.mean(simple)*math.sqrt(365)/sigma if sigma else None
    pnl = [x[3] for x in trades]
    losses = -math.fsum(x for x in pnl if x < 0)
    bounds = {}
    for block in (7, 30):
        low = stats.lower_block_geometric(logs, block=block, alpha=.05/512)
        bounds[str(block)] = None if low is None else 100*low
    indexes = (399, 599, 799, 999) if len(curve) == 999 else (len(curve),)
    levels = [100.] + [curve[i-1] for i in indexes]
    return dict(days=len(logs), daily_pct=100*math.expm1(math.fsum(logs)/len(logs)),
                sharpe=sharpe, bounds_pct=bounds, closed_cycles=len(pnl),
                profit_factor=math.fsum(x for x in pnl if x > 0)/losses if losses else None,
                splits=[100*(b/a-1) for a, b in zip(levels, levels[1:])])


def replay(window, rows, trend, fills, config, factor, filtered, benchmark, check_reference):
    """A subset of the archived trades only. Never invent a price for a flat bar."""
    cfg = replace(config, gas_usd=config.gas_usd*factor, fee_bps=config.fee_bps*factor,
                  slippage_bps=config.slippage_bps*factor)
    risk = Risk(cfg)
    book = Portfolio(cfg.initial_capital)
    curve, trades, attempts = [], [], []
    slip = peak_dd = 0.
    by_time = {int(x["ts"]): x for x in fills}
    if len(by_time) != len(fills) or list(by_time) != sorted(by_time):
        raise ValueError("Repeated or reordered fill")
    start = int(rows[0]["ts"])
    entry = None
    shadow_open = False

    def observe(t, value):
        nonlocal peak_dd
        risk.update(t, value)
        peak_dd = max(peak_dd, 1-value/risk.peak)
        if risk.halt_reason:
            raise ValueError("Stop reached without a verified new exit quote")

    for row in rows:
        t = int(row["ts"])
        raw = by_time.pop(t, None)
        if raw:
            buy = raw["side"] == "buy"
            if (raw["side"] not in ("buy", "sell") or buy == shadow_open
                    or int(raw["signal_ts"]) + STEP != t or int(raw["bar_ts"]) != t):
                raise ValueError("Unsupported opportunity chronology")
            shadow_open = buy
            if buy:
                accept = not filtered or confirmed(trend, t, cfg.min_order)
                attempts.append([t, accept])
            else:
                accept = book.units > 0
            if accept:
                ref = float(raw["reference_price"])
                observe(t, book.equity(ref))
                price = ref * (1 + (1 if buy else -1)*cfg.slippage_bps/10000)
                notional = cfg.target_order if buy else book.units*price
                fees = notional*cfg.fee_bps/10000 + cfg.gas_usd
                # Bound volume participation by the original accepted size.
                # This is an order ceiling, never a measurement of market volume.
                ceiling = float(raw["notional"])/cfg.max_volume_fraction
                reason = risk.check(raw["side"], notional, book.cash, book.units*price, ceiling, fees)
                if reason:
                    raise ValueError("Cannot replay the archived size: " + reason)
                if buy:
                    fill = book.buy(notional, price, cfg.fee_bps/10000, cfg.gas_usd)
                    entry = t, notional+fees, price
                else:
                    fill = book.sell(book.units, price, cfg.fee_bps/10000, cfg.gas_usd)
                    trades.append([entry[0], t, entry[1], fill["realized_pnl"], entry[2]])
                    entry = None
                risk.record_fill(fees)
                slip += fill["units"] * abs(ref-price)
                if check_reference and not filtered:
                    for key in ("price", "notional", "commission", "gas", "units", "realized_pnl"):
                        if not math.isclose(fill[key], float(raw[key]), rel_tol=1e-10, abs_tol=1e-9):
                            raise ValueError("Reference fill mismatch: " + key)
        units = float(row["units"])
        if (units > 0) != shadow_open:
            raise ValueError("Position changed without a fill")
        value = book.cash
        if book.units:
            value = book.equity(float(row["position_value"])/units)
        observe(t+STEP-1, value)
        curve.append(value)
        if check_reference and not filtered and not math.isclose(value, float(row["equity"]), abs_tol=1e-9, rel_tol=0):
            raise ValueError("Reference account mismatch")
    if by_time or shadow_open or entry or not math.isclose(book.cash, 100+math.fsum(x[3] for x in trades)):
        raise ValueError("Unresolved order, boundary or cash mismatch")
    return dict(window=window, multiplier=factor, filtered=filtered, start=start,
                end=start+STEP*len(curve), curve=curve, trades=trades, attempts=attempts,
                vetoes=sum(not ok for _, ok in attempts), cash=book.cash, position=curve[-1]-book.cash,
                net_account_return_pct=100*(curve[-1]/cfg.initial_capital-1),
                max_observed_drawdown_pct=100*peak_dd, hold_pct=benchmark,
                saved_network_fees_usd=book.total_gas, saved_commission_usd=book.total_commission,
                saved_slippage_cost_usd=slip, **performance(start, curve, trades))

def run(root=ROOT):
    protocol = json.loads(read_pin(root/PROTOCOL, PIN))
    inputs = {k: read_pin(root/k, h) for k, h in protocol["inputs"].items()}
    cfg = Config.from_dict(json.loads(inputs["configs/research.json"]))
    holds = {row["case"]: row for row in stats.read_csv(inputs["reports/backtests/benchmarks.csv"])
             if row["name"] == "buy_hold_20"}
    audit = ledger.run(root)
    directory = "reports/backtests/"

    def equity(name):
        key = directory + name + "_equity.csv"
        return stats.read_csv(read_pin(root/key, audit["source_files_sha256"][key]))

    paths = []
    for window in ("full_exploratory", "final_holdout"):
        trend_rows = equity(window+"_trend")
        for factor in (1, 2):
            case = "holdout_double_cost" if window == "final_holdout" and factor == 2 else window
            stem = root/directory/(case+"_mean_reversion")
            rows = equity(case+"_mean_reversion")
            trend = checked_marks(rows, trend_rows)
            fills = stats.read_csv(read_pin(Path(str(stem)+"_fills.csv"), protocol["fills"][case]))
            if Path(str(stem)+"_events.csv").read_bytes() != b"no_records\n":
                raise ValueError("Nonempty or ambiguous attempt history")
            if len(rows) != (999 if window == "full_exploratory" else 200):
                raise ValueError("Unexpected account window")
            benchmark = hold(holds[window], factor)
            if window == "final_holdout" and abs(benchmark - 100*float(holds[case]["net_return"])) > 1e-8:
                raise ValueError("Stressed passive account mismatch")
            for filtered in (False, True):
                path = replay(window, rows, trend, fills, cfg, factor, filtered, benchmark,
                              check_reference=factor == 1 or window == "final_holdout")
                if not filtered:
                    reference = path["net_account_return_pct"]
                path["gates"] = {
                    "positive_vs_cash": path["net_account_return_pct"] > 0 and path["daily_pct"] > 0,
                    "beats_hold": path["net_account_return_pct"] > benchmark,
                    "beats_unfiltered": filtered and path["net_account_return_pct"] > reference,
                    "closed_100": path["closed_cycles"] >= 100,
                    "pf_1_5": path["profit_factor"] is not None and path["profit_factor"] >= 1.5,
                    "observed_dd_10": path["max_observed_drawdown_pct"] <= 10,
                    "positive_bounds": all(v is not None and v > 0 for v in path["bounds_pct"].values()),
                    "intrabar_and_execution_verified": False,
                }
                path["passes"] = all(path["gates"].values())
                paths.append(path)
    return dict(id=protocol["id"], protocol_sha256=PIN, paths=paths, live_trading="DISABLED",
                authorized_usd=0, financial_decision="NO-GO", paper_days=0,
                evidence="ARCHIVED_BASE_SIMULATION_SUBSET_ONLY", untouched_oos=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
