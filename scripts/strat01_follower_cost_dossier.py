"""Offline retained Base capture cost audit and normalized follower dossier CLI."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from fractions import Fraction
from decimal import Decimal
from pathlib import Path
import re
from statistics import median

from arz.follower_cost_evidence import assess_dossier, strict_loads

PIN_SHA256 = "963c75c28d2d13ce82bc1ec7d6fada3ab9a4dd90dd482521e57dbe47a86ad7c9"
PINNED_COMMIT = "9843ccd2eb640a4c81c88b97903afe43bedc6c3c"
PROBE_COMMIT = "3c18794231354b5e1ce2a92fedf88ba7067b301b"
PROBE_SHA256 = "64f7e6baae304b1d79b04d66fca253ead186bf94e28f4f7918a41dcc17690dae"
PROBE_GIT_SHA1 = "7319cd3c3436df496bfd41684207427422795610"


def parse_json(raw):
    def pairs(xs):
        obj = {}
        for k, v in xs:
            if k in obj:
                raise ValueError(f"Duplicate key {k}")
            obj[k] = v
        return obj

    def constant(x):
        raise ValueError(f"Nonfinite JSON {x}")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=Decimal, parse_constant=constant)


def git_sha(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def positive_decimal_integer(s):
    if type(s) is not str or re.fullmatch(r"[1-9][0-9]*", s) is None:
        raise ValueError("Nonpositive/invalid source integer")
    return int(s)


def summarized(values):
    if not values:
        return None
    # Round up rational USDC amounts to display micro-USDC. This is only
    # a partial hypothetical scenario, not an upper bound on actual fees.
    def micro(v):
        n = v * 1_000_000
        return (n.numerator + n.denominator - 1) // n.denominator
    return {"minimum_usdc_atomic_ceiling": micro(min(values)),
            "median_usdc_atomic_ceiling": micro(median(values)),
            "maximum_usdc_atomic_ceiling": micro(max(values))}


def audit_retained(root: Path, manifest_file: Path, same_block_file: Path):
    manifest_bytes = manifest_file.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != PIN_SHA256:
        raise ValueError("Pinned manifest bytes mismatch")
    manifest = parse_json(manifest_bytes)
    if manifest["repo"] != "DashSaman/Arz" or manifest["commit"] != PINNED_COMMIT:
        raise ValueError("Wrong pinned repository/revision")
    counts, successful_by_asset, unavailable_by_asset = Counter(), Counter(), Counter()
    seen_paths, gas_by_block, weth_by_block = set(), {}, {}
    root = root.resolve()
    for entry in manifest["files"]:
        path = entry["path"]
        if not re.fullmatch(r"reports/strat01/forward/[0-9]{8}T[0-9]{6}Z\.json", path) or path in seen_paths:
            raise ValueError("Unexpected/duplicate capture path")
        seen_paths.add(path)
        local = root / path
        if local.resolve().relative_to(root).as_posix() != path or local.is_symlink() or not local.is_file():
            raise ValueError("Capture path identity mismatch")
        raw = local.read_bytes()
        if len(raw) != entry["bytes"] or git_sha(raw) != entry["git_blob_sha1"]:
            raise ValueError(f"Pinned capture bytes differ: {path}")
        d = parse_json(raw)
        counts["matched_capture_files"] += 1
        if d.get("chain_id") != 8453 or d.get("any_order_broadcast") is not False:
            raise ValueError("Unexpected chain/broadcast flag")
        data = d.get("data") or {}
        quotes = data.get("quotes") or []
        if quotes:
            counts["files_with_quote_records"] += 1
        for q in quotes:
            counts["all_quote_records"] += 1
            if q.get("asset") not in {"WETH", "cbBTC"}:
                raise ValueError("Unexpected asset")
            if q.get("status") == "UNAVAILABLE":
                unavailable_by_asset[q["asset"]] += 1
                continue
            if (q.get("status") != "READ_ONLY_SNAPSHOT_NOT_ORDER" or q.get("amount_in_usdc") != "20"
                    or q.get("executed_order") is not False or q.get("pool_fee_included_in_output") is not True):
                raise ValueError("Unexpected capture quote type/size")
            if type(q.get("source_response_sha256")) is not str or not re.fullmatch(r"[0-9a-f]{64}", q["source_response_sha256"]):
                raise ValueError("Missing quote source digest")
            amount = positive_decimal_integer(q["amount_out_atomic"])
            decimals = 18 if q["asset"] == "WETH" else 8
            if Fraction(q["amount_out_tokens"]) != Fraction(amount, 10**decimals):
                raise ValueError("Token amount/atom disagreement")
            if q["block"] != data["block"] or q["block_time"] != data["block_timestamp"]:
                raise ValueError("Capture quote/block mismatch")
            successful_by_asset[q["asset"]] += 1
            for key in ("signal_observed_time", "actual_L1_usd", "actual_L2_usd",
                        "failed_attempt_cost_usdc", "quote_to_inclusion_slippage_usdc", "realized_pnl_usdc"):
                if q.get(key) is not None:
                    counts[f"records_with_nonnull_{key}"] += 1
            if q.get("simulated_follower_delay_verified") is True:
                counts["delay_flag_true_records"] += 1
            if q["asset"] == "WETH":
                block = q["block"]
                if block in weth_by_block and weth_by_block[block] != amount:
                    raise ValueError("WETH snapshot disagreement at same block")
                weth_by_block[block] = amount
        g = data.get("network_cost_source", {})
        if g.get("status") == "HYPOTHETICAL_SIZE_ONLY_PINNED_BLOCK_COST_SOURCE":
            counts["hypothetical_oracle_records"] += 1
            if g.get("unsigned_tx_size_assumption_bytes") != 300 or g.get("actual_fee_paid_proven") is not False:
                raise ValueError("Unexpected cost source semantics")
            block = data["block"]
            tup = (positive_decimal_integer(g["l1_upper_bound_wei"]),
                   positive_decimal_integer(g["l2_basefee_per_gas_wei"]))
            if block in gas_by_block and gas_by_block[block] != tup:
                raise ValueError("Oracle disagreement at same block")
            gas_by_block[block] = tup
        elif g.get("status") == "UNAVAILABLE":
            counts["unavailable_oracle_records"] += 1
        else:
            counts["missing_oracle_records"] += 1
        if g.get("actual_network_fee_usdc") is not None:
            counts["nonnull_actual_network_fee_records"] += 1
    if len(seen_paths) != 275:
        raise ValueError("Unexpected pinned capture cardinality")
    shared = sorted(set(gas_by_block) & set(weth_by_block))
    scenarios = []
    for gas_units in (100_000, 200_000, 350_000):
        # $20 / WETH amount from same-block one-way Quoter, NOT unbiased rate.
        # Multiplication cancels 1e18 wei/ETH and WETH atomic decimals.
        values = [Fraction((gas_by_block[b][0] + gas_units*gas_by_block[b][1])*20, weth_by_block[b]) for b in shared]
        scenarios.append({"assumed_l2_gas_units": gas_units, "assumed_unsigned_tx_bytes": 300,
                          "observed_blocks": len(shared), **(summarized(values) or {})})
    probe_raw = same_block_file.read_bytes()
    if hashlib.sha256(probe_raw).hexdigest() != PROBE_SHA256 or git_sha(probe_raw) != PROBE_GIT_SHA1:
        raise ValueError("Historical same-block probe hash mismatch")
    probe = parse_json(probe_raw)
    pairs = []
    for q in probe["quote_simulations"]:
        if q["input_usdc"] != 20:
            continue
        if (q["block"] != probe["base_block"] or q["raw_input_units"] != 20_000_000
                or q["label"] != "UNISWAP_V3_QUOTER_SIMULATION_NOT_FILLED" or q["actual_network_fee_usdc"] is not None):
            raise ValueError("Wrong historical probe")
        reverse = Fraction(q["same_block_reverse_usdc_before_network_cost"])
        gap = Fraction(q["same_block_roundtrip_pool_fee_impact_usdc"])
        if 20 - reverse != gap:
            raise ValueError("Historical quote gap arithmetic disagreement")
        pairs.append({"asset": q["asset"], "buy_usdc_atomic": 20_000_000,
                      "reverse_usdc_atomic": int(reverse * 1_000_000),
                      "quote_gap_usdc_atomic_ex_network": int(gap * 1_000_000)})
    if len(pairs) != 2 or {x["asset"] for x in pairs} != {"WETH", "cbBTC"}:
        raise ValueError("Missing historical probe asset")
    expected = ("records_with_nonnull_signal_observed_time", "records_with_nonnull_actual_L1_usd",
                "records_with_nonnull_actual_L2_usd", "records_with_nonnull_failed_attempt_cost_usdc",
                "records_with_nonnull_quote_to_inclusion_slippage_usdc", "records_with_nonnull_realized_pnl_usdc",
                "delay_flag_true_records", "nonnull_actual_network_fee_records")
    for field in expected:
        # The pinned data contract is deliberately negative; a newly populated
        # component cannot be silently reclassified without independent review.
        if counts[field] != 0:
            raise ValueError("Unexpected nonnull field in pinned negative cohort: " + field)
        counts[field] = 0
    return {
        "classification": "GIT_PINNED_RETAINED_READ_ONLY_COHORT_AUDIT_NOT_EXECUTION_PROOF",
        "pinned_main": PINNED_COMMIT, "manifest_sha256": PIN_SHA256,
        "counts": dict(counts), "same_block_read_only_buy_snapshot_counts": dict(successful_by_asset),
        "unavailable_quote_record_counts": dict(unavailable_by_asset),
        "qualified_signal_plus60_buy_sell_pairs": 0, "paid_execution_fee_observations": 0,
        "historical_same_block_probe": {"source_commit": PROBE_COMMIT, "source_sha256": PROBE_SHA256,
            "source_git_blob_sha1": PROBE_GIT_SHA1, "source_pr": 28, "source_main_merged": False,
            "run_url": probe["observed_run_url"], "block": probe["base_block"], "rows": pairs,
            "limitation": "Same-block read-only Quoter reverse; no +60s causal signal or paid network cost; not a fill."},
        "gas_scenario_partial": {"classification": "OBSERVED_BASE_FEE_AND_L1_SIZE_SCENARIO_WITH_HYPOTHETICAL_L2_GAS_NOT_PAID",
            "unique_gas_oracle_blocks": len(gas_by_block), "same_block_weth_buy_proxy_blocks": len(shared),
            "scenarios": scenarios, "unknown": ["actual_router_gas_used", "actual_tx_size", "l2_priority_fee",
             "operator_fee", "actual_L1_paid", "real_ETH_USDC_conversion", "approval", "failure", "slippage", "MEV", "operations"],
            "warning": "Uses biased same-block 20-USDC WETH quote-implied conversion and assumes transaction bytes/gas units. "
                       "The values omit unknowns; they are neither actual total nor safe upper/lower bounds and cannot calibrate or approve investment."},
        "actual_total_execution_cost_usdc": None, "new_market_requests": 0,
        "complete_executable_costs_verified": False, "financial_decision": "NO-GO",
        "live_trading": "DISABLED", "real_capital_authorized_usdc": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit")
    audit.add_argument("--root", type=Path, required=True)
    audit.add_argument("--manifest", type=Path, required=True)
    audit.add_argument("--same-block-probe", type=Path, required=True)
    audit.add_argument("--output", type=Path, required=True)
    dossier = sub.add_parser("validate")
    dossier.add_argument("--dossier", type=Path, required=True)
    dossier.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "audit":
        result = audit_retained(args.root, args.manifest, args.same_block_probe)
    else:
        result = assess_dossier(strict_loads(args.dossier.read_text(encoding="utf-8")))
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
