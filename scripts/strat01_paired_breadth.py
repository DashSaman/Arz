"""Offline test of lagged leadership on archived, paired Coinbase spot outcomes."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics

from scripts import strat01_candidate_evidence_intake as intake
from scripts import strat01_primary_daily_disagreement as parent
from scripts.strat01_primary_daily_disagreement import CAP, DAY, END, INITIAL, STEP, require, source

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "research/strat01/2026-12-30-paired-breadth-protocol.json"
PROTOCOL_SHA = "1f81e86de4f0db3741a68361fd68ca6a17c5d05f46039b54d36f96ba3f33d923"
FIRST = source.epoch("2018-08-13T00:00:00Z")
DAYS = (END - FIRST) // DAY
COMPARISONS = 240 + 12 + 6


def pinned(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(source.sha(raw) == digest, "Changed input: " + path.name)
    return raw


def protocol():
    return source.strict_json(pinned(PROTOCOL, PROTOCOL_SHA))


def load_archive(path=None):
    spec = protocol()
    path = path or ROOT / spec["archive"]
    require(path.is_file(), "Missing historical archive")
    data = source.strict_json(pinned(path, spec["archive_sha256"]))
    pinned(Path(parent.__file__), spec["parent_sha256"])
    pinned(parent.PROTOCOL, spec["parent_protocol_sha256"])
    pinned(Path(parent.prior.__file__), parent.PRIOR_SHA)
    pinned(Path(source.__file__), parent.SOURCE_SHA)
    require(data["script_sha256"] == spec["parent_sha256"] and
            data["protocol_sha256"] == spec["parent_protocol_sha256"], "Unexpected parent")
    require(parent.account_window({"full_utc_day_segments": data["coverage"]}) == (FIRST, END),
            "Unexpected continuous window")
    return data


def pnl(debit, ratio, cost):
    rate, fixed = cost
    gross = (debit - fixed) / (1 + rate)
    proceeds = gross * ratio * (1 - rate) - fixed
    require(math.isfinite(proceeds) and gross >= parent.MIN_GROSS and proceeds > 0, "Infeasible fill")
    return proceeds - debit


def ratio_from_net(returns):
    """Invert the parent's fixed USD 20 round trip and check all archived costs."""
    rate, fixed = parent.COSTS["fee_floor_sensitivity"]
    ratio = (CAP * (1 + returns["fee_floor_sensitivity"]) + fixed) * (1 + rate) / ((CAP - fixed) * (1 - rate))
    for label, cost in parent.COSTS.items():
        require(math.isclose(pnl(CAP, ratio, cost) / CAP, returns[label], abs_tol=1e-12, rel_tol=0),
                "Inconsistent cost cases")
    return ratio


def leader(previous):
    # Treat round-trip inversion noise at zero or a tie as an abstention.
    if not previous or min(previous.values()) <= 1 + 1e-12:
        return None
    if math.isclose(*previous.values(), rel_tol=1e-12):
        return None
    return max(previous, key=previous.get)


def decisions(events):
    """Reserve each slot before examining its outcome, including when abstaining."""
    previous = None
    last_signal = last_exit = FIRST - 1
    rows = []
    for event in events:
        signal = source.epoch(event["signal_utc"])
        if signal < FIRST:
            continue
        entry, exit_time = source.epoch(event["entry_utc"]), source.epoch(event["exit_utc"])
        require(last_signal < signal and signal % DAY == 0 and entry == signal + STEP
                and exit_time == entry + DAY and exit_time < END, "Invalid event clock")
        last_signal = signal
        if entry <= last_exit:
            require(event["disposition"] == "OVERLAP_OR_SAME_BOUNDARY_SKIP", "Unexpected overlap")
            rows.append(dict(signal=signal, reason="OVERLAP", asset=None))
            continue
        require(last_exit < signal and event["disposition"] == "SCORED", "Missing or unsettled event")
        choice = leader(previous)
        other = None
        if choice:
            other = parent.ETH if choice == parent.BTC else parent.BTC
        reason = "SELECT" if choice else ("WARMUP" if previous is None else "ABSTAIN")
        observed = {}
        for role, field in (("selected_loser", "loser_net_return_per_debit"),
                            ("prior_winner", "same_time_winner_net_return_per_debit")):
            observed[event[role]] = ratio_from_net({k: v[field] for k, v in event["modeled_trade_returns"].items()})
        require(set(observed) == set(parent.ASSETS), "Invalid asset pair")
        rows.append(dict(signal=signal, entry=entry, exit=exit_time, reason=reason,
                         asset=choice, other=other, ratios=observed))
        previous, last_exit = observed, exit_time
    return rows


