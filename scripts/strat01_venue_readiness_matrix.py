#!/usr/bin/env python3
"""Read-only, fail-closed evidence firewall across the reviewed venue snapshots.

This is not a positive eligibility, profitability or capital-authorization adapter.
It audits exact retained report bytes, recomputes only saved numerical diagnostics,
and produces separate venue-bound requirements rather than merging proxy evidence.
No network, account, wallet, signing, order, private or funded inputs are supported.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[1]
REVIEWED_MAIN = "b7630d0b9053427a1bfed0f1b9956871a1daca79"
REVIEWED_TREE = "a8ea5e68463d10c09a7a830a6522899146e3dcb2"
SNAPSHOT = "PR108_20261228_RETAINED_REPORTS_NOT_LIVE"
MAX_BYTES = 1_000_000
# Git blob SHA-1, SHA-256 and exact length obtained from the independently
# retrieved immutable main tree. New evidence requires a reviewed new adapter.
PINS = {
    'control': ('research/control/STATE.json',
        78402, 'd1dc8bcfb33dc4cb67170c6f86043ba3d3c41156',
        '5e7980780467862295a2571490bcd120190560d3be30907a115ff53b99cc49aa'),
    'collector': ('reports/strat01/2026-12-28-post107-collector/health_reconciliation.json',
        9063, '61cd43295a8a492e133dafb87c92a0704ca735ee',
        '7f59cd80f3e0659b0c0ada43e947c083957009f256f8f177996f3fce531b5b21'),
    'preflight': ('reports/strat01/2026-12-28-post107-collector/actual_preflight_receipt.json',
        1247, 'f0cc2ce78d532fc06138ddb9f724aa28dc04f450',
        '8a2d6565a3e426b739803f14c776e94c237758652763184f607cea9ce9fab662'),
    'coinbase': ('research/strat01/2026-12-28-independent-coinbase-spot-health.json',
        3278, '28cc749e0b3056899e6fb27f8f08eb3a5171c673',
        '46e47eabfbd65fffe104b908dbe9a71c98189be1a7f7e226434dec12c45a7c9e'),
    'cost_aware': ('reports/strat01/2026-12-28-cost-aware-strategy-improvement/summary.json',
        26302, 'b574c091fa333b4d7fa6bd573e3c72f9f9f8c521',
        'd94fa94346679ee212b0d6db0d7e5f8d8fa83523157e454c59d91237239b9437'),
    'weekly': ('reports/strat01/2026-12-28-weekly-cross-asset/summary.json',
        101798, 'dd1ee526c6c5c402278282f28550cf679a86f2a5',
        '43e73562206fee55ba37b96cc0599a1f100e325777670f9b48b3cdc63af22ab6'),
    'shadow_status': ('reports/strat01/2026-12-28-prospective-paper/registration_status.json',
        779, '8916ca2f9d1caf202cbc47fe3cc8f85975a1ea85',
        'bd73be3631c35e01b802dd2c0dc47b6a109a1f381c1e71f7bf5bb894451f63f2'),
    'shadow_registration': ('reports/strat01/prospective-shadow-source-only-v1/registration.json',
        886, '1749850967330f82994f984d1f2e7d2408abe160',
        'be014960590a246cc6b6a21b44d8e4c39f5b2be0241018fc27dc20f66a1764a2'),
    'toobit_verification': ('reports/toobit-spot/2026-12-28/verification.json',
        2029, 'e1f1afacb036b1b3bda1a831230aac09b177f1ce',
        '1cde648404028719c824f28cad0bf33fab83de5b104fdec48a3e59cd39b9936a'),
    'toobit_docs': ('reports/toobit-spot/2026-12-28/documentation-review.json',
        3358, 'c16e7a80403dddb842989ef8d278091eb54320e2',
        '8c451a559f37fe35f90de82cf60bb246a06fda8f24d7716f39d33221b93700d9'),
    'toobit_synthetic': ('reports/toobit-spot/2026-12-28/synthetic-book-result.json',
        27866, 'b4c1fe804ae313fc7937878e369cb00a5c41e8a5',
        '22f66cb89c9ab6a2e3611ae746fcd2589fa5c8a0456c50f2eaf67836d83e8125'),
    'broader': ('reports/strat01/2026-12-28-broader-crypto-validation/integration_receipt.json',
        11967, '3aea1605965d1185b51c17248cd21d074cb7fdcf',
        '6c1d2d9ef2639dad1dca27e225100caef2381f8ede6d3066a98a7bc37dd32af4'),
    'native_history': ('reports/strat01/2026-12-28-native-dex-recovery/integration_receipt.json',
        8602, 'b63085746ed8b3a99169002c119acc9d2a72d3ec',
        'b59e83b49527bae6909dda97aa08b749689e889af139405d26fb78579275f371'),
    'operations': ('reports/strat01/2026-12-28-prospective-paper/operational_audit.json',
        41772, 'd2ca331093eb0e07bf07d1914688936d3fdf1ddf',
        '17c146136273c1da04c02be221a88b44969f22cb1d2185c41c3c7b562626e148'),
    'retained_cost': ('reports/strat01/2026-12-28-cost-dossier/retained-cost-audit.json',
        3770, '76815ce7f9a8f86ef307c2a5779293ab85197b3f',
        'c751315e9f3dc8e9eb2d65bc66c7646e0a11743e107149837c05d63b615b7f98'),
    'intraday': ('reports/strat01/2026-12-28-intraday-generic-hypotheses/all_attempts.json',
        590882, '31794dbfb8a0d8bcdd3e4713fcd8489dbc2c7873',
        '9c0461a245276aabf13e88a9b53dd8ce7f4511e1600ceb0859decdf67a31a421'),
}

SOURCES = ("NATIVE_BASE_4H", "COINBASE_PRIMARY_SPOT_USD_1H",
           "BINANCE_LABELLED_MIRROR_4H")
COSTS = ("spot_low", "spot_mid", "spot_stress")
REQUIREMENTS = {
    "minimum_independent_closed_cycles": 100,
    "minimum_h3_closed_cycles": 200,
    "minimum_qualified_prospective_days": 90,
    "minimum_h4_qualified_prospective_days": 180,
    "minimum_base_contiguous_timely_4h_pairs": 194,
    "minimum_profit_factor": 1.5,
    "maximum_account_drawdown": 0.1,
    "positive_cost_stress_and_base": True,
    "positive_dependence_aware_lower_bound": True,
}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def equal(actual, expected, label):
    require(type(actual) is type(expected) and actual == expected, label)


def fields(obj, values, label):
    require(type(obj) is dict, label + ":object")
    for key, value in values.items():
        require(key in obj, label + ":missing:" + key)
        equal(obj[key], value, label + ":" + key)


def integer(value, label):
    require(type(value) is int and value >= 0, label)
    return value


def numeric(value, label):
    require(type(value) in (float, int) and math.isfinite(value), label)
    return value


def parse_json(raw):
    def pairs(xs):
        obj = {}
        for k, v in xs:
            require(k not in obj, "DUPLICATE_JSON_KEY")
            obj[k] = v
        return obj

    def finite(x):
        return numeric(float(x), "NONFINITE_JSON_NUMBER")

    def constant(_):
        raise ValueError("NONFINITE_JSON_NUMBER")

    require(type(raw) is bytes and len(raw) <= MAX_BYTES, "INVALID_JSON_BYTES")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                       parse_float=finite, parse_constant=constant)
    require(type(value) is dict, "JSON_OBJECT_REQUIRED")
    return value


def pinned_read(root, name):
    rel, size, git, sha = PINS[name]
    base = Path(root).resolve(strict=True)
    path = base
    for part in Path(rel).parts:
        path = path / part
        require(not path.is_symlink(), "SYMLINK_ARTIFACT_PATH")
    require(path.resolve(strict=True).is_relative_to(base), "EXTERNAL_ARTIFACT_PATH")
    require(stat.S_ISREG(path.stat().st_mode), "NOT_REGULAR_FILE")
    with path.open("rb") as f:
        require(stat.S_ISREG(os.fstat(f.fileno()).st_mode), "NOT_REGULAR_FILE")
        raw = f.read(MAX_BYTES + 1)
    require(len(raw) == size and len(raw) <= MAX_BYTES, "ARTIFACT_LENGTH_MISMATCH")
    require(hashlib.sha256(raw).hexdigest() == sha, "ARTIFACT_SHA256_MISMATCH")
    require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == git,
            "ARTIFACT_GIT_BLOB_MISMATCH")
    return parse_json(raw), {"kind": name, "path": rel, "bytes": size,
                             "git_blob_sha1": git, "sha256": sha,
                             "saved_bytes_match_pin": True}


def intraday_diagnostics(report):
    """Recompute metrics on retained rows, NOT raw OHLCV, net execution, OOS or ledger."""
    fields(report, {"classification": "RETROSPECTIVE_DISTINCT_GENERIC_INTRADAY_SPOT_RESEARCH_NOT_OOS",
                    "financial_decision": "NO_GO", "live_trading": "DISABLED",
                    "authorized_capital_usd": 0, "profitability_proved": False,
                    "fresh_untouched_oos_verified": False, "verified_execution_costs": False,
                    "independent_closed_cycles_verified": False,
                    "qualified_prospective_days": 0}, "INTRADAY_SCOPE")
    rows = report["all_rows"]
    require(type(rows) is list and rows, "INTRADAY_ROWS_MISSING")
    seen, groups, total = set(), {source: Counter() for source in SOURCES}, Counter()
    for r in rows:
        identity = tuple(r[k] for k in ("source", "window", "model", "cost"))
        require(all(type(x) is str and x for x in identity) and identity not in seen,
                "INTRADAY_ROW_IDENTITY")
        source, _, _, cost = identity
        require(source in SOURCES and cost in COSTS, "INTRADAY_UNREVIEWED_VENUE_OR_COST")
        seen.add(identity)
        equal(r["status"], "SCORED_RETROSPECTIVE", "INTRADAY_STATUS")
        kind = r["classification"]
        require(kind in ("CANDIDATE", "BENCHMARK"), "INTRADAY_KIND")
        c = groups[source]
        if kind == "BENCHMARK":
            total["benchmark"] += 1
            c["benchmark"] += 1
            continue
        for target in (total, c):
            target["candidate"] += 1
        ret = numeric(r["total_account_net_return"], "INTRADAY_RETURN")
        daily = numeric(r["geometric_daily_net_return"], "INTRADAY_GEOMETRIC")
        require(ret >= -1 and daily >= -1, "INTRADAY_IMPOSSIBLE_SPOT_RETURN")
        sign = "positive" if ret > 0 else "negative" if ret < 0 else "zero"
        require((ret > 0) == (daily > 0) and (ret < 0) == (daily < 0), "INTRADAY_SIGN_MISMATCH")
        cycles = integer(r["closed_position_cycles"], "INTRADAY_CYCLES")
        pf = numeric(r["closed_cycle_profit_factor"], "INTRADAY_PF")
        drawdown = numeric(r["max_observed_open_close_drawdown"], "INTRADAY_DRAWDOWN")
        require(pf >= 0 and 0 <= drawdown <= 1, "INTRADAY_IMPOSSIBLE_PF_DD")
        bounds = []
        for n in ("7", "30"):
            bound = r["block_lower_descriptive"][n]
            nominal, adjusted = bound["nominal_lower"], bound["bonferroni_lower"]
            require((nominal is None) == (adjusted is None), "INTRADAY_BOUND_PAIR")
            if adjusted is not None:
                numeric(nominal, "INTRADAY_NOMINAL_BOUND")
                numeric(adjusted, "INTRADAY_ADJUSTED_BOUND")
                require(adjusted <= nominal, "INTRADAY_ADJUSTMENT_ORDER")
            bounds.append(adjusted)
        gates = {"closed_cycles_at_least_100": cycles >= 100,
                 "closed_pf_at_least_1_5": pf >= 1.5,
                 "observed_open_close_dd_at_most_10pct": drawdown <= 0.1,
                 "positive_geometric_daily": daily > 0,
                 "positive_both_adjusted_bounds": all(x is not None and x > 0 for x in bounds)}
        fields(r["numeric_proxy_threshold_diagnostics"], gates, "INTRADAY_METRIC_RECONCILIATION")
        equal(r["all_numeric_diagnostics_pass"], all(gates.values()), "INTRADAY_GATE_RECONCILIATION")
        for target in (total, c):
            target[sign] += 1
            target["modeled_at_least_100"] += int(cycles >= 100)
            target["all_numeric_diagnostic_pass"] += int(all(gates.values()))
            target["evaluated_bounds"] += sum(x is not None for x in bounds)
            if cost == "spot_stress":
                target["stress"] += 1
                target["stress_" + sign] += 1
    fields(report, {"completed_rows": len(rows), "planned_rows": len(rows),
                    "coverage_skipped_rows": 0, "planned_candidate_rows": total["candidate"],
                    "completed_candidate_rows": total["candidate"], "candidate_positive": total["positive"],
                    "candidate_negative": total["negative"], "candidate_zero": total["zero"],
                    "candidate_at_least_100_closed_cycles": total["modeled_at_least_100"],
                    "candidate_individual_all_numeric_pass_count": total["all_numeric_diagnostic_pass"]},
           "INTRADAY_ROW_COUNT_RECONCILIATION")
    fields(report["bootstrap"], {"comparisons": total["candidate"] * 2,
                                  "actual_replications": total["evaluated_bounds"] *
                                  integer(report["bootstrap"]["replications_each"], "INTRADAY_REPS")},
           "INTRADAY_BOOTSTRAP_RECONCILIATION")
    require(total["all_numeric_diagnostic_pass"] == 0 and total["stress"] > 0 and
            total["stress"] == total["stress_negative"], "INTRADAY_UNREVIEWED_NEW_RESULT")
    def counters(c):
        return {k: c[k] for k in ("candidate", "benchmark", "positive", "negative", "zero",
                                  "stress", "stress_positive", "stress_negative", "stress_zero",
                                  "modeled_at_least_100", "all_numeric_diagnostic_pass", "evaluated_bounds")}
    # Benchmarks are not counted as candidates and cannot be independent trades.
    return {"scope": "RECOMPUTED_SAVED_ROW_NUMERIC_DIAGNOSTICS_ONLY", "all_rows": len(rows),
            "counts": counters(total), "source_groups": {k: counters(v) for k, v in groups.items()},
            "resampling_draws": report["bootstrap"]["actual_replications"],
            "cross_venue_qualification": False, "raw_inputs_or_independent_trades_recomputed": False}


def gate(code, state, observation, required, owner, evidence):
    return {"id": code, "state": state, "observation": observation,
            "required_next_evidence": required, "dependency_owner": owner,
            "pinned_evidence": list(evidence)}


def snapshot_matrix(d):
    """Derive blockers under original unchanged requirements; unknown is not a pass."""
    c, h, p, a, r, s = (d[k] for k in ("control", "collector", "preflight", "operations",
                                       "shadow_registration", "shadow_status"))
    fields(c["safety"], {"financial_decision": "NO-GO", "live_trading": "DISABLED",
                         "initial_real_capital_authorized_usd": 0, "leverage": False,
                         "automatic_deposit": False}, "CANONICAL_CONTROL")
    fields(c["protocol"], {"min_prospective_days_default": 90, "min_prospective_days_H4": 180,
                           "h1_min_historical_cycles": 100, "h3_min_historical_cycles": 200,
                           "require_primary_and_cost_stress_positive": True}, "CANONICAL_REQUIREMENTS")
    fields(c["performance"], {"positive_net_daily_geometric_return_verified": False,
                              "prospective_paper_calendar_days": 0}, "CANONICAL_PERFORMANCE")
    equal(h["actual_clock_preflight"], p, "PREFLIGHT_BINDING")
    equal(h["saved_preflight_sha256"], PINS["preflight"][3], "PREFLIGHT_SHA_BINDING")
    fields(h, {"classification": "COLLECTOR_ARCHIVE_HEALTH_OFFLINE_NO_SOURCE_QUERY",
               "financial_decision": "NO-GO", "live_trading": "DISABLED",
               "source_tree_matches_prior_pin": True, "execution_costs_verified": False,
               "replacement_source_authorized": False, "source_permission_inferred_from_absence_of_stop": False,
               "paper_qualified_days": 0, "real_capital_authorized_usd": 0}, "DEX_SOURCE_SCOPE")
    fields(p, {"classification": "RUNTIME_SLOT_PREFLIGHT_NOT_MARKET_DATA",
               "decision": "PAIR_SOURCE_OUTAGE_COOLDOWN", "capture": False,
               "read_only_quoter_is_filled_order": False}, "DEX_PREFLIGHT")
    fields(a, {"classification": "SCHEDULE_AND_SOURCE_OPERATIONAL_AUDIT_NOT_PAPER_OR_EXECUTION",
               "qualification_adapter_implemented": False, "qualified_prospective_paper_days": 0,
               "actual_paper_account_performance": None, "host_uptime_or_alert_delivery_proven": False,
               "required_closed_cycles": 100, "required_contiguous_timely_pairs": 194,
               "required_qualified_paper_days": 90, "independent_follower_costs_verified": False},
           "DEX_OPERATIONS_SCOPE")
    equal(h["longest_timely_pairs"], p["existing_longest_contiguous_timely"], "TIMELY_LONGEST_BINDING")
    equal(h["distinct_complete_pairs"], p["existing_valid_paired_bar_count"], "PAIRED_COUNT_BINDING")
    equal(h["source_manifest_files"], p["existing_source_file_count"], "CAPTURE_COUNT_BINDING")
    fields(r, {"kind": "ARZ_DIAGNOSTIC_SHADOW_REGISTRATION_V1", "source_only": True,
               "allow_fill_or_qualification": False, "actual_fills": 0, "hypothetical_fills": 0,
               "pnl_usdc": None, "paper_qualified_days": 0}, "SHADOW_SOURCE_ONLY")
    fields(s, {"kind": "ARZ_SHADOW_STATUS_NOT_QUALIFIED_PAPER", "actual_fills": 0,
               "hypothetical_fills": 0, "pnl_usdc": None, "qualified_account_performance": None,
               "paper_qualified_days": 0, "registration_sha256": PINS["shadow_registration"][3],
               "protocol": r["protocol"], "registered_at_utc": r["registered_at_utc"],
               "first_eligible_close_utc": r["first_eligible_close_utc"]}, "SHADOW_STATUS")
    cost = d["retained_cost"]
    fields(cost, {"classification": "GIT_PINNED_RETAINED_READ_ONLY_COHORT_AUDIT_NOT_EXECUTION_PROOF",
                  "complete_executable_costs_verified": False, "actual_total_execution_cost_usdc": None,
                  "paid_execution_fee_observations": 0, "qualified_signal_plus60_buy_sell_pairs": 0,
                  "real_capital_authorized_usdc": 0}, "DEX_COST_SCOPE")
    equal(cost["counts"]["matched_capture_files"], h["source_manifest_files"], "DEX_COST_CAPTURE_BINDING")
    equal(cost["manifest_sha256"], h["pinned_list_sha256"], "DEX_COST_MANIFEST_BINDING")
    fields(cost["counts"], {"delay_flag_true_records": 0, "nonnull_actual_network_fee_records": 0,
                            "records_with_nonnull_failed_attempt_cost_usdc": 0},
           "DEX_COST_ACTUAL_EVIDENCE")
    native = d["native_history"]
    fields(native["data"], {"historical_warmup_met": True, "complete_onchain_raw_logs_verified": False},
           "NATIVE_HISTORICAL_ONLY")
    fields(native["financial"], {"qualified_dex_delayed_roundtrips": 0,
                                 "qualified_prospective_days": 0, "live_trading": "DISABLED"},
           "NATIVE_HISTORICAL_FINANCIAL")
    cost_aware, weekly, broader = (d[k] for k in ("cost_aware", "weekly", "broader"))
    for name, result in (("cost_aware", cost_aware["decision"]), ("weekly", weekly["decision"])):
        fields(result, {"financial_decision": "NO_GO", "live_trading": "DISABLED",
                        "profitability_proved": False, "fresh_untouched_oos_verified": False,
                        "verified_execution_costs": False, "qualified_prospective_days": 0}, name)
    equal(cost_aware["combined_new_runs"]["all_numeric_gates_pass"], 0, "COST_AWARE_REJECTION")
    equal(weekly["counts"]["candidate_individual_all_numeric_pass_count"], 0, "WEEKLY_REJECTION")
    fields(broader["experiments"]["daily"], {"all_numeric_pass": 0}, "DAILY_REJECTION")
    equal(broader["experiments"]["fresh_untouched_oos"], False, "DAILY_NO_UNTOUCHED_OOS")
    intraday = intraday_diagnostics(d["intraday"])

    t, tv, ts = (d[k] for k in ("toobit_docs", "toobit_verification", "toobit_synthetic"))
    fields(t, {"classification": "OFFICIAL_DOCUMENTATION_REVIEW_ONLY_NO_TOOBIT_API_MARKET_OR_ACCOUNT_ACCESS",
               "account_region_eligibility_verified": False, "actual_api_approval_verified": False,
               "actual_account_maker_fee": None, "actual_account_taker_fee": None,
               "actual_execution_cost": None, "actual_toobit_api_market_records": 0,
               "actual_toobit_account_records": 0, "api_zero_fee_promotion_applies": False,
               "authorized_capital_quote": 0, "current_pair_and_fee_asset_verified": False,
               "financial_decision": "NO-GO", "live_trading": "DISABLED", "venue_activation": "DISABLED"},
           "TOOBIT_OFFICIAL_DOCUMENT_SCOPE")
    fields(tv, {"actual_toobit_api_market_calls": 0, "toobit_account_calls": 0,
                "actual_profit_proven": False, "venue_activation": "DISABLED", "authorized_capital_quote": 0},
           "TOOBIT_SOFTWARE_TEST_SCOPE")
    for key in ("toobit_docs", "toobit_synthetic"):
        equal(tv["file_hashes"][PINS[key][0]]["sha256"], PINS[key][3], "TOOBIT_REPORT_BINDING")
    fields(ts, {"profile": "SYNTHETIC_TEST_ONLY", "mode": "STATIC_SNAPSHOT_DIAGNOSTIC",
                "actual_taker_fee_rate": None, "actual_maker_fee_rate": None, "actual_fee_asset": None,
                "actual_total_cost_quote": None, "actual_net_pnl_quote": None, "causal_signal_claim_proven": False,
                "actual_api_trading_approval_verified": False, "account_or_region_eligibility_verified": False,
                "compound_profit_verified": False, "full_market_order_rules_verified": False,
                "network_access_performed": False, "provider_provenance_or_clock_independently_authenticated": False,
                "api_zero_fee_promotion_applies": False, "zero_fee_sensitivity_is_manual_only_not_bot_baseline": True,
                "authorized_capital_quote": 0, "live_trading": "DISABLED", "venue_activation": "DISABLED"},
           "TOOBIT_SYNTHETIC_SCOPE")
    require(any(s.get("url") == "https://www.toobit.com/en-US/support/terms-of-service" and
                "Europe and Iran included in restricted regions" in s.get("finding", "")
                for s in t["official_sources"]), "TOOBIT_DOCUMENTED_RESTRICTIONS_MISSING")
    for side, expected in (("maker", "3/4000"), ("taker", "1/1000")):
        equal(t["official_approved_api_"+side+"_rate_fraction"], expected, "TOOBIT_DOCUMENTED_RATE")
        equal(t["official_approved_api_"+side+"_rate_fraction"],
              ts["public_approved_api_fixed_"+side+"_rate_fraction"], "TOOBIT_DOCUMENTED_RATE_BINDING")

    cb = d["coinbase"]
    fields(cb, {"scope": "COINBASE_POINT_IN_TIME_INDEPENDENT_DIAGNOSTIC_ONLY",
                "snapshot_status": "PASS_SINGLE_SNAPSHOT", "continuous_uptime_verified": False,
                "dex_health_verified_by_this_report": False, "toobit_health_verified": False,
                "actual_fill_verified": False, "paper_credit": 0}, "COINBASE_SNAPSHOT_SCOPE")
    equal(set(cb["pairs"]), {"BTC-USD", "ETH-USD"}, "COINBASE_PAIR_IDENTITY")
    for pair in cb["pairs"].values():
        fields(pair["candles"], {"candle_window_valid": True, "missing_completed_candles": 0,
                                "prior_export_mismatches": 0}, "COINBASE_CANDLE_SNAPSHOT")
        fields(pair["book"], {"book_valid": True}, "COINBASE_BOOK_SNAPSHOT")
        equal(pair["upstream_statuses"], [200, 200], "COINBASE_HTTP_RESULT")

    source_groups = intraday["source_groups"]
    base = [
        gate("AUTHORIZED_SOURCE_ACCESS", "UNVERIFIED", {"replacement_source_authorized": False},
             "Permitted source entitlement and a separately registered source/venue; respect recorded cooldown and explicit access stops.",
             "PROVIDER_AND_OPERATOR", ("collector", "preflight")),
        gate("CONTIGUOUS_PROSPECTIVE_DATA", "KNOWN_BELOW_REQUIREMENT",
             {"stored_captures": h["source_manifest_files"], "complete_pairs": h["distinct_complete_pairs"],
              "timely_pairs": h["distinct_timely_pairs"], "longest_timely": h["longest_timely_pairs"],
              "required_timely": a["required_contiguous_timely_pairs"],
              "historical_indexed_pairs_not_forward": native["data"]["completed_4h_pairs"],
              "earliest_same_source_recheck_from_saved_preflight_utc": h["cooldown_recheck_earliest_utc"],
              "latest_complete_bar_from_saved_report_utc": h["latest_complete_bar_close_utc"]},
             "194 consecutive genuine future paired 4h first-seen observations; no retrospective fill-in or alternative-provider substitution.",
             "AUTHORIZED_SOURCE_AND_ELAPSED_TIME", ("collector", "preflight", "operations", "native_history")),
        gate("NATIVE_EXECUTABLE_ALL_IN_COSTS", "KNOWN_MISSING_MEASUREMENT",
             {"matched_archives": cost["counts"]["matched_capture_files"], "quote_records": cost["counts"]["all_quote_records"],
              "qualified_causal_roundtrips": cost["qualified_signal_plus60_buy_sell_pairs"],
              "paid_execution_fee_observations": cost["paid_execution_fee_observations"],
              "actual_total_execution_cost_usdc": None},
             "$20 BUY and SELL causal +60s exact-route evidence and complete measured gas/conversion/fees/impact/failure costs; no funded order.",
             "PERMITTED_EXECUTION_DATA_AND_INDEPENDENT_AUDIT", ("retained_cost", "native_history")),
        gate("HISTORICAL_NUMERIC_REQUIREMENTS", "KNOWN_NO_PASS_REVIEWED_ROWS",
             {"intraday_native_rows": source_groups["NATIVE_BASE_4H"],
              "cost_aware_family_numeric_passes": cost_aware["combined_new_runs"]["all_numeric_gates_pass"],
              "weekly_family_numeric_passes": weekly["counts"]["candidate_individual_all_numeric_pass_count"]},
             "A separately frozen candidate with valid independent cycles, stress and base positive net returns, PF, drawdown and adjusted lower bound.",
             "QUANT_RESEARCH_AND_INDEPENDENT_AUDIT", ("intraday", "weekly", "cost_aware")),
        gate("UNTOUCHED_OUT_OF_SAMPLE", "UNVERIFIED", {"fresh_untouched_oos_verified": False},
             "Externally time-bound preregistration before a still unseen independent window; raw source and immutable runtime/ledger binding.",
             "QUANT_RESEARCH_AND_ELAPSED_TIME", ("intraday", "weekly", "cost_aware")),
        gate("QUALIFIED_PAPER", "KNOWN_BELOW_REQUIREMENT",
             {"registered_shadow_is_source_only": True, "registration_status_snapshot": s["kind"],
              "observed_shadow_slots_at_registration_status": s["observed_diagnostic_slots"],
              "qualified_days_at_snapshot": s["paper_qualified_days"], "required_days": a["required_qualified_paper_days"],
              "actual_pnl": None},
             "After financial qualification, an independently registered and reviewed full-account paper protocol; 90 genuinely elapsed qualified days (180 for H4).",
             "INDEPENDENT_TIME_AND_QUALIFICATION", ("shadow_status", "shadow_registration", "operations")),
        gate("HOST_OPERATIONS", "UNVERIFIED", {"host_uptime_or_alert_delivery_proven": False},
             "Separate authorized supervised host; delivered alerts, recovery, rollback, stop/restart and uptime evidence.",
             "USER_AUTHORIZATION_AND_OPERATOR", ("operations",)),
    ]
    toobit = [
        gate("ACCOUNT_AND_REGION_ELIGIBILITY", "UNVERIFIED_EXTERNAL_REQUIRED",
             {"account_region_eligibility_verified": False, "review_date": t["review_date"],
              "published_restricted_regions_include_europe_and_iran": True, "personal_region_claim": None},
             "Official provider confirmation of the user's specific region/access eligibility and integration/data-use permission; no circumvention.",
             "USER_AND_TOOBIT_OFFICIAL_SUPPORT", ("toobit_docs",)),
        gate("SPOT_API_APPROVAL", "UNVERIFIED_EXTERNAL_REQUIRED", {"actual_api_approval_verified": False},
             "Explicit written spot API approval for the eligible account and supported pair(s); no credentials in research artifacts.",
             "USER_AND_TOOBIT_OFFICIAL_SUPPORT", ("toobit_docs", "toobit_synthetic")),
        gate("VENUE_NATIVE_MARKET_OBSERVATIONS", "KNOWN_MISSING_MEASUREMENT",
             {"actual_toobit_api_market_records": t["actual_toobit_api_market_records"],
              "actual_toobit_account_records": t["actual_toobit_account_records"],
              "market_rules_verified": False, "provider_clock_authenticated": False},
             "After permitted access, independently retained exact Toobit spot symbol, market rules, raw candle/order-book/time evidence and prospective coverage.",
             "ELIGIBLE_SOURCE_AND_OPERATOR", ("toobit_docs", "toobit_synthetic")),
        gate("VENUE_EXECUTABLE_ALL_IN_COSTS", "KNOWN_MISSING_MEASUREMENT",
             {"actual_execution_cost": None, "actual_maker_fee": None, "actual_taker_fee": None,
              "published_approved_spot_api_maker_rate_fraction": t["official_approved_api_maker_rate_fraction"],
              "published_approved_spot_api_taker_rate_fraction": t["official_approved_api_taker_rate_fraction"],
              "api_zero_fee_promotion_applies": False, "synthetic_book_test_only": True},
             "Account/symbol-specific actual API fees, fill/latency/partial fill/reject and depth/impact observations; no zero-fee or synthetic book assumption.",
             "TOOBIT_APPROVED_EVIDENCE_AND_INDEPENDENT_AUDIT", ("toobit_docs", "toobit_synthetic")),
        gate("VENUE_NATIVE_HISTORICAL_AND_OOS", "UNVERIFIED",
             {"reviewed_native_toobit_candidate_rows": 0, "proxy_rows_transfer_qualification": False},
             "A separately preregistered Toobit spot replay on permitted native prices/market rules and independent untouched future evidence; neither Base, Coinbase nor Binance-mirror signals are proof.",
             "QUANT_RESEARCH_AND_ELIGIBLE_SOURCE", ("intraday", "toobit_docs")),
        gate("QUALIFIED_PAPER", "UNVERIFIED", {"qualified_toobit_days_at_snapshot": None,
             "source_only_base_shadow_days_transfer": False, "required_default_days": 90},
             "New venue-bound paper cohort after independent financial/economic qualification; 90 genuine days (180 for H4).",
             "INDEPENDENT_TIME_AND_QUALIFICATION", ("toobit_docs", "shadow_registration")),
        gate("HOST_OPERATIONS", "UNVERIFIED", {"venue_activation": "DISABLED", "host_uptime_proven": None},
             "Authorized independent host, tested persistent account-risk stops and actual alert/restore/recovery evidence.",
             "USER_AUTHORIZATION_AND_OPERATOR", ("toobit_docs", "operations")),
    ]
    coinbase = [
        gate("SINGLE_SNAPSHOT_MARKET_HEALTH", "DIAGNOSTIC_ONLY",
             {"market_pairs": sorted(cb["pairs"]), "http_200_count": sum(pair["upstream_statuses"].count(200) for pair in cb["pairs"].values()),
              "completed_hourly_rows": {symbol: row["candles"]["completed_candles"] for symbol, row in cb["pairs"].items()},
              "matching_previous_overlaps": {symbol: row["candles"]["prior_export_overlap"] for symbol, row in cb["pairs"].items()},
              "actual_fill_verified": False, "continuous_uptime_verified": False},
             "Source snapshot does not confer continuing feed, account, DEX, Toobit, or execution qualification.",
             "INDEPENDENT_RESEARCH_ONLY", ("coinbase",)),
        gate("HISTORICAL_NUMERIC_REQUIREMENTS", "KNOWN_NO_PASS_REVIEWED_ROWS",
             source_groups["COINBASE_PRIMARY_SPOT_USD_1H"],
             "A separately reviewed venue/source if ever chosen as an investment destination; no cross-venue transfer of prices, fees or cycles.",
             "QUANT_RESEARCH_AND_ELIGIBLE_SOURCE", ("intraday", "coinbase")),
    ]
    mirror = [
        gate("HISTORICAL_PROXY_NUMERICAL_DIAGNOSTICS", "KNOWN_NO_PASS_REVIEWED_ROWS",
             source_groups["BINANCE_LABELLED_MIRROR_4H"],
             "Third-party mirror history is retrospective research only; native venue proof and trading permissions are not established.",
             "QUANT_RESEARCH_ONLY", ("intraday",)),
    ]
    return {"BASE_DEX_WETH_USDC_CBBTC_USDC": base, "TOOBIT_SPOT_UNAPPROVED": toobit,
            "COINBASE_SPOT_RESEARCH_PROXY_ONLY": coinbase, "BINANCE_LABELLED_MIRROR_PROXY_ONLY": mirror}, intraday


def evaluate(root=ROOT):
    result = {"schema_version": 1, "scope": SNAPSHOT, "reviewed_main": REVIEWED_MAIN,
              "reviewed_tree": REVIEWED_TREE, "matrix_state": "INSUFFICIENT_EVIDENCE",
              "financial_decision": "NO-GO", "capital_authorization": False,
              "real_capital_authorized_usd": 0, "live_trading": "DISABLED",
              "cost_status": "COST_UNVERIFIED", "profitability_proved": False,
              "positive_stage_adapter_implemented": False,
              "all_venue_evidence_must_match": True, "current_live_source_health_proven": False,
              "current_account_eligibility_proven": False, "current_remote_head_checked_by_script": False,
              "requirements_unchanged": REQUIREMENTS.copy(), "artifact_checks": [], "artifact_errors": [],
              "venue_bound_blockers": None, "saved_intraday_diagnostics": None,
              "limitations": [
                  "Exact retained report bytes from a reviewed commit are not current live/API, underlying source authenticity, fresh OOS or a complete ledger.",
                  "Separate source clocks, cost models and venue/pairs never share qualification; historical, software and source-only results do not count as paper.",
                  "Only the reviewed negative evidence can be reconciled here. New positive claims need source-specific proof adapters and independent review, not a boolean or input override.",
                  "Account/region/provider permission and complete actual venue-specific costs remain unverified; no estimate is substituted for unknown.",
              ]}
    docs = {}
    for kind in sorted(PINS):
        try:
            docs[kind], receipt = pinned_read(root, kind)
            result["artifact_checks"].append(receipt)
        except (OSError, ValueError, UnicodeError, RecursionError, OverflowError) as exc:
            result["artifact_errors"].append({"kind": kind, "error": str(exc)[:160]})
    if result["artifact_errors"]:
        return result
    try:
        matrix, intraday = snapshot_matrix(docs)
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        result["artifact_errors"].append({"kind": "SEMANTIC_RECONCILIATION", "error": str(exc)[:160]})
        return result
    result.update(matrix_state="PINNED_NEGATIVE_EVIDENCE_RECONCILED", venue_bound_blockers=matrix,
                  saved_intraday_diagnostics=intraday)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.root)
    # Exclusive write: never silently replace an earlier audit.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({k: result[k] for k in ("matrix_state", "financial_decision",
                      "artifact_errors", "capital_authorization", "live_trading")}, sort_keys=True))
    return 2 if result["artifact_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
