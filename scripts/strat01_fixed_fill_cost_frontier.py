#!/usr/bin/env python3
"""Frozen-path cost attribution for the PR109 and PR111 samples. No market access."""
from __future__ import annotations

import argparse
from decimal import Decimal as D, localcontext
import hashlib
import json
from pathlib import Path

BASE = "65aaf999a35f261bee59bfc3570f8a8603e7e2c6"
PINS = {
    "reports/strat01/2026-12-28-primary-six-hour-shock/all_attempts.json":
        "4df7b72b6d9e87f4004a1f7334191f9607a79dae4057f2d18659287df19b2f4f",
    "reports/strat01/2026-12-28-primary-sixhour-weekly/all_attempts.json":
        "213eb13db655081d9c161af749f770b9d9b9417094e12bd29c093dcf6941fd14",
    "research/strat01/2026-12-28-primary-six-hour-shock-protocol.json":
        "0642a7bad2e8a46fec4b517a643d64c218aa3e5bbe6360ca4458f56dd71c7a37",
    "research/strat01/2026-12-28-primary-sixhour-weekly-protocol.json":
        "5c023d29aac73e11e6353aa11b782ed37882ff4ebdcdc5b22460692d160481e9",
}
SHOCK_MODELS = ("peer_shock_recovery", "turnover_shock_recovery")
SHOCK_WINDOWS = ("development-era-diagnostic-2018-20",
                 "earlier-fixed-holdout-2021-23", "later-fixed-holdout-2024-26")
WEEKLY_MODELS = ("weekly_relative_absolute", "weekly_breadth_absolute",
                 "weekly_relative_risk_adjusted", "weekly_breadth_risk_adjusted")
SHOCK_COST = {"fee_floor_sensitivity": (D(".001"), D("0")),
              "mid_assumed": (D(".0025"), D(".02")),
              "heavy_assumed": (D(".005"), D(".05"))}
WEEKLY_COST = {"mid": (D(".0015"), D(".01")),
               "double_mid": (D(".003"), D(".02")),
               "stress": (D(".003"), D(".05"))}
INITIAL = D(100)
# Published Toobit approved-existing-Spot-API taker rate, NOT actual user's fee.
PUBLISHED_TAKER = D(".001")
TOL = D(".00000001")

def require(ok, why):
    if not ok: raise ValueError(why)

def strict_load(raw):
    def pairs(xs):
        result = {}
        for k, v in xs:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, parse_float=D, object_pairs_hook=pairs, parse_constant=invalid)

def load_pinned(root, rel, pins=PINS):
    raw = (root / rel).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pins[rel], "input SHA mismatch: " + rel)
    return strict_load(raw)

def num(x, negative=False):
    require(type(x) in (D, int), "number must originate as JSON number")
    q = D(x)
    require(q.is_finite() and (negative or q >= 0) and abs(q) <= D(10)**12, "invalid numeric range")
    return q

def count(x):
    require(type(x) is int and 0 <= x <= 100000000, "invalid integer count")
    return x

def near(a, b, label):
    require(abs(a-b) <= TOL, "reconciliation mismatch: " + label)

def show(q):
    """Report exact decimal-derived values to 10 decimal places, not a float."""
    return format(q.quantize(D("0.0000000001")), "f")

def state(q):
    return "positive" if q > TOL else "negative" if q < -TOL else "approximately_zero"

