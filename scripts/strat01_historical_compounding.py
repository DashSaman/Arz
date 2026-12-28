#!/usr/bin/env python3
"""Frozen offline 4h portfolio replay; candles and assumed execution costs only.

No network, wallets, or live execution. All results remain financial NO-GO.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

STEP = 4 * 3600
DAY = 24 * 3600
WARMUP = 194
ASSETS = ("WETH", "cbBTC")
INITIAL = 100.0
LEG_CAP = 25.0  # all-in debit, including modeled buy costs
LEG_FRACTION = 0.25
CASH_FLOOR = 10.0
MIN_NOTIONAL = 5.0
DD_STOP = 0.10
STRATEGIES = ("trend_12_48", "momentum_12_2pct", "mean_reversion_24_z15", "rotation_12_positive")
COSTS = {
    "mid": (0.0015, 0.01),
    "double_mid": (0.003, 0.02),
    "stress": (0.003, 0.05),
}
BLOCK_DAYS = 7
BOOTSTRAP_REPS = 20_000
SEED = 20261228
PROTOCOL = "ARZ-HISTORICAL-COMPOUNDING-2026-12-28-V1"
MANIFEST_FIELDS = {
    "schema_version", "dataset_class", "csv_sha256", "source",
    "provenance_note", "markets", "last_complete_end_utc",
}
CLASSES = {"CEX_PROXY", "BASE_DEX_CANDLES_UNVERIFIED", "SYNTHETIC_TEST"}
MAX_PRICE = 1_000_000_000.0  # fail closed outside plausible domain
MIN_PRICE = 0.00000001
DATE = "%Y-%m-%dT%H:%M:%SZ"


def timestamp(value: str) -> int:
    if not isinstance(value, str):
        raise ValueError("UTC timestamp must be text")
    return int(datetime.strptime(value, DATE).replace(tzinfo=timezone.utc).timestamp())


def utc(value: int) -> str:
    return datetime.fromtimestamp(value, timezone.utc).strftime(DATE)


def midnight(date: str) -> int:
    return timestamp(date + "T00:00:00Z")


CUTOFF = midnight("2026-12-28")
FIXED_WINDOWS = (
    ("FULL_2018_2026", "2018-01-01", "2026-12-28"),
    ("OLD_2018_2022", "2018-01-01", "2023-01-01"),
    ("LATER_2023_2026", "2023-01-01", "2026-10-27"),
    *((f"YEAR_{year}", f"{year}-01-01", f"{year+1}-01-01") for year in range(2018, 2026)),
    ("YEAR_2026_TO_OCT27", "2026-01-01", "2026-10-27"),
    ("RECENT_AFTER_OCT26", "2026-10-27", "2026-12-28"),
    # Added based only on independently reported timestamp coverage before performance.
    ("EARLY_CONTIGUOUS_TO_2023", "2020-03-24", "2023-01-01"),
)
WINDOW_COUNT = len(FIXED_WINDOWS) + 1  # fixed family, including unavailable windows
MULTIPLICITY = WINDOW_COUNT * len(STRATEGIES) * len(COSTS)


@dataclass(frozen=True)
class Bar:
    ts: int
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Cost:
    relative: float
    fixed: float

    def fee(self, value: float) -> float:
        return value * self.relative + self.fixed


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strict_json(data: bytes):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("Duplicate JSON key")
            result[k] = v
        return result

    def invalid(_value):
        raise ValueError("Nonfinite JSON")

    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)


def load_dataset(csv_path: Path, manifest_path: Path):
    raw = csv_path.read_bytes()
    manifest_bytes = manifest_path.read_bytes()
    manifest = strict_json(manifest_bytes)
    if not isinstance(manifest, dict) or set(manifest) != MANIFEST_FIELDS:
        raise ValueError("Manifest keys do not match frozen schema")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ValueError("Unsupported manifest schema")
    if manifest["dataset_class"] not in CLASSES:
        raise ValueError("Unknown evidence class")
    if manifest["csv_sha256"] != sha256(raw):
        raise ValueError("CSV SHA-256 mismatch")
    for field in ("source", "provenance_note"):
        if not isinstance(manifest[field], str) or not manifest[field].strip():
            raise ValueError(f"Missing manifest {field}")
    markets = manifest["markets"]
    if not isinstance(markets, dict) or set(markets) != set(ASSETS):
        raise ValueError("Two explicit market identities required")
    if any(not isinstance(v, str) or not v.strip() for v in markets.values()):
        raise ValueError("Invalid market identity")
    if markets[ASSETS[0]] == markets[ASSETS[1]]:
        raise ValueError("Identical market identities")
    if manifest["dataset_class"] == "CEX_PROXY" and markets != {"WETH": "ETHUSDT", "cbBTC": "BTCUSDT"}:
        raise ValueError("Only declared ETHUSDT/BTCUSDT proxy mapping allowed")
    cutoff = timestamp(manifest["last_complete_end_utc"])
    if cutoff % STEP or cutoff > CUTOFF:
        raise ValueError("Invalid latest completed candle boundary")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
    if reader.fieldnames != ["asset", "ts", "open", "high", "low", "close"]:
        raise ValueError("CSV exact header required")
    bars: dict[str, dict[int, Bar]] = {a: {} for a in ASSETS}
    previous = {a: -1 for a in ASSETS}
    for row in reader:
        if None in row or set(row) != set(reader.fieldnames) or any(v is None for v in row.values()):
            raise ValueError("Malformed CSV row")
        a = row["asset"]
        if a not in bars:
            raise ValueError("Unknown asset")
        t = int(row["ts"])
        if str(t) != row["ts"] or t < midnight("2015-01-01") or t % STEP or t + STEP > cutoff:
            raise ValueError("Invalid, misaligned, or uncompleted candle")
        if t <= previous[a]:
            raise ValueError("Duplicate or unordered candle for asset")
        prices = [float(row[k]) for k in ("open", "high", "low", "close")]
        if not all(math.isfinite(p) and MIN_PRICE <= p <= MAX_PRICE for p in prices):
            raise ValueError("Nonfinite or out-of-domain OHLC")
        o, h, lo, c = prices
        if not lo <= min(o, c) <= max(o, c) <= h:
            raise ValueError("Impossible OHLC shape")
        bars[a][t] = Bar(t, o, h, lo, c)
        previous[a] = t
    if not all(bars.values()):
        raise ValueError("No complete asset series")
    return bars, manifest, sha256(manifest_bytes)


def windows(bars):
    """Longest common segment selected solely using timestamps, not prices."""
    common = sorted(set(bars[ASSETS[0]]) & set(bars[ASSETS[1]]))
    longest = None
    if common:
        start = prev = common[0]
        segments = []
        for t in common[1:]:
            if t != prev + STEP:
                segments.append((start, prev + STEP))
                start = t
            prev = t
        segments.append((start, prev + STEP))
        # Ties choose earliest start, fixed before data-dependent coverage.
        start, end = max(segments, key=lambda x: (x[1] - x[0], -x[0]))
        score_start = ((start + WARMUP * STEP + DAY - 1) // DAY) * DAY
        score_end = (end // DAY) * DAY
        if score_start < score_end:
            longest = (score_start, score_end)
    result = [
        {"id": key, "start": midnight(start), "end": midnight(end), "selection": "FROZEN_ABSOLUTE_UTC"}
        for key, start, end in FIXED_WINDOWS
    ]
    result.append({
        "id": "LONGEST_CONTIGUOUS_COMPLETE_UTC_DAYS",
        "start": longest[0] if longest else None,
        "end": longest[1] if longest else None,
        "selection": "TIMESTAMPS_ONLY_LONGEST_COMMON_GRID_EARLIEST_TIE_THEN_WARMUP_AND_UTC_DAY_ROUNDING",
    })
    return result


def eligible(bars, first, end):
    return first is not None and end is not None and first < end and all(
        t in bars[a] for a in ASSETS for t in range(first - WARMUP * STEP, end, STEP)
    )


def desired_asset(strategy, history, holding):
    """Only receives completed closes; fixed rules; never returns scores from the future."""
    strength = {}
    for a in ASSETS:
        c = history[a]
        if len(c) < WARMUP:
            raise ValueError("Missing signal warmup")
        if strategy == "trend_12_48":
            value = statistics.fmean(c[-12:]) / statistics.fmean(c[-48:]) - 1.0
            strength[a] = value if value > 0 else None
        elif strategy in ("momentum_12_2pct", "rotation_12_positive"):
            value = c[-1] / c[-13] - 1.0
            limit = (0.0 if a == holding else 0.02) if strategy.startswith("momentum") else 0.0
            strength[a] = value if value > limit else None
        elif strategy == "mean_reversion_24_z15":
            recent = c[-24:]
            sd = statistics.pstdev(recent)
            z = (c[-1] - statistics.fmean(recent)) / sd if sd > 0 else 0.0
            passed = z < 0 if a == holding else z <= -1.5
            strength[a] = -z if passed else None
        else:
            raise ValueError("Unknown strategy")
    # Keep an eligible incumbent except for explicit cross-asset rotation.
    if holding is not None and strategy != "rotation_12_positive":
        return holding if strength[holding] is not None else None
    candidates = [a for a in ASSETS if strength[a] is not None]
    return max(candidates, key=lambda a: (strength[a], -ASSETS.index(a))) if candidates else None


def block_lower(logs, reps=BOOTSTRAP_REPS):
    """Circular moving-block bootstrap on whole-account calendar-day logs.

    A descriptive lower bound, including conservative Bonferroni multiplicity;
    resampling cannot establish independence, stationarity or cost accuracy.
    """
    n = len(logs)
    if n < 4 * BLOCK_DAYS:
        return None, None
    if not all(math.isfinite(x) for x in logs):
        raise ValueError("Nonfinite daily log returns")
    q, remainder = divmod(n, BLOCK_DAYS)
    wrapped = logs + logs[: BLOCK_DAYS - 1]
    full = [sum(wrapped[i:i + BLOCK_DAYS]) for i in range(n)]
    partial = [sum(wrapped[i:i + remainder]) for i in range(n)] if remainder else ()
    rng = random.Random(SEED)
    values = []
    for _ in range(reps):
        total = sum(rng.choices(full, k=q))
        if remainder:
            total += rng.choice(partial)
        values.append(total / n)
    values.sort()
    # Discrete conservative empirical lower order statistic.
    def lower(alpha):
        idx = max(0, math.floor(alpha * (reps + 1)) - 1)
        return math.expm1(values[idx])
    return lower(0.05), lower(0.05 / MULTIPLICITY)


def geometric(initial, final, days):
    if not math.isfinite(initial) or not math.isfinite(final) or initial <= 0 or final <= 0 or days <= 0:
        raise ValueError("Invalid geometric return inputs")
    return math.expm1(math.log(final / initial) / days)


def replay(bars, first, end, strategy, cost, *, bootstrap_reps=BOOTSTRAP_REPS, ledger=False):
    if first % DAY or end % DAY or not eligible(bars, first, end):
        raise ValueError("Missing aligned scoring window and warmup")
    if strategy not in STRATEGIES or not (
        0 < cost.relative < 1 and 0 < cost.fixed < LEG_CAP
        and math.isfinite(cost.relative) and math.isfinite(cost.fixed)
    ):
        raise ValueError("Unsupported strategy/cost")
    cash = INITIAL
    holding = None
    quantity = 0.0
    entry_at = None
    entry_debit = 0.0
    peak = INITIAL
    worst_dd = 0.0
    stopped = False
    costs_paid = 0.0
    buy_count = sell_count = 0
    skipped_entry = 0
    cycles = []
    daily = [INITIAL]
    fill_log = []
    hist = {a: [bars[a][t].close for t in range(first - WARMUP * STEP, first, STEP)] for a in ASSETS}

    def equity_at(price):
        if holding is None:
            return cash
        gross = quantity * price[holding]
        # Include hypothetical exit cost in each mark; not a pretend realized sale.
        return cash + max(0.0, gross - cost.fee(gross))

    def observe(value):
        nonlocal peak, worst_dd, stopped
        if not math.isfinite(value) or value <= 0:
            raise ArithmeticError("Invalid marked equity")
        peak = max(peak, value)
        worst_dd = max(worst_dd, 1.0 - value / peak)
        if worst_dd >= DD_STOP:
            stopped = True  # permanent for this replay; gap can exceed the threshold

    for t in range(first, end, STEP):
        # At time t, history contains last completed close at t; no OHLC of new bar.
        target = None if stopped else desired_asset(strategy, hist, holding)
        opens = {a: bars[a][t].open for a in ASSETS}
        observe(equity_at(opens))
        # Do not liquidate at the newly observed gap using a same-open stop signal:
        # only prior-close target decides exit; fresh gap observation can veto a buy.
        exited = False
        if holding is not None and target != holding:
            gross = quantity * opens[holding]
            fee = cost.fee(gross)
            if fee > gross:
                # Exit infeasible under modeled fees; remain held, continue to mark.
                pass
            else:
                cash += gross - fee
                costs_paid += fee
                sell_count += 1
                pnl = gross - fee - entry_debit
                cycles.append(pnl)
                if ledger:
                    fill_log.append({"ts": utc(t), "signal_closed_at": utc(t), "side": "SELL", "asset": holding,
                                     "price_proxy": opens[holding], "quantity": quantity, "fee_usd": fee,
                                     "cycle_pnl_usd": pnl, "entry_at": utc(entry_at), "cash_usd": cash})
                holding = None
                quantity = 0.0
                entry_debit = 0.0
                entry_at = None
                exited = True
        # Never assume two sequential swaps execute on the identical candle open.
        if holding is None and target is not None and not exited and not stopped:
            debit_limit = min(LEG_CAP, LEG_FRACTION * cash, cash - CASH_FLOOR)
            nominal = (debit_limit - cost.fixed) / (1 + cost.relative)
            if nominal < MIN_NOTIONAL:
                skipped_entry += 1
            else:
                fee = cost.fee(nominal)
                debit = nominal + fee
                quantity = nominal / opens[target]
                cash -= debit
                if cash < CASH_FLOOR - 1e-8 or debit > LEG_CAP + 1e-8:
                    raise ArithmeticError("Portfolio cap breached")
                holding = target
                entry_at = t
                entry_debit = debit
                costs_paid += fee
                buy_count += 1
                if ledger:
                    fill_log.append({"ts": utc(t), "signal_closed_at": utc(t), "side": "BUY", "asset": holding,
                                     "price_proxy": opens[holding], "quantity": quantity, "fee_usd": fee,
                                     "debit_usd": debit, "cash_usd": cash})
        observe(equity_at(opens))
        closes = {a: bars[a][t].close for a in ASSETS}
        value = equity_at(closes)
        observe(value)
        # Score one contiguous calendar-day close mark including all no-trade days.
        if (t + STEP) % DAY == 0:
            daily.append(value)
        for a in ASSETS:
            hist[a].append(closes[a])
            # All frozen rules use at most 194 bars.
            hist[a] = hist[a][-WARMUP:]
    n = (end - first) // DAY
    if len(daily) != n + 1 or sell_count != len(cycles) or buy_count - sell_count != (holding is not None):
        raise ArithmeticError("Daily/cycle accounting invariant")
    logs = [math.log(b / a) for a, b in zip(daily, daily[1:])]
    if not math.isclose(sum(logs), math.log(daily[-1] / INITIAL), rel_tol=1e-10, abs_tol=1e-10):
        raise ArithmeticError("Compounding identity failed")
    lower, lower_adjusted = block_lower(logs, bootstrap_reps)
    gains = sum(x for x in cycles if x > 0)
    losses = -sum(x for x in cycles if x < 0)
    profit_factor = gains / losses if losses > 0 else None
    # Open-position mark can contribute to return; terminal sale not counted as closed.
    result = {
        "days": n,
        "initial_account_usd": INITIAL,
        "final_exit_cost_adjusted_account_usd": daily[-1],
        "total_account_net_return": daily[-1] / INITIAL - 1.0,
        "geometric_daily_net_return": geometric(INITIAL, daily[-1], n),
        "geometric_daily_bootstrap_lower_95_descriptive": lower,
        "geometric_daily_bootstrap_lower_bonferroni_descriptive": lower_adjusted,
        "max_observed_open_close_drawdown": worst_dd,
        "drawdown_stop_triggered": stopped,
        "modeled_paid_costs_usd": costs_paid,
        "buy_count": buy_count, "sell_count": sell_count,
        "closed_position_cycles": len(cycles),
        "skipped_entry_minimum_count": skipped_entry,
        "closed_cycle_profit_factor": profit_factor,
        "closed_cycle_net_usd": sum(cycles),
        "ending_cash_usd": cash, "ending_open_asset": holding, "ending_quantity": quantity,
        "cash_reference_return": 0.0,
        "numeric_proxy_threshold_diagnostics": {
            "closed_cycle_count_at_least_100_not_independence": len(cycles) >= 100,
            "closed_cycle_profit_factor_at_least_1_5": profit_factor is not None and profit_factor >= 1.5,
            "max_observed_drawdown_at_most_10pct": worst_dd <= DD_STOP,
            "positive_geometric_daily": daily[-1] > INITIAL,
            "positive_bonferroni_lower_descriptive": lower_adjusted is not None and lower_adjusted > 0,
        },
        "daily_exit_cost_adjusted_account_marks_usd": daily,
    }
    # Reconciliation: realized completed cycles plus any remaining cost basis.
    expected_cash = INITIAL + sum(cycles) - (entry_debit if holding else 0.0)
    if not math.isclose(cash, expected_cash, abs_tol=1e-8, rel_tol=1e-10):
        raise ArithmeticError("Cash/cycle reconciliation failed")
    if ledger:
        result["fill_ledger"] = fill_log
    return result


def market_description(bars, start, end):
    # Descriptive ex-post regime labels; nothing here is a trading feature.
    values = {a: bars[a][end-STEP].close / bars[a][start].open - 1.0 for a in ASSETS}
    avg = statistics.fmean(values.values())
    tag = "UP_GT_20PCT" if avg > 0.2 else "DOWN_LT_MINUS20PCT" if avg < -0.2 else "MIXED_OR_FLAT"
    return {"underlying_open_to_close_price_returns": values, "ex_post_equal_weight_market_label": tag}


def run(csv_path, manifest_path):
    bars, manifest, manifest_sha = load_dataset(csv_path, manifest_path)
    rows = []
    for window in windows(bars):
        start, end = window["start"], window["end"]
        ok = eligible(bars, start, end)
        market = market_description(bars, start, end) if ok else None
        for strategy in STRATEGIES:
            for name, (relative, fixed) in COSTS.items():
                row = {
                    "window": window["id"], "start_utc_inclusive": utc(start) if start is not None else None,
                    "end_utc_exclusive": utc(end) if end is not None else None, "window_selection": window["selection"],
                    "strategy": strategy, "cost": name,
                    "assumed_relative_cost_per_leg": relative, "assumed_fixed_usd_per_leg": fixed,
                    "market_regime_descriptive": market,
                    "status": "CONDITIONAL_PROXY_DIAGNOSTIC" if ok else "SKIPPED_INSUFFICIENT_COMPLETE_DATA",
                }
                if ok:
                    result = replay(bars, start, end, strategy, Cost(relative, fixed))
                    marks = result.pop("daily_exit_cost_adjusted_account_marks_usd")
                    result.pop("ending_quantity")  # aggregate public result only
                    result["daily_marks_sha256"] = sha256(json.dumps(marks, separators=(",", ":"), allow_nan=False).encode())
                    row.update(result)
                rows.append(row)
    if len(rows) != MULTIPLICITY:
        raise ArithmeticError("Protocol family incomplete")
    return {
        "schema_version": 1,
        "protocol": PROTOCOL,
        "implementation_sha256": sha256(Path(__file__).read_bytes()),
        "manifest_sha256": manifest_sha,
        "dataset_manifest": manifest,
        "dataset_loader_scope": "INTEGRITY_AND_OHLC_ONLY_NOT_INDEPENDENT_SOURCE_AUTHENTICATION",
        "dataset_class": manifest["dataset_class"],
        "asof_utc": utc(CUTOFF),
        "per_asset_bar_counts": {a: len(bars[a]) for a in ASSETS},
        "bootstrap": {"block_days": BLOCK_DAYS, "reps": BOOTSTRAP_REPS, "seed": SEED,
                      "fixed_comparisons_including_skips": MULTIPLICITY, "adjusted_tail_alpha": 0.05 / MULTIPLICITY,
                      "limitations": "Descriptive under resampling assumptions; very low adjusted empirical tail resolution; overlapping windows are not independent; no statistical promotion."},
        "all_attempts": rows,
        "completed_attempts": sum(r["status"] == "CONDITIONAL_PROXY_DIAGNOSTIC" for r in rows),
        "skipped_attempts": sum(r["status"].startswith("SKIPPED") for r in rows),
        "financial_decision": "NO_GO",
        "live_trading": "DISABLED",
        "authorized_capital_usd": 0,
        "verified_source_execution_costs": False,
        "fresh_untouched_oos_verified": False,
        "independent_closed_cycles_verified": False,
        "qualified_prospective_days": 0,
        "profitability_proved": False,
        "limitations": [
            "Proxy CEX prices are not authentic Base DEX quotes; stablecoin and asset wrappers differ.",
            "Next-open prices are timestamp-boundary proxies, not executable +60s quotes. No observed fees, spread, route, price impact, MEV, failed transactions, or delay; only assumed positive per-leg costs.",
            "Only observed candle open/close marks are used; intrabar drawdown and stop gaps may be worse.",
            "No trade- or window-count independence claim; no model selection, no inferences of future performance or recommended investment.",
            "Each window starts independently at 100; overlapping windows must never be multiplied or treated as additional independent results.",
            "$25 all-in cap matches an earlier research hypothesis, not current $20 cost-quote validation or pilot permission. Fixed leg cap constrains reinvestment; compound return is measured, not assumed unlimited allocation.",
            "Underlying market returns are descriptive regime context (not a cost-/risk-matched buy-and-hold benchmark). Cash reference is zero; no best strategy is selected.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.csv, args.manifest)
    # Refuse replacing an earlier result and preserve full negative/skip attempts.
    with args.out.open("x", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, allow_nan=False)
        fh.write("\n")


if __name__ == "__main__":
    main()
