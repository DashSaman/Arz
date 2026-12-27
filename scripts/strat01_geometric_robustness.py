#!/usr/bin/env python3
"""Independent numeric robustness diagnostic for the nine immutable Oct-13 holdout ledgers.

Research only: no market requests, no signer, no order, no new OOS data. Computes
calendar-day log equity returns and a conservative circular moving-block bootstrap
on saved derived equity marks, never promotes a financial or paper state.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path

SOURCE_COMMIT = "5aad1c1480b212caa784d570675ee9e94896de21"
BAR_SECONDS = 14_400
DAY_SECONDS = 86_400
STRATEGIES = ("mean_reversion", "momentum", "trend")
SCENARIOS = ("final_holdout", "holdout_double_cost", "holdout_gas_010")
BLOCK_DAYS = 7
REPLICATES = 20_000
SEED = 20_261_228
FAMILY_ALPHA = 0.05
PINS = {
    "reports/backtests/final_holdout_mean_reversion_closed_trades.csv": "214b9b3bccbfaf0106e9016cfc46f491542fb6da",
    "reports/backtests/final_holdout_mean_reversion_equity.csv": "3dba5bcc298c566ae6dc4647833c61705fbd62a4",
    "reports/backtests/final_holdout_momentum_closed_trades.csv": "4bd83edd7bce3c9f436497c3cb2c63e848270d0b",
    "reports/backtests/final_holdout_momentum_equity.csv": "df1017be6a6c0359ef06e20d2437a3e2a8c83d85",
    "reports/backtests/final_holdout_trend_closed_trades.csv": "2cc80386fd123420c674b6f292b947abae7a55e8",
    "reports/backtests/final_holdout_trend_equity.csv": "34c56d051425465164b8123aa19ddb178155e42a",
    "reports/backtests/holdout_double_cost_mean_reversion_closed_trades.csv": "bd3e5b4921d3251d4db1568991b5ddde2f06a39f",
    "reports/backtests/holdout_double_cost_mean_reversion_equity.csv": "894d5a087e224dbb062cca381e4ec1d46e9cec5c",
    "reports/backtests/holdout_double_cost_momentum_closed_trades.csv": "3141ca0ce3cf20830cae93e81c7c561f3a859c5e",
    "reports/backtests/holdout_double_cost_momentum_equity.csv": "ddf37105c0b9a0c0b60b3397cb9376f7c6a90e21",
    "reports/backtests/holdout_double_cost_trend_closed_trades.csv": "d4e9c7620f5f020e7c4f47738fb6e01dc850c65a",
    "reports/backtests/holdout_double_cost_trend_equity.csv": "822c653c7f400cd1f1f09ecceb7b15dc352332f0",
    "reports/backtests/holdout_gas_010_mean_reversion_closed_trades.csv": "532ab9f785890ecb46e3ecdd74681b209ceafdc1",
    "reports/backtests/holdout_gas_010_mean_reversion_equity.csv": "58f552854db8da8aefb1a447184d4047090dd3ad",
    "reports/backtests/holdout_gas_010_momentum_closed_trades.csv": "184571707a546e7aafb639e814180d731bbb9aa3",
    "reports/backtests/holdout_gas_010_momentum_equity.csv": "6135c5449a48a7935cf7820cce1f109b0f9632ba",
    "reports/backtests/holdout_gas_010_trend_closed_trades.csv": "eda93622f1e94f518f15ad1ba9cc11b3661f869b",
    "reports/backtests/holdout_gas_010_trend_equity.csv": "5ff66d1ecf9ad75eb611ca1939e1c009d76286a7",
}


def _utc(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _finite(value: str, label: str) -> float:
    try:
        n = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"INVALID_NUMBER:{label}") from exc
    if not math.isfinite(n):
        raise ValueError(f"NONFINITE_NUMBER:{label}")
    return n


def _integer(value: str, label: str) -> int:
    if type(value) is not str or not value.isascii() or not value.isdecimal():
        raise ValueError(f"INVALID_INTEGER:{label}")
    return int(value)


def read_csv(raw: bytes) -> list[dict[str, str]]:
    if len(raw) > 200_000:
        raise ValueError("CSV_SIZE_LIMIT")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    names = reader.fieldnames or []
    if not names or len(set(names)) != len(names) or not all(names):
        raise ValueError("AMBIGUOUS_CSV_HEADERS")
    rows = list(reader)
    if any(None in row or any(type(value) is not str for value in row.values()) for row in rows):
        raise ValueError("INCOMPLETE_CSV_ROW")
    return rows


def equity_marks(rows: list[dict[str, str]], interval: int = BAR_SECONDS) -> list[tuple[int, float]]:
    """Read mark-at-close data. Reject hidden gaps, halts and invalid accounting."""
    if not rows or type(interval) is not int or interval <= 0 or DAY_SECONDS % interval:
        raise ValueError("INVALID_MARK_SERIES")
    marks = []
    for row in rows:
        try:
            ts = _integer(row["ts"], "ts")
            eq = _finite(row["equity"], "equity")
            cash = _finite(row["cash"], "cash")
            units = _finite(row["units"], "units")
            position = _finite(row["position_value"], "position_value")
            # This adapter is intentionally restricted to historical simulated ledgers.
            if row["observed_at"] != "" or row["halted"] != "False":
                raise ValueError("UNSUPPORTED_OR_HALTED_MARK")
        except KeyError as exc:
            raise ValueError("MISSING_MARK_FIELD") from exc
        close = ts + interval
        if ts % interval or eq <= 0 or min(cash, units, position) < -1e-8:
            raise ValueError("INVALID_MARK_DOMAIN")
        if not math.isclose(eq, cash + position, rel_tol=1e-10, abs_tol=1e-8):
            raise ValueError("EQUITY_COMPONENT_MISMATCH")
        if marks and close - marks[-1][0] != interval:
            raise ValueError("NONCONTIGUOUS_OR_REORDERED_MARKS")
        marks.append((close, eq))
    return marks


def full_calendar_log_returns(marks: list[tuple[int, float]]) -> tuple[list[float], int, int]:
    """Use only full UTC midnight-to-midnight mark intervals, never fill missing days."""
    midnight = [(ts, value) for ts, value in marks if ts % DAY_SECONDS == 0]
    if len(midnight) < 2:
        raise ValueError("NO_COMPLETE_UTC_DAY")
    result = []
    for (a, ea), (b, eb) in zip(midnight, midnight[1:]):
        if b - a != DAY_SECONDS:
            raise ValueError("MISSING_CALENDAR_BOUNDARY")
        value = math.log(eb / ea)
        if not math.isfinite(value):
            raise ValueError("INVALID_LOG_RETURN")
        result.append(value)
    return result, midnight[0][0], midnight[-1][0]


def lower_block_geometric(returns: list[float], *, block: int = BLOCK_DAYS,
                          reps: int = REPLICATES, alpha: float = FAMILY_ALPHA / 9,
                          seed: int = SEED) -> float | None:
    """Fixed-seed circular block bootstrap lower percentile of geometric daily return.

    This is an approximate diagnostic for serial dependence, not evidence that
    model selection, source authenticity, cost completeness or fresh OOS passed.
    """
    if not returns or not all(math.isfinite(x) for x in returns):
        raise ValueError("INVALID_LOG_RETURNS")
    if type(block) is not int or type(reps) is not int or block < 2 or reps < 1000 or not 0 < alpha < .5:
        raise ValueError("INVALID_BOOTSTRAP_CONFIGURATION")
    n = len(returns)
    if n < 4 * block:
        return None
    rng = random.Random(seed)
    means = []
    for _ in range(reps):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(returns[(start+j) % n] for j in range(block))
        means.append(math.fsum(sample[:n]) / n)
    means.sort()
    # Lower order statistic, non-interpolated for a conservative percentile.
    return math.expm1(means[max(0, math.floor(alpha * (reps - 1)))])


def closed_trade_pnls(rows: list[dict[str, str]]) -> list[float]:
    result = []
    seen = set()
    for row in rows:
        try:
            entry = _integer(row["entry_ts"], "entry_ts")
            exit_ = _integer(row["exit_ts"], "exit_ts")
            pnl = _finite(row["net_pnl"], "net_pnl")
        except KeyError as exc:
            raise ValueError("MISSING_TRADE_FIELD") from exc
        identity = (entry, exit_)
        if exit_ <= entry or identity in seen:
            raise ValueError("INVALID_OR_DUPLICATED_CLOSED_TRADE")
        seen.add(identity)
        result.append(pnl)
    return result


def numeric_diagnostic(equity: bytes, closed: bytes, *, seed: int = SEED) -> dict:
    marks = equity_marks(read_csv(equity))
    logs, start, end = full_calendar_log_returns(marks)
    pnls = closed_trade_pnls(read_csv(closed))
    peak = 100.0
    dd = 0.0
    for _, value in marks:
        peak = max(peak, value)
        dd = max(dd, 1 - value / peak)
    gains = math.fsum(p for p in pnls if p > 0)
    losses = -math.fsum(p for p in pnls if p < 0)
    pf = gains / losses if losses else None
    geometric = math.expm1(math.fsum(logs)/len(logs))
    lower = lower_block_geometric(logs, seed=seed)
    full_return = marks[-1][1] / 100 - 1
    failures = []
    if full_return <= 0:
        failures.append("TOTAL_RETURN_NOT_POSITIVE")
    if geometric <= 0:
        failures.append("COMPLETE_DAY_GEOMETRIC_RETURN_NOT_POSITIVE")
    if len(pnls) < 100:
        failures.append("CLOSED_CYCLES_BELOW_100")
    if pf is None or pf < 1.5:
        failures.append("PROFIT_FACTOR_UNVERIFIED_OR_BELOW_1_5")
    if dd > .1:
        failures.append("MARKED_DRAWDOWN_OVER_10_PERCENT")
    if lower is None or lower <= 0:
        failures.append("BLOCK_LOWER_BOUND_MISSING_OR_NOT_POSITIVE")
    return {
        "saved_full_window_marked_return_pct": 100 * full_return,
        "full_utc_day_geometric_return_pct": 100 * geometric,
        "block_bootstrap_familywise_lower_pct": None if lower is None else 100 * lower,
        "complete_utc_days": len(logs),
        "first_complete_day_start_utc": _utc(start),
        "last_complete_day_end_utc": _utc(end),
        "marked_drawdown_pct": 100 * dd,
        "closed_cycles": len(pnls),
        "profit_factor": pf,
        "failed_numeric_requirements": failures,
        "numeric_diagnostic_pass": not failures,
        "fresh_independent_oos": False,
        "execution_costs_verified": False,
        "qualified_for_paper": False,
    }


def _pinned(root: Path, relative: str) -> bytes:
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("OUTSIDE_ROOT_OR_LINK")
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob != PINS[relative]:
        raise ValueError("SAVED_LEDGER_IDENTITY_MISMATCH:" + relative)
    return raw


def run(root: Path) -> dict:
    rows = []
    for i, scenario in enumerate(SCENARIOS):
        for j, strategy in enumerate(STRATEGIES):
            prefix = f"reports/backtests/{scenario}_{strategy}"
            equity = _pinned(root, f"{prefix}_equity.csv")
            closed = _pinned(root, f"{prefix}_closed_trades.csv")
            rows.append({"strategy": strategy, "scenario": scenario,
                         **numeric_diagnostic(equity, closed, seed=SEED + i*3+j)})
    return {
        "schema_version": 1,
        "source_commit": SOURCE_COMMIT,
        "scope": "PINNED_ALREADY_SEEN_DERIVED_LEDGER_DIAGNOSTIC_NOT_NEW_BACKTEST",
        "bootstrap": {"kind": "circular_moving_block_log_equity",
                      "block_days": BLOCK_DAYS, "replicates_per_scenario": REPLICATES,
                      "family_alpha": FAMILY_ALPHA, "comparisons": 9,
                      "per_scenario_alpha": FAMILY_ALPHA/9, "seed_base": SEED},
        "sources": PINS,
        "results": rows,
        "calculated_scenarios": len(rows),
        "numeric_diagnostic_passes": sum(r["numeric_diagnostic_pass"] for r in rows),
        "new_market_observations": 0,
        "genuine_prospective_days": 0,
        "qualified_candidates": 0,
        "investment_decision": "NO-GO",
        "live_trading": "DISABLED",
        "capital_authorized_usd": 0,
        "limitations": [
            "Existing derived equity files, not authenticated raw provider candles.",
            "Already-seen holdout: no new independent experiment or model selection correction beyond nine diagnostic comparisons.",
            "Approximate block percentile depends on stationarity and sample length; no guaranteed future coverage.",
            "Simulated fee scenarios do not prove executable DEX costs, latency, or fills.",
            "Complete UTC days exclude partial edge days; no absent day is treated as flat.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