def economics(*, final_cash, final_equity, account_return, cycle_net, turnover,
              paid, buys, sells, cycles, ending_asset, ending_units, rate, fixed):
    """One closed, unmodified historical fill path. Reconcile before attribution."""
    with localcontext() as ctx:
        ctx.prec = 40
        final_cash, final_equity = num(final_cash), num(final_equity)
        net, recorded_cycle = num(account_return, True)*INITIAL, num(cycle_net, True)
        turnover, paid = num(turnover), num(paid)
        rate, fixed = num(rate), num(fixed)
        buys, sells, cycles = count(buys), count(sells), count(cycles)
        require(ending_asset is None and num(ending_units) == 0, "inventory remains; no closed-path attribution")
        require(buys == sells == cycles and cycles > 0 and turnover > 0, "not a nonempty closed fill path")
        require(rate < 1 and fixed <= 20, "invalid modeled cost")
        legs = buys+sells
        near(final_cash, final_equity, "cash/equity")
        near(final_equity - INITIAL, net, "account return")
        near(recorded_cycle, net, "closed cycle net")
        near(paid, turnover*rate+D(legs)*fixed, "paid costs")
        before = net + paid
        published_fee = PUBLISHED_TAKER*turnover
        after_fee = before - published_fee
        # The cost budgets are diagnostics on an UNCHANGED path, never a new backtest.
        # Negative headroom is a deficit. Do not clamp negative to a 'possible 0 fee' result.
        return {
            "closed_cycles": cycles, "legs": legs,
            "historical_net_pnl_usd": show(net),
            "modeled_paid_cost_usd": show(paid),
            "gross_executed_reference_notional_usd": show(turnover),
            "modeled_cost_rate_per_leg": show(rate), "modeled_fixed_cost_per_leg_usd": show(fixed),
            "effective_paid_cost_bps_of_combined_turnover": show(paid/turnover*D(10000)),
            "cost_free_fixed_path_pnl_usd": show(before),
            "cost_free_fixed_path_sign": state(before),
            "historical_net_sign": state(net),
            "fixed_path_break_even_signed_total_cost_bps_of_combined_turnover": show(before/turnover*D(10000)),
            "fixed_path_across_legs_bps_after_same_fixed_fee": show((before-D(legs)*fixed)/turnover*D(10000)),
            "published_taker_fee_only_usd_on_reference_turnover": show(published_fee),
            "fixed_path_pnl_after_published_taker_fee_only_usd": show(after_fee),
            "published_taker_fee_only_sign": state(after_fee),
            "signed_remaining_cost_bps_after_taker_fee": show(after_fee/turnover*D(10000)),
            "signed_remaining_cost_usd_after_taker_fee": show(after_fee),
            "actual_venue_cost_usd": None, "actual_venue_pnl_usd": None,
            "not_a_new_backtest": True, "qualification": "NOT_QUALIFIED",
        }

def from_shock(r):
    rate,fixed = SHOCK_COST[r["cost"]]
    require(r["numeric_pass"] is False, "unexpected promoted source row")
    out = economics(final_cash=r["cash"], final_equity=r["ending_equity_after_modeled_liquidation_cost"],
                    account_return=r["net_total_account_return"], cycle_net=r["closed_cycle_net_total"],
                    turnover=r["turnover_gross"], paid=r["recorded_modeled_paid_cost"], buys=r["buys"],
                    sells=r["closed_cycles"], cycles=r["closed_cycles"], ending_asset=r["ending_inventory_asset"],
                    ending_units=r["ending_inventory_units"], rate=rate, fixed=fixed)
    return dict(out, family="shock", window=r["window"], model=r["model"], cost=r["cost"], days=count(r["days"]))

def from_weekly(r):
    rate,fixed = WEEKLY_COST[r["cost"]]
    require(r["all_numeric_diagnostics_pass"] is False, "unexpected promoted source row")
    require(num(r["initial_account_usd"]) == INITIAL and
            num(r["assumed_relative_cost_per_leg"]) == rate and
            num(r["assumed_fixed_usd_per_leg"]) == fixed, "unexpected model assumption")
    out = economics(final_cash=r["ending_cash_usd"], final_equity=r["final_exit_cost_adjusted_equity_usd"],
                    account_return=r["total_account_net_return"], cycle_net=r["closed_cycle_net_usd"],
                    turnover=r["gross_executed_notional_turnover_usd"], paid=r["paid_modeled_cost_usd"],
                    buys=r["buy_count"], sells=r["sell_count"], cycles=r["closed_position_cycles"],
                    ending_asset=r["ending_open_asset"], ending_units=0, rate=rate, fixed=fixed)
    return dict(out, family="weekly", window="continuous_3029_days", model=r["model"], cost=r["cost"], days=count(r["days"]))

