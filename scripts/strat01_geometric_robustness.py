#!/usr/bin/env python3
"""Independent numeric robustness diagnostic for the nine immutable Oct-13 holdout ledgers.

Research only: no market requests, no signer, no order, no new OOS data. Computes
calendar-day log equity returns and a conservative circular moving-block bootstrap
on saved derived equity marks, never promotes a financial or paper state.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
import hashlib
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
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
PROTOCOL = "research/strat01/2026-12-30-base-cost-removal.json"
PROTOCOL_SHA256 = "dee31ac2f4142d615ccb4bfdb41b7b6cc5ce11bdcd63dd0fd67a6544c8c953db"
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


@contextmanager
def bootstrap_helper(backend, binary=None):
    """Build once per diagnostic unless the caller explicitly supplies a trusted build."""
    if binary is not None:
        if backend != "go" or not binary.is_file():
            raise ValueError("EXPECTED_GO_EXECUTABLE")
        yield binary.resolve(strict=True)
        return
    if backend == "python":
        yield None
        return
    if backend != "go":
        raise ValueError("UNKNOWN_BOOTSTRAP_BACKEND")
    go = shutil.which("go")
    if not go:
        raise RuntimeError("Go compiler unavailable. Select --backend python for the reference implementation.")
    env = dict(os.environ, GOTOOLCHAIN="local", GOENV="off", GOWORK="off", GOFLAGS="",
               GO111MODULE="off", GOPROXY="off", GOSUMDB="off", CGO_ENABLED="0")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("bounds.exe" if os.name == "nt" else "bounds")
        source = Path(__file__).resolve().parent / "blockbootstrap" / "main.go"
        subprocess.run([go, "build", "-o", str(exe), str(source)], check=True, env=env, timeout=120)
        yield exe


def _native_bounds(helper, returns, block, reps, ranks, rng):
    n = len(returns)
    count = reps * ((n + block - 1) // block)
    if n > 65536 or count > 4_000_000 or reps > 1_000_000:
        raise ValueError("GO_SAMPLE_LIMIT")
    if sys.implementation.name != "cpython":
        raise RuntimeError("The Go helper requires CPython's random word ordering")
    # CPython emits full 32-bit words in sequence. randrange accepts each
    # word's top n.bit_length() bits with probability >= 1/2. Bound the buffer
    # and fail on exhaustion rather than biasing a sample or changing its seed.
    words = rng.randbytes(4 * (2 * count + 16 * math.isqrt(count)))
    # All finite binary floats have power-of-two denominators. An exact common
    # scale allows rolling sums with one rounding at the same point as fsum.
    ratios = [value.as_integer_ratio() for value in returns]
    scale = max(d for _, d in ratios)
    values = [p * (scale // d) for p, d in ratios]
    header = json.dumps(dict(Values=values, Block=block, Reps=reps, Ranks=ranks)).encode()
    proc = subprocess.run([str(helper)], input=header + b"\n" + words, stdout=subprocess.PIPE,
                          check=True, timeout=60)
    reply = json.loads(proc.stdout)
    if type(reply) is not dict or reply.get("version") != 2:
        raise ValueError("INVALID_GO_PROTOCOL")
    totals = reply.get("totals")
    if (type(totals) is not list or len(totals) != len(ranks)
            or any(type(x) is not int or not min(values)*n <= x <= max(values)*n for x in totals)):
        raise ValueError("INVALID_GO_STATISTICS")
    return [math.expm1((total / scale) / n) for total in totals]


def _bounds(returns, *, block, reps, alphas, seed, helper):
    """Fixed-seed circular block bootstrap lower percentiles of geometric daily return.

    This is an approximate diagnostic for serial dependence, not evidence that
    model selection, source authenticity, cost completeness or fresh OOS passed.
    """
    if not returns or not all(math.isfinite(x) for x in returns):
        raise ValueError("INVALID_LOG_RETURNS")
    if (type(block) is not int or type(reps) is not int or block < 2 or reps < 1000
            or not alphas or any(not 0 < a < .5 for a in alphas)):
        raise ValueError("INVALID_BOOTSTRAP_CONFIGURATION")
    n = len(returns)
    if n < 4 * block:
        return [None] * len(alphas)
    rng = random.Random(seed)
    ranks = [math.floor(alpha * (reps - 1)) for alpha in alphas]
    if helper is not None:
        return _native_bounds(helper, returns, block, reps, ranks, rng)
    means = []
    for _ in range(reps):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(returns[(start+j) % n] for j in range(block))
        means.append(math.fsum(sample[:n]) / n)
    means.sort()
    # Lower order statistic, non-interpolated for a conservative percentile.
    return [math.expm1(means[rank]) for rank in ranks]


def lower_block_geometric(returns: list[float], *, block: int = BLOCK_DAYS,
                          reps: int = REPLICATES, alpha: float = FAMILY_ALPHA / 9,
                          seed: int = SEED, helper=None) -> float | None:
    return _bounds(returns, block=block, reps=reps, alphas=[alpha], seed=seed, helper=helper)[0]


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


def numeric_diagnostic(equity: bytes, closed: bytes, *, seed: int = SEED, helper=None,
                       include_cost_bound=False) -> dict:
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
    alphas = [FAMILY_ALPHA / 9]
    if include_cost_bound:
        alphas.append(FAMILY_ALPHA / 18)
    bounds = _bounds(logs, block=BLOCK_DAYS, reps=REPLICATES, alphas=alphas, seed=seed, helper=helper)
    lower = bounds[0]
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
        **({"net_lower_pct": 100 * bounds[1] if bounds[1] is not None else None}
           if include_cost_bound else {}),
    }


def _pinned(root: Path, relative: str, expected=None) -> bytes:
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("OUTSIDE_ROOT_OR_LINK")
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob != (PINS[relative] if expected is None else expected):
        raise ValueError("SAVED_LEDGER_IDENTITY_MISMATCH:" + relative)
    return raw


def _sensitivity_inputs(root):
    path = root / PROTOCOL
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("OUTSIDE_ROOT_OR_LINK")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("PROTOCOL_IDENTITY_MISMATCH")
    protocol = json.loads(raw)
    if protocol["strategies"] != list(STRATEGIES) or protocol["scenarios"] != list(SCENARIOS):
        raise ValueError("PROTOCOL_ORDER_MISMATCH")
    pins = protocol["additional_git_blobs"]
    key = "reports/backtests/benchmarks.csv"
    benchmarks = read_csv(_pinned(root, key, pins[key]))
    controls = {}
    for case in SCENARIOS:
        controls[case] = {}
        for label in ("cash_usd_accounting_reference", "buy_hold_20"):
            hits = [b for b in benchmarks if b["case"] == case and b["name"] == label]
            if len(hits) != 1:
                raise ValueError("MISSING_OR_DUPLICATED_CONTROL")
            controls[case][label] = 100 * _finite(hits[0]["net_return"], "net_return")
    return {"protocol": protocol["experiment"], "protocol_sha256": PROTOCOL_SHA256,
            "additional_git_blobs": pins, "comparisons": 18, "alpha": FAMILY_ALPHA / 18,
            "scope": "FIXED_UNITS_AT_ARCHIVED_REFERENCES_ONLY_NO_RESIZING_OR_RISK_REPLAY",
            "original_control_returns_pct": controls, "paths": []}


def _reconcile(actual, expected, label, atol=1e-9):
    if not math.isclose(actual, expected, rel_tol=1e-11, abs_tol=atol):
        raise ValueError("RECONCILIATION_FAILED:" + label)


def reference_marks(rows, fills, events, strategy):
    """Hold inventory fixed. Reconstruct net and reference cash independently."""
    if events.splitlines() != [b"no_records"]:
        raise ValueError("UNSUPPORTED_ATTEMPTS_OR_REJECTIONS")
    marks = equity_marks(rows)
    cash = reference_cash = 100.
    units = 0.
    costs = {"commission": 0., "gas": 0., "slippage": 0.}
    pos = 0
    references = []
    pool = "0xd0b53d9277642d899df5c87a3966a349a798f224"
    for row, (end, equity) in zip(rows, marks, strict=True):
        ts = end - BAR_SECONDS
        if pos < len(fills) and _integer(fills[pos]["ts"], "ts") == ts:
            fill = fills[pos]
            pos += 1
            side = fill["side"]
            if (side not in ("buy", "sell") or fill["observed_at"] != ""
                    or fill["order_id"] != f"base:{pool}:{strategy}:{ts}:{side}"
                    or _integer(fill["signal_ts"], "signal_ts") != ts - BAR_SECONDS
                    or _integer(fill["bar_ts"], "bar_ts") != ts):
                raise ValueError("UNSUPPORTED_FILL_IDENTITY_OR_TIME")
            qty, price, ref, traded, fee, gas, slip = (
                _finite(fill[key], key) for key in
                ("units", "price", "reference_price", "notional", "commission", "gas", "slippage_cost"))
            if min(qty, price, ref, traded) <= 0 or min(fee, gas, slip) < 0:
                raise ValueError("INVALID_FILL_DOMAIN")
            direction = 1 if side == "buy" else -1
            _reconcile(qty * price, traded, "notional")
            _reconcile(direction * qty * (price - ref), slip, "slippage")
            units += direction * qty
            cash -= direction * traded + fee + gas
            reference_cash -= direction * qty * ref
            if min(cash, reference_cash, units) < -1e-12:
                raise ValueError("NEGATIVE_BALANCE")
            costs["commission"] += fee
            costs["gas"] += gas
            costs["slippage"] += slip
        _reconcile(units, float(row["units"]), "units", 1e-13)
        _reconcile(cash, float(row["cash"]), "cash")
        value = float(row["position_value"])
        if (units == 0) != (value == 0):
            raise ValueError("INCONSISTENT_OPEN_POSITION")
        # No hypothetical exit. Charge each cost once, starting at its own fill.
        adjusted = equity + math.fsum(costs.values())
        _reconcile(adjusted, reference_cash + value, "reference_equity")
        references.append((end, adjusted))
    if pos != len(fills):
        raise ValueError("UNMATCHED_OR_REORDERED_FILL")
    return references, costs


def _attribute(study, root, prefix, equity, scenario, strategy, seed, net_lower, helper):
    def retained(suffix):
        name = f"{prefix}_{suffix}.csv"
        return _pinned(root, name, study["additional_git_blobs"][name])

    rows = read_csv(equity)
    fills = read_csv(retained("fills"))
    marks, costs = reference_marks(rows, fills, retained("events"), strategy)
    logs, _, _ = full_calendar_log_returns(marks)
    lower = lower_block_geometric(logs, seed=seed, alpha=study["alpha"], helper=helper)
    total = marks[-1][1] / 100 - 1
    study["paths"].append({
        "scenario": scenario, "strategy": strategy, "fills": len(fills),
        "remaining_units": float(rows[-1]["units"]), "modeled_costs_usd": costs,
        "reference_total_pct": 100 * total, "net_lower_pct": net_lower,
        "reference_geometric_daily_pct": 100 * math.expm1(math.fsum(logs) / len(logs)),
        "reference_lower_pct": None if lower is None else 100 * lower,
        "positive_total_and_lower": total > 0 and lower is not None and lower > 0,
        "executable_costs_verified": False,
    })


def run(root: Path, *, backend="python", cost_removal=False, binary=None) -> dict:
    with bootstrap_helper(backend, binary) as helper:
        return _evaluate(root, helper, cost_removal)


def _evaluate(root, helper, cost_removal):
    rows = []
    sensitivity = _sensitivity_inputs(root) if cost_removal else None
    for i, scenario in enumerate(SCENARIOS):
        for j, strategy in enumerate(STRATEGIES):
            prefix = f"reports/backtests/{scenario}_{strategy}"
            equity = _pinned(root, f"{prefix}_equity.csv")
            closed = _pinned(root, f"{prefix}_closed_trades.csv")
            seed = SEED + i * 3 + j
            result = numeric_diagnostic(equity, closed, seed=seed, helper=helper,
                                        include_cost_bound=cost_removal)
            if cost_removal:
                _attribute(sensitivity, root, prefix, equity, scenario, strategy, seed,
                           result.pop("net_lower_pct"), helper)
            rows.append({"strategy": strategy, "scenario": scenario, **result})
    return {
        **({"cost_removal": sensitivity} if cost_removal else {}),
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
    parser.add_argument("--backend", choices=("python", "go"), default="python")
    parser.add_argument("--go-binary", type=Path, help="Reuse a trusted local build of scripts/blockbootstrap/main.go")
    parser.add_argument("--cost-removal", action="store_true",
                        help="Also test removing modeled friction on unchanged historical fills.")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output path to preserve prior evidence")
    result = run(args.root, backend=args.backend, cost_removal=args.cost_removal, binary=args.go_binary)
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
