"""Reconcile a pinned public Base swap sample, not strategy or wallet costs.

Offline and read-only; compares retained normalized provider records. No RPC,
wallet, orders, financial decision or authentication of provider bytes.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

from arz.follower_cost_evidence import MARKETS, USDC, strict_loads

PINS = {
    "WETH.jsonl": "4c7fd039b8cb3c0b084c3b284ec8147d0bf10fa7e3f2155884a25601658d74cf",
    "cbBTC.jsonl": "2e28b0a6a8e10341f226fcf2b241f522cc16346962c639fbccf2205a5d1041c3",
    "WETH.meta.json": "36d7f93690899cd24bfffeecaafaf75080391315317148f8b342590caab8e2bb",
    "cbBTC.meta.json": "32398d34b21aa5c928a360953e72a2016757013d49eb5505e755fdcfdab9a3d2",
    "WETH_SELL.json": "dd5c7aaf37bd60e4831baf9190a163dce7d58518968e7572d40cd463176999f0",
    "cbBTC_BUY.json": "2cdbf61890335bf443bd15bc7c81eb99613a4f4ed7cc40422770661a24809cc5",
    "cbBTC_SELL.json": "ea0cdd916ebf6793746496eada23575e9268222600c1043493e18d3941b9e280",
}
SWAP_TOPIC = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"
TRADE_ID = re.compile(r"base_([1-9][0-9]*)_(0x[0-9a-f]{64})_([0-9]+)_([0-9]+)")
ASSET_DECIMALS = {"WETH": 18, "cbBTC": 8}
SOURCE = "https://base.blockscout.com/api/v2/transactions/"
U256 = 2 ** 256


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned_read(path: Path):
    raw = path.read_bytes()
    require(path.name in PINS and hashlib.sha256(raw).hexdigest() == PINS[path.name],
            f"Pinned input differs: {path.name}")
    return raw.decode("utf-8", errors="strict")


def uint_string(value):
    require(type(value) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,77})", value),
            "Expected bounded decimal uint string")
    n = int(value)
    require(n < U256, "Integer exceeds uint256")
    return n


def utc(value):
    require(type(value) is str, "Missing timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(result.utcoffset() == timedelta(0), "Non-UTC timezone")
    return result


def decimal_string(value):
    require(type(value) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,47})(?:\.[0-9]{1,48})?", value),
            "Expected unsigned plain decimal string")
    return Decimal(value)


def atoms_exact(value, decimals):
    atoms = Fraction(decimal_string(value)) * 10**decimals
    require(atoms.denominator == 1 and 0 < atoms < U256, "Unaligned or invalid token amount")
    return atoms.numerator


def normalize_trade(asset, row):
    token, _ = MARKETS[asset]
    require(type(row) is dict, "Trade object expected")
    m = TRADE_ID.fullmatch(row["id"])
    require(m is not None, "Pool trade id format")
    block, tx_hash, log_index = int(m[1]), m[2], int(m[3])
    require(type(row["block_number"]) is int and block == row["block_number"]
            and tx_hash == row["tx_hash"], "Pool trade id inconsistent")
    time = utc(row["block_timestamp"])
    td = (row["from_token_address"].lower(), row["to_token_address"].lower())
    if td == (USDC, token):
        side, quote_amount, asset_amount = "BUY", row["from_token_amount"], row["to_token_amount"]
    elif td == (token, USDC):
        side, quote_amount, asset_amount = "SELL", row["to_token_amount"], row["from_token_amount"]
    else:
        raise ValueError("Wrong token addresses")
    # The provider's `kind` depends on its pool orientation. It is not our side.
    require(row["kind"] in {"buy", "sell"}, "Unexpected provider label")
    require(decimal_string(asset_amount) > 0, "Nonpositive traded asset amount")
    return {"id": row["id"], "block": block, "tx_hash": tx_hash, "log_index": log_index,
            "timestamp_utc": time.isoformat().replace("+00:00", "Z"), "side": side,
            "provider_kind": row["kind"], "usdc_atomic": atoms_exact(quote_amount, 6),
            "provider_asset_amount": asset_amount}


def choose(asset, rows, expected_n=300):
    require(len(rows) == expected_n, "Wrong trade cardinality")
    data = [normalize_trade(asset, r) for r in rows]
    ids = {x["id"] for x in data}
    events = {(x["block"], x["tx_hash"], x["log_index"]) for x in data}
    require(len(ids) == len(data) and len(events) == len(data), "Duplicate event")
    tx_counts = Counter((x["block"], x["tx_hash"]) for x in data)
    result = {}
    for side in ("BUY", "SELL"):
        rows = [x for x in data if x["side"] == side]
        eligible = [x for x in rows if 15_000_000 <= x["usdc_atomic"] <= 25_000_000]
        selected = min(eligible, key=lambda x: (abs(x["usdc_atomic"] - 20_000_000), x["id"])) if eligible else None
        result[side] = {"event_count": len(rows),
                        "provider_kind_differs_from_strategy_side": sum(x["provider_kind"].upper() != side for x in rows),
                        "events_15_to_25_usdc": len(eligible), "selected": selected,
                        "same_asset_events_same_transaction_in_sample": tx_counts[(selected["block"], selected["tx_hash"])] if selected else None}
    return result


def signed256(n):
    return n - U256 if n >= U256 // 2 else n


def decode_swap(log):
    require(log["topics"] == [SWAP_TOPIC], "Unexpected selected Swap topic")
    data = log["data"]
    require(type(data) is str and re.fullmatch(r"0x[0-9a-fA-F]{320}", data), "Unexpected Swap ABI data")
    words = [int(data[i:i+64], 16) for i in range(2, 322, 64)]
    amount0, amount1 = signed256(words[0]), signed256(words[1])
    require((amount0 < 0 < amount1) or (amount1 < 0 < amount0), "Non-opposing swap signed amounts")
    require(0 < words[2] < 2**160 and 0 <= words[3] < 2**128, "Invalid ABI price/liquidity")
    require(-887272 <= signed256(words[4]) <= 887272, "Invalid V3 tick or sign extension")
    return amount0, amount1


def amount_reconciliation(asset, provider_amount, abi_atoms):
    d = decimal_string(provider_amount)
    places = max(0, -d.as_tuple().exponent)
    provider_atoms = Fraction(d) * 10**ASSET_DECIMALS[asset]
    delta = provider_atoms - abi_atoms
    resolution = Fraction(10**ASSET_DECIMALS[asset], 10**places)
    if delta:
        require(asset == "WETH" and places < ASSET_DECIMALS[asset] and abs(delta) <= resolution / 2,
                "Provider token amount disagrees with ABI beyond declared display precision")
    return {"asset_atomic_from_abi": abi_atoms, "provider_asset_amount_display": provider_amount,
            "provider_minus_abi_atomic_exact_fraction": str(delta),
            "provider_display_resolution_atomic_exact_fraction": str(resolution),
            "amount_match": "EXACT" if delta == 0 else "WITHIN_HALF_LAST_DISPLAYED_DECIMAL_PLACE"}


def reconcile(asset, selected, evidence, same_tx_events):
    receipt, log = evidence["receipt"], evidence["log_matches"]
    require(evidence["asset"] == asset and len(log) == 1, "Wrong asset or ambiguous event match")
    log = log[0]
    tx = selected["tx_hash"]
    require(evidence["transaction_url"] == SOURCE + tx and evidence["logs_url"] == SOURCE + tx + "/logs",
            "Source URL not bound to selected transaction")
    require(receipt["status"] == "ok" and receipt["result"] == "success" and receipt["hash"] == tx
            and log["transaction_hash"] == tx and receipt["block_number"] == selected["block"]
            and log["block_number"] == selected["block"] and log["index"] == selected["log_index"]
            and log["address"].lower() == MARKETS[asset][1]
            and utc(receipt["timestamp"]) == utc(selected["timestamp_utc"]), "Wrong event or receipt identity")
    amount0, amount1 = decode_swap(log)
    # Base Uniswap V3 token0/token1 sorted lexicographically by token address.
    token = MARKETS[asset][0]
    token0, token1 = sorted((token, USDC))
    signed_usdc, signed_asset = (amount0, amount1) if token0 == USDC else (amount1, amount0)
    side = "BUY" if signed_usdc > 0 else "SELL"
    require(side == selected["side"] and abs(signed_usdc) == selected["usdc_atomic"],
            "ABI trade direction or exact USDC amount mismatch")
    qty = amount_reconciliation(asset, selected["provider_asset_amount"], abs(signed_asset))
    gas, effective, base, l1, burn, priority = map(lambda k: uint_string(receipt[k]),
        ("gas_used", "gas_price", "base_fee_per_gas", "l1_fee", "transaction_burnt_fee", "priority_fee"))
    require(0 < gas <= uint_string(receipt["gas_limit"]) and 0 < base <= effective <= uint_string(receipt["max_fee_per_gas"])
            and effective - base <= uint_string(receipt["max_priority_fee_per_gas"]), "Inconsistent gas limits")
    l2 = gas * effective
    require(burn == gas * base and priority == gas * (effective - base) and burn + priority == l2,
            "L2 burn/priority identity mismatch")
    fee = receipt["fee"]
    require(fee["type"] == "actual" and uint_string(fee["value"]) == l2 + l1,
            "Reported actual L1+L2 fee identity mismatch")
    require(receipt["historic_exchange_rate"] is None, "Historic FX assertion requires independent validation")
    rate = decimal_string(receipt["exchange_rate"])
    require(rate > 0, "Nonpositive illustrative current exchange rate")
    other_count = evidence["reported_other_log_count"]
    require(type(other_count) is int and other_count >= 0, "Invalid other log count")
    # Use exact decimal product; current rate is not historical, nor ETH/USDC.
    with localcontext() as ctx:
        ctx.prec = max(100, len(str(l2+l1)) + len(rate.as_tuple().digits) + 32)
        usd_illustration = format(Decimal(l2+l1) * rate / Decimal(10**18), "f")
    return {"classification": "INDEXED_PUBLIC_TRANSACTION_FEE_AND_SWAP_EVENT_RECONCILIATION_ONLY",
            "transaction_url": evidence["transaction_url"], "logs_url": evidence["logs_url"],
            "token0_address": token0, "token1_address": token1,
            "amount0_signed_atomic": amount0, "amount1_signed_atomic": amount1,
            **qty, "exact_usdc_amount_match": True, "transaction_hash_block_timestamp_log_index_match": True,
            "gas_used": gas, "effective_gas_price_wei": effective, "base_fee_per_gas_wei": base,
            "priority_fee_per_gas_wei": effective - base,
            "reported_burnt_l2_base_wei": burn, "reported_l2_priority_wei": priority,
            "reconciled_l2_wei": l2, "reported_l1_wei": l1,
            "explorer_reported_actual_fee_wei": l2+l1, "l1_plus_l2_identity_verified": True,
            "operator_fee_wei": None, "operator_fee_status": "UNKNOWN_NOT_PRESENT_IN_RETAINED_INDEXED_FIELDS",
            "whole_transaction_cost_not_allocated_to_swap_leg": True,
            "verified_wallet_paid_full_fee": False, "verified_complete_network_cost": False,
            "verified_independent_raw_receipt": False, "reported_other_log_count": other_count,
            "other_logs_pagination_remaining": evidence["other_logs_next_page"] is not None,
            "same_asset_events_same_transaction_in_sample": same_tx_events,
            "illustrative_current_eth_usd_exchange_rate": str(rate),
            "illustrative_current_usd_l1_plus_l2_not_historic": usd_illustration,
            "historic_usd_network_fee": None, "exact_usdc_fee": None}


def audit(trades_dir, explorer_dir):
    result, metadata, matched = {}, {}, 0
    for asset in ("WETH", "cbBTC"):
        meta = strict_loads(pinned_read(trades_dir / f"{asset}.meta.json"))["head"]
        expected_url = f"https://api.geckoterminal.com/api/v2/networks/base/pools/{MARKETS[asset][1]}/trades?trade_volume_in_usd_greater_than=0"
        require(meta["network"] == "base" and meta["pool_address"] == MARKETS[asset][1]
                and meta["source_url"] == expected_url and meta["count"] == 300 and meta["served_count"] == 300
                and meta["min_volume_usd"] == 0 and type(meta["observed_at_ms"]) is int,
                "Pinned request metadata does not match pool/count")
        metadata[asset] = meta
        rows = [strict_loads(line) for line in pinned_read(trades_dir / f"{asset}.jsonl").splitlines()]
        result[asset] = choose(asset, rows)
        for side, details in result[asset].items():
            path = explorer_dir / f"{asset}_{side}.json"
            if details["selected"] is None:
                require(path.name not in PINS, "Missing candidate but evidence pinned")
                details["reconciliation"] = None
                details["status"] = "NO_EVENT_IN_PRESPECIFIED_SIZE_BAND"
            else:
                evidence = strict_loads(pinned_read(path))
                details["reconciliation"] = reconcile(asset, details["selected"], evidence,
                    details["same_asset_events_same_transaction_in_sample"])
                details["status"] = "PUBLIC_EVENT_WITH_INDEXED_TRANSACTION_FEE_PARTIAL_COST_ONLY"
                matched += 1
    return {"schema": "ARZ_PUBLIC_POOL_COST_DIAGNOSTIC_V1", "chain_id": 8453,
            "input_classification": "LOCAL_PINNED_NORMALIZED_PUBLIC_PROVIDER_RECORDS_NOT_RAW_INDEPENDENT_RECEIPTS",
            "source_sha256": PINS, "input_event_count": 600,
            "selection": "One closest event per asset and token-address-derived side, inclusive 15–25 exact USDC (not USD), tie sorted by provider event id. No provider kind for strategy side.",
            "geckoterminal_normalized_request_metadata": metadata,
            "matched_public_transactions": matched, "qualified_exact_20_usdc_follower_pairs": 0,
            "matched_strategy_signal_or_quote": 0, "operator_fee_verified_count": 0,
            "actual_own_wallet_costs_proven": False, "complete_executable_costs_verified": False,
            "failure_mev_approval_fee_effect_and_operations_verified": False,
            "public_sample_representative_or_cost_distribution_established": False,
            "do_not_sum_unrelated_transactions_into_roundtrip": True,
            "investment_gate": "NO-GO", "authorized_capital_usdc": 0, "live_trading": "DISABLED",
            "assets": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trades-dir", type=Path, required=True)
    parser.add_argument("--explorer-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.trades_dir, args.explorer_dir)
    with args.output.open("x", encoding="utf-8") as f:
        f.write(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