def aggregate(rows):
    vals = {"rows":len(rows)}
    for field in ("historical_net_sign","cost_free_fixed_path_sign","published_taker_fee_only_sign"):
        vals[field] = {k:sum(r[field]==k for r in rows) for k in ("positive","negative","approximately_zero")}
    vals["net_negative_cost_free_positive"] = sum(r["historical_net_sign"] == "negative" and r["cost_free_fixed_path_sign"] == "positive" for r in rows)
    vals["all_numeric_passes"] = 0
    return vals

def build(root):
    paths = list(PINS)
    a,b,p,q = (load_pinned(root,rel) for rel in paths)
    require(a["protocol_sha256"] == PINS[paths[2]] and b["protocol_sha256"] == PINS[paths[3]], "protocol identity")
    require(type(p) is dict and type(q) is dict and a["financial_decision"] in ("NO-GO","NO_GO")
            and b["financial_decision"] in ("NO-GO","NO_GO"), "unexpected source decision")
    require(len(a["rows"])==63 and len(b["all_model_rows"])==27, "source row count")
    s = [r for r in a["rows"] if r["category"]=="candidate"]
    w = [r for r in b["all_model_rows"] if r["classification"]=="CANDIDATE_HISTORICAL_DIAGNOSTIC"]
    require(len(s)==18 and set((r["window"],r["model"],r["cost"]) for r in s)==
            set((win,mod,c) for win in SHOCK_WINDOWS for mod in SHOCK_MODELS for c in SHOCK_COST), "shock incomplete/duplicate")
    require(len(w)==12 and set((r["model"],r["cost"]) for r in w)==
            set((mod,c) for mod in WEEKLY_MODELS for c in WEEKLY_COST), "weekly incomplete/duplicate")
    rows = sorted([from_shock(x) for x in s]+[from_weekly(x) for x in w],
                  key=lambda r:(r["family"],r["window"],r["model"],r["cost"]))
    return {"schema_version":1,"reviewed_main":BASE,"input_sha256":PINS,
            "classification":"RETROSPECTIVE_FIXED_FILL_COST_ATTRIBUTION_NOT_NEW_BACKTEST",
            "source":"primary historical Coinbase BTC/USD and ETH/USD from PR109, not Toobit",
            "published_fee_reference":{"rate_per_taker_leg":"0.001","scope":"approved existing spot API users under stated campaign terms; not actual account",
              "source_url":"https://www.toobit.com/en-US/announcement/enjoy-0-maker-and-taker-fees-on-spot-pairs","review_date":"2026-12-28"},
            "summary":aggregate(rows),
            "by_family":{fam:aggregate([r for r in rows if r["family"]==fam]) for fam in ("shock","weekly")},
            "by_shock_window":{win:aggregate([r for r in rows if r["window"]==win]) for win in SHOCK_WINDOWS},
            "rows":rows,
            "limitations":[
                "Costs are ADDITIVE cash accounting under original MODEL and original exact closed paths; fee exclusion is NOT a replay or account trajectory.",
                "Changing friction may change sizing, capital reserve, feasibility, permanent lock, timing and future fills; no such behavior modeled here.",
                "Combined gross reference turnover contains buys AND sells. A 10-bps rate on that turnover is not an all-in cost and must not be doubled again.",
                "Published fee-only hypothetical ignores spread, depth, timing, fee currency/rounding, market minimums, conversion, withdrawal, taxes, and other costs. No actual Toobit record.",
                "Rows with different fees or windows are dependent historical diagnostics, not statistically independent samples or OOS.",
                "No new price selection, candidate promotion, or risk/control changes."],
            "financial_decision":"NO-GO","live_trading":"DISABLED","real_capital_authorized_usd":0,
            "actual_fee_verified":False,"actual_all_in_cost_verified":False,"paper_days_credit":0}

DAILY_ATTEMPTS = "reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json"
DAILY_PROTOCOL = "research/strat01/2026-12-29-primary-daily-disagreement-protocol.json"
DAILY_PINS = {
    DAILY_ATTEMPTS: "5f4c3e8fc52df4451e20dade81e5f3d05f0889c57d3cd23c2997b5c6b185f34b",
    DAILY_PROTOCOL: "af092e687257c261fafd3f700bb952c53b4be34f81e7a8745151a76f31e6c92d",
}
EVENT_DEBIT = D(20)


