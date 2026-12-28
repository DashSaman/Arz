#!/usr/bin/env python3
"""Frozen offline comparative replay of slower, risk-sized rules.

All fills and fees are assumptions; no funds, network, wallet, live or approval.
Distinct data provenance for each report; prior-known mirror is NOT DEX.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from dataclasses import dataclass
from pathlib import Path

try:
    from scripts import strat01_historical_compounding as legacy
except ImportError:
    import strat01_historical_compounding as legacy

ASSETS, STEP, DAY, WARMUP = legacy.ASSETS, legacy.STEP, legacy.DAY, legacy.WARMUP
INITIAL, CAP, FRACTION, RESERVE, MIN_NOTIONAL = 100.0, 20.0, 0.20, 10.0, 5.0
SOFT_DD, HARD_DD = 0.08, 0.10
TARGET_DAILY_VOL, DAILY_VOL_FLOOR = 0.004, 0.01
STRATEGIES = ("fast_control_12_48", "slow_daily_hysteresis", "slow_daily_vol", "slow_dual_daily_vol")
COSTS = dict(legacy.COSTS)
BLOCKS = (7, 30)
REPS = 20_000
SEED = 20261228
ATTEMPTS = legacy.WINDOW_COUNT * len(STRATEGIES) * len(COSTS)
MULTIPLICITY = ATTEMPTS * len(BLOCKS)
ID = "ARZ-COST-AWARE-STRATEGY-IMPROVEMENT-2026-12-28-V1"
PROTOCOL_SHA = "0c7cd222eaadfca23af150775e16527a98877798787283b74040d2fcc92c8f34"
PROXY_SHA = "c7caace04fb3dcc952a53e04a4c90b10e4c9381af031ae295531c9fae46707f0"
LEGACY_SHA = "6f690e1fd919a20841060d8fcb4c8af0a49d9702fe97a74312d1a0c8c4917b19"
PROTOCOL_PATH = Path(__file__).resolve().parents[1] / "research/strat01/2026-12-28-cost-aware-strategy-improvement-protocol.json"


@dataclass(frozen=True)
class Order:
    side: str
    asset: str
    signal_ts: int
    fraction: float = 0.0


def is_daily(strategy):
    if strategy not in STRATEGIES:
        raise ValueError("Unregistered strategy")
    return strategy != STRATEGIES[0]


def prior_daily_vol(closes):
    """Last 31 completed 4h history points six bars apart, UTC midnights."""
    points = closes[-181::6]
    if len(points) != 31 or not all(math.isfinite(x) and x > 0 for x in points):
        raise ValueError("Need 31 positive daily closes")
    logs = [math.log(b / a) for a, b in zip(points, points[1:])]
    return statistics.pstdev(logs)


def budget_fraction(strategy, closes):
    return min(FRACTION, TARGET_DAILY_VOL / max(DAILY_VOL_FLOOR, prior_daily_vol(closes))) if strategy in STRATEGIES[2:] else FRACTION


def target_asset(strategy, history, holding):
    """All history ends at decision boundary; no future/current OHLC enters score."""
    is_daily(strategy)
    strengths = {}
    for asset in ASSETS:
        c = history[asset]
        if len(c) != WARMUP:
            raise ValueError("Require exact warmup history")
        fast, slow = (30, 120) if is_daily(strategy) else (12, 48)
        score = statistics.fmean(c[-fast:]) / statistics.fmean(c[-slow:]) - 1
        threshold = 0.01 if is_daily(strategy) and asset != holding else 0.0
        eligible = score > threshold
        if strategy == "slow_dual_daily_vol":
            momentum = c[-1] / c[-121] - 1.0
            eligible = eligible and momentum > (0.0 if asset == holding else 0.02)
        strengths[asset] = score if eligible else None
    if holding is not None:
        return holding if strengths[holding] is not None else None
    candidates = [a for a in ASSETS if strengths[a] is not None]
    return max(candidates, key=lambda a: (strengths[a], -ASSETS.index(a))) if candidates else None


def block_lower(logs, block, reps=REPS):
    if block not in BLOCKS or type(reps) is not int or reps < 1:
        raise ValueError("Invalid bootstrap parameters")
    n = len(logs)
    if n < 4 * block:
        return None, None
    if not all(math.isfinite(x) for x in logs):
        raise ValueError("Nonfinite daily log returns")
    q, rem = divmod(n, block)
    wrapped = logs + logs[:block-1]
    full = [sum(wrapped[i:i+block]) for i in range(n)]
    partial = [sum(wrapped[i:i+rem]) for i in range(n)] if rem else ()
    rng = random.Random(SEED)
    values = []
    for _ in range(reps):
        total = sum(rng.choices(full, k=q))
        if rem:
            total += rng.choice(partial)
        values.append(total/n)
    values.sort()
    def lower(alpha):
        idx = max(0, math.floor(alpha * (reps+1))-1)
        return math.expm1(values[idx])
    return lower(0.05), lower(0.05/MULTIPLICITY)


def replay(bars, first, end, strategy, cost, *, reps=REPS, ledger=False):
    if first is None or end is None or first % DAY or end % DAY or not legacy.eligible(bars, first, end):
        raise ValueError("Require complete aligned window and warmup")
    is_daily(strategy)
    if not (0 < cost.relative < 1 and 0 < cost.fixed < CAP
            and math.isfinite(cost.relative) and math.isfinite(cost.fixed)):
        raise ValueError("Invalid positive assumed fee")
    cash = INITIAL
    holding = None
    quantity, basis = 0.0, 0.0
    entered_ts = None
    pending = None
    peak, worst_dd = INITIAL, 0.0
    stopped = False
    stop_boundary = None
    costs_paid, gross_turnover = 0.0, 0.0
    buy_count, sell_count, skipped_minimum, cancelled_risk_buy, infeasible_exit = 0, 0, 0, 0, 0
    exposure_bars = 0
    max_entry_debit = 0.0
    cycles, daily, fills, durations = [], [INITIAL], [], []
    hist = {a: [bars[a][t].close for t in range(first-WARMUP*STEP, first, STEP)] for a in ASSETS}

    def equity_at(prices):
        if holding is None:
            return cash
        gross = quantity * prices[holding]
        # Valuation is hypothetical net exit proceeds, not a fictional sell.
        return cash + max(0.0, gross - cost.fee(gross))

    def observe(value, boundary):
        nonlocal peak, worst_dd, stopped, stop_boundary
        if not math.isfinite(value) or value <= 0:
            raise ArithmeticError("Invalid account equity")
        peak = max(peak, value)
        worst_dd = max(worst_dd, 1.0-value/peak)
        if not stopped and worst_dd >= SOFT_DD:
            stopped = True
            stop_boundary = boundary

    for t in range(first, end, STEP):
        opens = {a: bars[a][t].open for a in ASSETS}
        observe(equity_at(opens), t)
        # Fill ONLY an instruction created one boundary ago. A newly observed gap
        # can cancel a buy, never liquidate a holding retroactively at that open.
        if pending is not None:
            if pending.signal_ts + STEP != t:
                raise ArithmeticError("Pending order timing")
            if pending.side == "SELL":
                if holding != pending.asset or quantity <= 0:
                    raise ArithmeticError("Exit without matching holding")
                gross = quantity * opens[holding]
                fee = cost.fee(gross)
                if gross < fee:
                    infeasible_exit += 1
                else:
                    pnl = gross-fee-basis
                    cash += gross-fee
                    costs_paid += fee
                    gross_turnover += gross
                    sell_count += 1
                    cycles.append(pnl)
                    durations.append((t-entered_ts)/STEP)
                    if ledger:
                        fills.append({"side": "SELL", "asset": holding, "signal_ts": pending.signal_ts,
                                      "ts": t, "gross": gross, "fee": fee, "cycle_pnl": pnl})
                    holding, quantity, basis, entered_ts = None, 0.0, 0.0, None
            elif pending.side == "BUY":
                if stopped:
                    cancelled_risk_buy += 1
                else:
                    if holding is not None or not 0 < pending.fraction <= FRACTION:
                        raise ArithmeticError("Invalid entry instruction")
                    debit_limit = min(CAP, pending.fraction*cash, cash-RESERVE)
                    nominal = (debit_limit-cost.fixed)/(1.0+cost.relative)
                    if nominal < MIN_NOTIONAL:
                        skipped_minimum += 1
                    else:
                        fee = cost.fee(nominal)
                        debit = nominal+fee
                        quantity = nominal/opens[pending.asset]
                        cash -= debit
                        if cash < RESERVE-1e-8 or debit > CAP+1e-8 or debit <= 0:
                            raise ArithmeticError("Research cap/reserve breached")
                        basis, entered_ts, holding = debit, t, pending.asset
                        buy_count += 1
                        costs_paid += fee
                        gross_turnover += nominal
                        max_entry_debit = max(max_entry_debit, debit)
                        if ledger:
                            fills.append({"side": "BUY", "asset": holding, "signal_ts": pending.signal_ts,
                                          "ts": t, "debit": debit, "fee": fee,
                                          "fraction_at_signal": pending.fraction})
            else:
                raise ArithmeticError("Unknown instruction")
        pending = None
        observe(equity_at(opens), t)
        # Signal based on earlier completed closes. This boundary schedules, not fills.
        if stopped:
            if holding is not None:
                pending = Order("SELL", holding, t)
        elif not is_daily(strategy) or t % DAY == 0:
            target = target_asset(strategy, hist, holding)
            if holding is not None and target != holding:
                pending = Order("SELL", holding, t)
            elif holding is None and target is not None:
                pending = Order("BUY", target, t, budget_fraction(strategy, hist[target]))
        if holding is not None:
            exposure_bars += 1
        closes = {a: bars[a][t].close for a in ASSETS}
        value = equity_at(closes)
        observe(value, t + STEP)
        if (t + STEP) % DAY == 0:
            daily.append(value)
        for a in ASSETS:
            hist[a] = (hist[a] + [closes[a]])[-WARMUP:]
    n = (end-first)//DAY
    if len(daily) != n+1 or sell_count != len(cycles) or buy_count-sell_count != (holding is not None):
        raise ArithmeticError("Calendar/cycle accounting invariant")
    logs = [math.log(b/a) for a,b in zip(daily,daily[1:])]
    if not math.isclose(sum(logs), math.log(daily[-1]/INITIAL), rel_tol=1e-10, abs_tol=1e-10):
        raise ArithmeticError("Whole-account compound identity failed")
    if not math.isclose(cash, INITIAL+sum(cycles)-(basis if holding else 0.0), rel_tol=1e-10, abs_tol=1e-8):
        raise ArithmeticError("Whole-account cash reconciliation failed")
    bounds = {}
    for block in BLOCKS:
        nominal, adjusted = block_lower(logs, block, reps)
        bounds[str(block)] = {"nominal_lower": nominal, "bonferroni_lower": adjusted}
    gains = sum(x for x in cycles if x > 0)
    losses = -sum(x for x in cycles if x < 0)
    pf = gains/losses if losses > 0 else None
    checks = {
        "closed_count_at_least_100_not_independence": len(cycles) >= 100,
        "closed_pf_at_least_1_5": pf is not None and pf >= 1.5,
        "observed_max_drawdown_at_most_10pct": worst_dd <= HARD_DD,
        "positive_geometric_daily": daily[-1] > INITIAL,
        "positive_both_adjusted_bounds": all(
            x["bonferroni_lower"] is not None and x["bonferroni_lower"] > 0 for x in bounds.values()),
    }
    result = {
        "days": n,
        "initial_account_usd": INITIAL,
        "final_exit_cost_adjusted_equity_usd": daily[-1],
        "total_account_net_return": daily[-1]/INITIAL-1.0,
        "geometric_daily_net_return": legacy.geometric(INITIAL,daily[-1],n),
        "block_lower_descriptive": bounds,
        "max_observed_open_close_drawdown": worst_dd,
        "soft_stop_triggered": stopped,
        "soft_stop_boundary_utc": legacy.utc(stop_boundary) if stop_boundary is not None else None,
        "modeled_paid_costs_usd": costs_paid,
        "gross_executed_notional_turnover_usd": gross_turnover,
        "turnover_over_initial_account_per_day": gross_turnover/INITIAL/n,
        "buy_count": buy_count,
        "sell_count": sell_count,
        "closed_position_cycles": len(cycles),
        "skipped_entry_minimum_count": skipped_minimum,
        "cancelled_risk_buys": cancelled_risk_buy,
        "infeasible_exit_count": infeasible_exit,
        "max_all_in_buy_debit_usd": max_entry_debit,
        "closed_cycle_profit_factor": pf,
        "closed_cycle_net_usd": sum(cycles),
        "mean_closed_holding_hours": statistics.fmean(durations)*STEP/3600 if durations else None,
        "fraction_scoring_bars_held": exposure_bars/(n*DAY/STEP),
        "ending_cash_usd": cash,
        "ending_open_asset": holding,
        "unfilled_terminal_instruction": pending.side if pending else None,
        "cash_benchmark_return": 0.0,
        "numeric_proxy_threshold_diagnostics": checks,
        "all_numeric_diagnostics_pass": all(checks.values()),
        "daily_marks_sha256": legacy.sha256(json.dumps(daily, separators=(",", ":"), allow_nan=False).encode()),
    }
    if ledger:
        result["fill_ledger"] = fills
        result["daily_marks"] = daily
    return result


def frozen_input_receipt(manifest, manifest_sha, native_protocol):
    if manifest["dataset_class"] == "CEX_PROXY":
        if native_protocol is not None or manifest["csv_sha256"] != PROXY_SHA:
            raise ValueError("Prior-known frozen proxy input only")
        return {"source_data_class": "CEX_PROXY", "native_protocol_sha256": None}
    if manifest["dataset_class"] != "BASE_DEX_CANDLES_UNVERIFIED" or native_protocol is None:
        raise ValueError("Authentic native candle source requires separately frozen input receipt")
    raw = native_protocol.read_bytes()
    receipt = legacy.strict_json(raw)
    fields = {"schema_version", "parent_protocol_sha256", "classification", "data_csv_sha256", "data_manifest_sha256",
              "source_and_coverage_note", "freeze_before_new_outcomes", "verified_execution_costs", "fresh_oos_verified"}
    if not isinstance(receipt,dict) or set(receipt) != fields or type(receipt["schema_version"]) is not int or receipt["schema_version"] != 1:
        raise ValueError("Invalid native receipt schema")
    if not (receipt["parent_protocol_sha256"] == PROTOCOL_SHA
            and receipt["classification"] == "NATIVE_HISTORICAL_POOL_CANDLES_RESEARCH_ONLY"
            and receipt["data_csv_sha256"] == manifest["csv_sha256"]
            and receipt["data_manifest_sha256"] == manifest_sha
            and isinstance(receipt["source_and_coverage_note"], str) and receipt["source_and_coverage_note"].strip()
            and receipt["freeze_before_new_outcomes"] is True
            and receipt["verified_execution_costs"] is False
            and receipt["fresh_oos_verified"] is False):
        raise ValueError("Native receipt provenance/identity not consistent")
    return {"source_data_class": manifest["dataset_class"], "native_protocol_sha256": legacy.sha256(raw)}


def run(csv_path, manifest_path, protocol_path=PROTOCOL_PATH, native_protocol=None):
    if legacy.sha256(protocol_path.read_bytes()) != PROTOCOL_SHA:
        raise ValueError("Frozen protocol checksum mismatch")
    if legacy.sha256(Path(legacy.__file__).read_bytes()) != LEGACY_SHA:
        raise ValueError("Prior loader/fixed windows changed")
    bars, manifest, manifest_sha = legacy.load_dataset(csv_path, manifest_path)
    scope = frozen_input_receipt(manifest, manifest_sha, native_protocol)
    rows = []
    for window in legacy.windows(bars):
        start,end = window["start"],window["end"]
        ok = legacy.eligible(bars,start,end)
        # Same-window/cost control for all candidates. Cash benchmark is exact zero.
        control_by_cost = {}
        for strategy in STRATEGIES:
            for name,(relative,fixed) in COSTS.items():
                row = {
                    "window": window["id"], "strategy": strategy, "cost": name,
                    "start_utc_inclusive": legacy.utc(start) if start is not None else None,
                    "end_utc_exclusive": legacy.utc(end) if end is not None else None,
                    "window_selection": window["selection"],
                    "assumed_relative_cost_per_leg": relative, "assumed_fixed_usd_per_leg": fixed,
                    "status": "CONDITIONAL_CANDLE_REPLAY_DIAGNOSTIC" if ok else "SKIPPED_INSUFFICIENT_COMPLETE_DATA",
                }
                if ok:
                    result = replay(bars,start,end,strategy,legacy.Cost(relative,fixed))
                    if strategy == STRATEGIES[0]:
                        control_by_cost[name] = result
                    control = control_by_cost[name]
                    row.update(result)
                    row["matched_fast_control_deltas"] = {
                        k: result[k]-control[k] for k in (
                            "geometric_daily_net_return", "total_account_net_return",
                            "max_observed_open_close_drawdown", "gross_executed_notional_turnover_usd",
                            "modeled_paid_costs_usd", "closed_position_cycles")
                    }
                rows.append(row)
    if len(rows) != ATTEMPTS:
        raise ArithmeticError("Incomplete fixed family")
    completed = [r for r in rows if r["status"] == "CONDITIONAL_CANDLE_REPLAY_DIAGNOSTIC"]
    by_key = {(r["strategy"],r["window"],r["cost"]):r for r in completed}
    consistency = {}
    years = ["YEAR_"+str(y) for y in range(2021,2026)]
    for strategy in STRATEGIES:
        c = {"annual_folds": {}}
        for name in COSTS:
            annual = [by_key.get((strategy,year,name)) for year in years]
            c["annual_folds"][name] = {
                "available": sum(r is not None for r in annual),
                "positive": sum(r is not None and r["geometric_daily_net_return"] > 0 for r in annual),
                "negative": sum(r is not None and r["geometric_daily_net_return"] < 0 for r in annual),
                "zero": sum(r is not None and r["geometric_daily_net_return"] == 0 for r in annual),
            }
        applicable = sorted({r["window"] for r in completed if r["strategy"] == strategy})
        c["both_mid_stress_positive_windows"] = sum(
            by_key[(strategy,w,"mid")]["geometric_daily_net_return"] > 0 and
            by_key[(strategy,w,"stress")]["geometric_daily_net_return"] > 0
            for w in applicable)
        c["both_mid_stress_all_numeric_pass_windows"] = sum(
            by_key[(strategy,w,"mid")]["all_numeric_diagnostics_pass"] and
            by_key[(strategy,w,"stress")]["all_numeric_diagnostics_pass"]
            for w in applicable)
        consistency[strategy] = c
    return {
        "schema_version": 1, "protocol": ID, "frozen_protocol_sha256": PROTOCOL_SHA,
        "implementation_sha256": legacy.sha256(Path(__file__).read_bytes()),
        "prior_loader_sha256": LEGACY_SHA, "manifest_sha256": manifest_sha, "dataset_manifest": manifest,
        **scope, "per_asset_bar_counts": {a: len(bars[a]) for a in ASSETS},
        "bootstrap": {"block_days":list(BLOCKS), "replications_each":REPS, "seed":SEED,
                      "comparisons_including_skips":MULTIPLICITY, "adjusted_tail_alpha":0.05/MULTIPLICITY,
                      "actual_replications":sum(
                          REPS for r in completed for b in BLOCKS if r["block_lower_descriptive"][str(b)]["bonferroni_lower"] is not None)},
        "expected_attempts": ATTEMPTS, "completed_attempts": len(completed),
        "skipped_attempts": ATTEMPTS-len(completed),
        "completed_positive": sum(r["geometric_daily_net_return"]>0 for r in completed),
        "completed_negative": sum(r["geometric_daily_net_return"]<0 for r in completed),
        "completed_zero": sum(r["geometric_daily_net_return"]==0 for r in completed),
        "completed_all_numeric_pass": sum(r["all_numeric_diagnostics_pass"] for r in completed),
        "diagnostic_consistency": consistency, "all_attempts": rows,
        "financial_decision": "NO_GO", "live_trading":"DISABLED",
        "authorized_capital_usd": 0, "profitability_proved": False,
        "verified_source_execution_costs": False, "fresh_untouched_oos_verified": False,
        "independent_closed_cycles_verified": False, "qualified_prospective_days": 0,
        "limitations": [
            "The historical outcome is a candle model with an extra four-hour delay and assumed costs, never a measured executable quote or a wallet fill.",
            "Inputs may be prior-known CEX proxy or authentic historical pool candles under a separate frozen receipt; neither verifies execution costs nor an untouched out-of-sample holdout.",
            "A stop lock can trigger at 8% but gaps/interbar unseen lows may be worse than 10%; an infeasible exit remains marked. No claim of intrabar maximum drawdown.",
            "Annual and overlapping periods are retrospective, reset portfolios, and not independent or train/test folds. No tuning or selection; no prospective significance proof.",
            "$20 caps all-in BUY debit; appreciated gross sale can exceed $20. The cap may limit reinvestment. All calendar days, including no-trade days, count.",
            "Block tails are descriptive under resampling assumptions with sparse adjusted-tail resolution and nonstationarity."
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=PROTOCOL_PATH)
    parser.add_argument("--native-protocol", type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    inputs=[args.csv,args.manifest,args.protocol]+([args.native_protocol] if args.native_protocol else [])
    if args.out.exists() or any(args.out.resolve()==p.resolve() for p in inputs):
        parser.error("--out must be a new separate file")
    report=run(args.csv,args.manifest,args.protocol,args.native_protocol)
    with args.out.open("x", encoding="utf-8") as fh:
        json.dump(report,fh,indent=2,allow_nan=False)
        fh.write("\n")


if __name__=="__main__":
    main()