def ceiling(rows, cost):
    # Positive PnL at any admissible debit implies a positive slope in debit.
    # Otherwise cash dominates. Disjoint intervals allow summing these maxima.
    gains = [max(0., pnl(CAP, max(r["ratios"].values()), cost)) for r in rows if "ratios" in r]
    end = INITIAL + math.fsum(gains)
    return dict(ending_usd=end, geometric_daily=(end / INITIAL) ** (1 / DAYS) - 1,
                profitable_intervals=sum(x > 0 for x in gains))


def periods(logs):
    spans = [(max(a, FIRST), b) for name, a, b in parent.ERAS if name != "all"]
    annual = [(b - 365 * DAY, b) for b in range(END, FIRST + 365 * DAY - 1, -365 * DAY)]
    return {source.utc(a) + "/" + source.utc(b): math.expm1(math.fsum(logs[(a-FIRST)//DAY:(b-FIRST)//DAY]))
            for a, b in spans + annual}


def settled(rows, cost, side):
    """Flat-to-flat equity only. An open position has no inferred midnight mark."""
    balance = peak = INITIAL
    worst = 0.
    lock = None
    profits = []
    logs = [0.] * DAYS
    for row in rows:
        if not row["asset"] or lock is not None:
            continue
        debit = min(CAP, parent.FRACTION * balance, balance - parent.RESERVE)
        change = pnl(debit, row["ratios"][row[side]], cost)
        profits.append(change)
        logs[(row["exit"] - FIRST) // DAY] = math.log1p(change / balance)
        balance += change
        peak = max(peak, balance)
        worst = max(worst, 1 - balance / peak)
        # Comparing dollar levels avoids rounding an exact 8% drop below the lock.
        if balance <= peak * (1 - parent.SOFT_DD):
            lock = source.utc(row["exit"])
    require(math.isclose(INITIAL * math.exp(math.fsum(logs)), balance, abs_tol=1e-10), "Ledger mismatch")
    losses = -sum(x for x in profits if x < 0)
    pf = sum(x for x in profits if x > 0) / losses if losses else None
    return dict(ending_usd=balance, total_return=balance / INITIAL - 1,
                geometric_daily=math.expm1(math.fsum(logs) / DAYS), closed=len(profits), pf=pf,
                settlement_dd=worst, lock_utc=lock, settlement_period_returns=periods(logs)), logs


def passive_ratios(data):
    ratios = {}
    for asset in parent.ASSETS:
        holds = [r for r in data["continuous_account_summaries"] if r["ending_position"] == asset
                 and r["model"] in ("btc_passive20", "eth_passive20")]
        require(all(r["days"] == DAYS and r["ending_cash_usd"] == INITIAL - CAP for r in holds),
                "Mismatched hold account")
        ratios[asset] = ratio_from_net({r["cost"]: (r["final_exit_cost_adjusted_equity_usd"] - INITIAL) / CAP
                                        for r in holds})
    return ratios


def bounds(logs):
    return {str(block): intake.bootstrap(logs, COMPARISONS, block) for block in parent.BLOCKS}


def summarize(rows, cost, holds):
    selected = [r for r in rows if r["asset"]]
    result, logs = settled(rows, cost, "asset")
    control, paired = settled(rows, cost, "other")
    hold = {a: INITIAL + pnl(CAP, ratio, cost) for a, ratio in holds.items()}
    lower = bounds(logs)
    excess = bounds([x - y for x, y in zip(logs, paired)])
    gates = dict(positive=result["ending_usd"] > INITIAL, beats_other=result["ending_usd"] > control["ending_usd"],
                 beats_holds=result["ending_usd"] > max(hold.values()), closes=result["closed"] >= 100,
                 pf=result["pf"] is not None and result["pf"] >= 1.5,
                 settlement_drawdown=result["settlement_dd"] <= parent.HARD_DD,
                 lower_bounds=all(v is not None and v > 0 for v in [*lower.values(), *excess.values()]))
    fixed = {side: parent.describe([pnl(CAP, r["ratios"][r[side]], cost) / CAP for r in selected])
             for side in ("asset", "other")}
    max_end = ceiling(rows, cost)["ending_usd"]
    return dict(fixed_debit_event_returns=fixed, candidate=result, other=control, cash_usd=INITIAL,
                ceiling_excess_usd_over_hold={a: max_end - value for a, value in hold.items()},
                hold_usd=hold, settled_lower=lower, settled_relative_lower=excess, gates=gates)


def marked_replay(rows, bars, cost):
    entries = [dict(disposition="SCORED", selected_loser=r["asset"], prior_winner=r["other"],
                    signal_epoch=r["signal"], entry_epoch=r["entry"], exit_epoch=r["exit"])
               for r in rows if r["asset"]]
    output = {}
    for side, model in (("asset", "loser_candidate"), ("other", "winner_same_timing_control")):
        account, logs = parent.account(bars, entries, FIRST, END, model, cost)
        account["model"] = "lagged_leader" if side == "asset" else "matched_other"
        daily = [math.expm1(x) for x in logs.values()]
        deviation = statistics.stdev(daily)
        account["sharpe_zero_rf_365"] = statistics.mean(daily) * math.sqrt(365) / deviation if deviation else None
        if side == "asset":
            account["corrected_lower"] = bounds(list(logs.values()))
        output[side] = account
    return output


def run(input_dir=None):
    spec = protocol()
    data = load_archive()
    rows = decisions(data["events"])
    require(len(rows) == 515 and sum("ratios" in r for r in rows) == 438, "Incomplete schedule")
    holds = passive_ratios(data)
    costs = spec["costs_per_leg"]
    marked = None
    if input_dir is not None:
        audit, bars = parent.prior.load_input(input_dir)
        require(parent.account_window(audit) == (FIRST, END), "Input calendar mismatch")
        events, _ = parent.schedule(bars, FIRST, END)
        require(decisions(parent.attach_results(bars, events)) == rows, "Raw replay mismatch")
        marked = {k: marked_replay(rows, bars, cost) for k, cost in costs.items()}
    scenarios = {k: summarize(rows, cost, holds) for k, cost in costs.items()}
    trace = [dict(signal_utc=source.utc(r["signal"]), reason=r["reason"], asset=r["asset"]) for r in rows]
    return dict(id=spec["id"], protocol_sha256=PROTOCOL_SHA, archive_sha256=spec["archive_sha256"],
                scope=spec["scope"], days=DAYS, counts=dict(Counter(r["reason"] for r in rows)), decisions=trace,
                settlement_scope=spec["account"], ceiling_scope=spec["ceiling"], inference=spec["inference"],
                costs_per_leg=costs, comparisons=COMPARISONS, scenarios=scenarios, marked_replay=marked,
                screen_pass=all(all(row["gates"].values()) for row in scenarios.values()),
                clairvoyant_ceiling={k: ceiling(rows, c) for k, c in {"free": (0., 0.), **costs}.items()},
                actual_cost_verified=False, prospective_days=0, financial_decision="NO_GO",
                live_trading="DISABLED", authorized_capital_usd=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, help="Optional original pinned local six-hour exports")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Use a new output path")
    report = json.dumps(run(args.input_dir), sort_keys=True, indent=2, allow_nan=False)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(report + "\n")