def reference_return(net, rate, fixed):
    """Undo the frozen $20 round trip, including the fixed charge on each side."""
    require(0 <= rate < 1 and 0 <= fixed < EVENT_DEBIT and net > -1, "invalid round trip")
    bought = (EVENT_DEBIT - fixed) / (1 + rate)
    sold = (EVENT_DEBIT * (1 + net) + fixed) / (1 - rate)
    return sold / bought - 1


def daily_events(data, protocol):
    """A fixed-debit event diagnostic, separate from the risk-locked cash path."""
    events = data["events"]
    scored = [e for e in events if e["disposition"] == "SCORED"]
    skipped = [e for e in events if e["disposition"] == "OVERLAP_OR_SAME_BOUNDARY_SKIP"]
    require(len(events) == 555 and len(scored) == 471 and len(skipped) == 84,
            "incomplete event population")
    require(all("modeled_trade_returns" not in e for e in skipped), "skipped event was priced")
    prior_exit = None
    samples = []
    for event in scored:
        signal, entry, exit_time = (event[k] for k in ("signal_utc", "entry_utc", "exit_utc"))
        require(signal < entry < exit_time and (prior_exit is None or prior_exit < entry),
                "overlap or unordered scored event")
        prior_exit = exit_time
        estimates = event["modeled_trade_returns"]
        require(set(estimates) == set(SHOCK_COST), "missing cost case")
        observed = {}
        for label, (rate, fixed) in SHOCK_COST.items():
            net = num(estimates[label]["loser_net_return_per_debit"], True)
            gross = reference_return(net, rate, fixed)
            if observed:
                near(gross, reference, "implied same-event price return")
            else:
                reference = gross
            observed[label] = net
        samples.append((signal[:10], reference, observed))

    result = []
    for era in ["2018-2020","2021-2023","2024-2026","all"]:
        start, end = protocol["eras"][era]
        subset = [(gross, returns) for date, gross, returns in samples if start <= date < end]
        n = len(subset)
        require(n > 0, "empty historical interval")
        gross_mean = sum(x for x, _ in subset) / n
        scenarios = {}
        for label in SHOCK_COST:
            matches = [z for z in data["event_summaries"] if z["signal_era"] == era and z["cost"] == label]
            require(len(matches) == 1 and matches[0]["loser"]["n"] == n, "event count mismatch")
            average = sum(v[label] for _, v in subset) / n
            near(average, num(matches[0]["loser"]["mean"], True), "event mean")
            scenarios[label] = show(average * 100)
        result.append({"era": era, "scored": n, "mean_pre_cost_pct_per_debit": show(100*gross_mean),
                       "mean_net_pct_per_debit": scenarios,
                       "price_only_positive": gross_mean > TOL})
    require(sum(row["scored"] for row in result[:-1]) == len(scored), "era partition mismatch")
    return result


def daily_account(row, opportunities):
    """Recover combined notional from saved two-leg modeled costs and flat cash."""
    rate, fixed = SHOCK_COST[row["cost"]]
    n = count(row["closed_cycles"])
    require(row["ending_position"] is None and n == count(row["buy_fills"]) and n > 0
            and count(row["infeasible_exit_count"]) == 0, "incomplete daily account")
    require(num(row["initial_usd"]) == INITIAL, "wrong account size")
    skipped = count(row["skipped_entries"])
    require(n + skipped == opportunities, "daily entries do not reconcile")
    net = num(row["ending_cash_usd"]) - INITIAL
    near(net, INITIAL * num(row["total_net_return"], True), "daily account return")
    near(num(row["final_exit_cost_adjusted_equity_usd"]), INITIAL + net, "daily cash vs equity")
    paid = num(row["modeled_paid_costs_usd"])
    # paid = rate * (buys + sales) + 2*n*fixed, gross = sales - buys.
    turnover = (paid - 2*n*fixed) / rate
    gross = net + paid
    require(turnover > abs(gross), "nonpositive inferred leg")
    buy_debits = (turnover - gross) / 2 * (1 + rate) + n*fixed
    require(buy_debits <= n*EVENT_DEBIT + TOL, "impossible aggregate debit")
    require(row["all_gates"] is False and row["strictly_beats_all_benchmarks"] is False,
            "changed reviewed decision")
    pf = num(row["closed_pf"])
    drawdown = num(row["max_high_before_low_envelope_drawdown"])
    require(drawdown <= 1, "invalid drawdown")
    days = count(row["days"])
    require(days > 0 and INITIAL + net > 0, "invalid horizon or equity")
    daily = ((INITIAL + net) / INITIAL) ** (D(1) / days) - 1
    near(daily, num(row["geometric_daily_net_return"], True), "daily account growth")
    return {"cost": row["cost"], "days": days, "closed_cycles": n, "lock_utc": row["soft_lock_utc"],
            "skipped_entries": skipped, "eligible_before_account_checks": opportunities,
            "ending_cash_usd": show(INITIAL + net), "net_geometric_daily_pct": show(daily * 100),
            "net_account_pct": show(100*net / INITIAL),
            "closed_cycle_profit_factor": show(pf),
            "drawdown_envelope_pct": show(drawdown*100),
            "frozen_gate_failures": sorted(key for key, passed in row["gates"].items() if not passed),
            "modeled_paid_cost_usd": show(paid), "net_pnl_usd": show(net),
            "inferred_combined_turnover_usd": show(turnover),
            "unchanged_fills_before_costs_usd": show(gross),
            "signed_break_even_bps_of_combined_turnover": show(10000 * gross / turnover),
            "cost_removal_alone_sufficient_on_these_fills": gross > TOL}


def daily_disagreement(root):
    """Audit the rejected candidate using saved results, without selecting a new rule."""
    data = load_pinned(root, DAILY_ATTEMPTS, DAILY_PINS)
    protocol = load_pinned(root, DAILY_PROTOCOL, DAILY_PINS)
    require(data["id"] == protocol["id"] == "ARZ-PRIMARY-DAILY-DISAGREEMENT-20261229-V1"
            and data["protocol_sha256"] == DAILY_PINS[DAILY_PROTOCOL], "daily protocol mismatch")
    require(protocol["costs_per_leg"] == {k: list(v) for k, v in SHOCK_COST.items()},
            "daily charge assumptions changed")
    rows = [r for r in data["continuous_account_summaries"] if r["model"] == "loser_candidate"]
    require(len(rows) == 3 and {r["cost"] for r in rows} == set(SHOCK_COST), "missing or repeated account")
    with localcontext() as ctx:
        ctx.prec = 40
        events = daily_events(data, protocol)
        coverage = data["continuous_account_decision_coverage"]
        opportunities = count(coverage["SCORED"])
        require(opportunities == 438, "changed continuous window")
        paths = [daily_account(row, opportunities) for row in rows]
    return {
        "classification": "FROZEN_DAILY_DISAGREEMENT_DIAGNOSTIC_ONLY",
        "source": "Coinbase BTC/USD and ETH/USD historical modeled returns, no Toobit fills",
        "input_sha256": DAILY_PINS, "experiment": data["id"],
        "event_counts": {"scored": events[-1]["scored"], "overlap_skips": 84},
        "event_diagnostics": events, "account_paths": paths,
        "limitations": [
            "The 471 scheduled event returns are per $20 debit. They are not compound account returns.",
            "Account costs are added back at unchanged size, risk lock and exits. No fresh simulation or OOS.",
            "Combined turnover is inferred from assumed fees, not measured exchange executions.",
        ],
        "financial_decision": "NO-GO", "live_trading": "DISABLED", "real_capital_authorized_usd": 0,
        "paper_days_credit": 0, "actual_venue_pnl_usd": None, "profitability_verified": False,
    }

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--daily-disagreement", action="store_true",
                    help="Audit the separate PR111 event and risk-locked account paths")
    args=ap.parse_args(argv)
    result=daily_disagreement(args.root) if args.daily_disagreement else build(args.root)
    # Never overwrite previously published reports.
    with args.output.open("x", encoding="utf-8", newline="\n" if args.daily_disagreement else None) as f:
        f.write(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
