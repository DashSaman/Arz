"""Offline diagnostic contract for exact-$20 Base DEX follower round trips.

A hash of a normalized artifact binds its bytes, NOT its provider authenticity.
This module accepts no network calls, wallet inputs, paid receipts or authority
claims. It never advances the investment or paper-fill gate. A future adapter
must independently authenticate original provider-specific artifacts and timing.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

CHAIN_ID = 8453
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
MARKETS = {
    "WETH": ("0x4200000000000000000000000000000000000006",
             "0xd0b53d9277642d899df5c87a3966a349a798f224"),
    "cbBTC": ("0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf",
              "0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef"),
}
REFERENCE_USDC_ATOMIC = 20_000_000
POOL_FEE_PPM = 500
BAR_SECONDS = 14_400
MAX_SIGNAL_LAG = 3_600
FOLLOWER_MIN = 60
FOLLOWER_MAX = 90
EMBEDDED = ("pool_fee", "route_fee_or_zero", "spread_impact_at_quote")
EXTRAS = ("approval", "failed_attempts", "post_quote_adverse_move_including_mev", "operations")
SHA = re.compile(r"[0-9a-f]{64}")
ADDR = re.compile(r"0x[0-9a-f]{40}")
BLOCK = re.compile(r"0x[0-9a-f]{64}")
PROFILES = {"SYNTHETIC_TEST_ONLY", "LOCAL_NORMALIZED_UNAUTHENTICATED"}
SIGNAL_FIELDS = {"schema", "chain_id", "asset", "side", "first_seen_unix", "bar_closed_unix",
                 "bar_source_sha256", "strategy_sha256"}
QUOTE_FIELDS = {"schema", "kind", "chain_id", "asset", "side", "pool_address", "pool_fee_ppm",
                "router_address", "token_in", "token_out", "amount_in_atomic", "amount_out_atomic",
                "observed_at_unix", "block_timestamp_unix", "block_number", "block_hash",
                "signal_sha256", "expires_at_unix", "embedded_quote_costs"}
NETWORK_FIELDS = {"schema", "kind", "quote_sha256", "block_number", "block_hash", "asof_unix",
                  "l1_wei", "l2_gas_units", "l2_base_fee_wei_per_gas", "l2_priority_fee_wei_per_gas",
                  "operator_fee_wei", "operator_fee_fork", "operator_fee_scalar", "operator_fee_constant",
                  "eth_usdc_atomic_per_eth",
                  "l1_source_sha256", "l2_source_sha256", "operator_config_source_sha256",
                  "conversion_source_sha256"}
EXTRA_FIELDS = {"schema", "kind", "component", "quote_sha256", "asof_unix", "amount_usdc_atomic",
                "supporting_source_sha256"}
MAX_U256 = 2**256 - 1
MAX_USDC_ATOMIC = 10**12


class DossierError(ValueError):
    """Malformed/inconsistent evidence; caller must fail closed."""


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise DossierError(f"Duplicate key: {key}")
        out[key] = value
    return out


def _constant(value):
    raise DossierError(f"Nonfinite JSON constant: {value}")


def _no_float(_value):
    raise DossierError("No binary floats")


def strict_loads(text: str):
    if type(text) is not str:
        raise DossierError("Expected UTF-8 JSON text")
    if len(text) > 2_000_000:
        raise DossierError("JSON text too large")
    try:
        # Unneeded decimals/floats can otherwise silently lose precision.
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant,
                          parse_float=_no_float)
    except (ValueError, TypeError, RecursionError) as exc:
        raise DossierError(f"Invalid evidence JSON: {exc}") from exc


def _exact(value, fields, label):
    if type(value) is not dict or set(value) != set(fields):
        raise DossierError(f"{label}: fields do not match exact schema")


def _int(value, minimum, maximum, field):
    if type(value) is not int or not minimum <= value <= maximum:
        raise DossierError(f"Invalid integer {field}")
    return value


def _time(value, field):
    return _int(value, 1, 2**63 - 1, field)


def _matches(value, regex, field):
    if type(value) is not str or regex.fullmatch(value) is None:
        raise DossierError(f"Invalid {field}")
    return value


def _sha(value, field):
    return _matches(value, SHA, field)


def _artifact(wrapped, fields, schema, label):
    _exact(wrapped, {"sha256", "content_utf8"}, label)
    digest = _sha(wrapped["sha256"], label + " digest")
    raw = wrapped["content_utf8"]
    if type(raw) is not str:
        raise DossierError(f"{label}: missing exact UTF-8 bytes")
    try:
        raw_bytes = raw.encode("utf-8")
    except UnicodeError as exc:
        raise DossierError(f"{label}: invalid UTF-8 bytes") from exc
    if hashlib.sha256(raw_bytes).hexdigest() != digest:
        raise DossierError(f"{label}: content digest mismatch")
    row = strict_loads(raw)
    _exact(row, fields, label)
    if row["schema"] != schema:
        raise DossierError(f"{label}: wrong normalized artifact schema")
    return row, digest


def _signal(artifact, side):
    sig, digest = _artifact(artifact, SIGNAL_FIELDS, "ARZ_NORMALIZED_SIGNAL_V1", side + " signal")
    if sig["chain_id"] != CHAIN_ID or type(sig["asset"]) is not str or sig["asset"] not in MARKETS or sig["side"] != side:
        raise DossierError("Wrong signal chain, asset or side")
    closed = _time(sig["bar_closed_unix"], "bar_closed_unix")
    seen = _time(sig["first_seen_unix"], "first_seen_unix")
    if closed % BAR_SECONDS != 0 or seen < closed or seen - closed > MAX_SIGNAL_LAG:
        raise DossierError("Incomplete, unaligned, future or late signal bar")
    _sha(sig["bar_source_sha256"], "bar source digest")
    _sha(sig["strategy_sha256"], "strategy digest")
    return sig, digest


def _quote(artifact, side, sig, signal_sha):
    q, digest = _artifact(artifact, QUOTE_FIELDS, "ARZ_NORMALIZED_QUOTE_V1", side + " quote")
    if q["signal_sha256"] != signal_sha or q["side"] != side or q["asset"] != sig["asset"]:
        raise DossierError("Quote is not bound to exact signal")
    if q["chain_id"] != CHAIN_ID or q["pool_fee_ppm"] != POOL_FEE_PPM:
        raise DossierError("Wrong chain or pool fee")
    token, pool = MARKETS[sig["asset"]]
    expected_in, expected_out = (USDC, token) if side == "BUY" else (token, USDC)
    if (q["pool_address"], q["token_in"], q["token_out"]) != (pool, expected_in, expected_out):
        raise DossierError("Wrong pool or token direction")
    _matches(q["router_address"], ADDR, "router address")
    if q["router_address"] == "0x" + "0" * 40:
        raise DossierError("Zero router address")
    _int(q["amount_in_atomic"], 1, MAX_U256, "amount_in_atomic")
    _int(q["amount_out_atomic"], 1, MAX_U256, "amount_out_atomic")
    if side == "BUY" and q["amount_in_atomic"] != REFERENCE_USDC_ATOMIC:
        raise DossierError("BUY must use exact 20 USDC input, excluding additional costs")
    if side == "SELL":
        _int(q["amount_out_atomic"], 1, MAX_USDC_ATOMIC, "SELL USDC amount")
    _int(q["block_number"], 1, 2**63 - 1, "block number")
    _matches(q["block_hash"], BLOCK, "block hash")
    if q["block_hash"] == "0x" + "0" * 64:
        raise DossierError("Zero block hash")
    seen = _time(sig["first_seen_unix"], "first_seen_unix")
    observed = _time(q["observed_at_unix"], "quote observed_at_unix")
    block_at = _time(q["block_timestamp_unix"], "block_timestamp_unix")
    # Both quote observation and block state must be in the follower window.
    if not seen + FOLLOWER_MIN <= block_at <= observed <= seen + FOLLOWER_MAX:
        raise DossierError("Noncausal, early, stale or late +60 to +90s block/quote")
    if type(q["kind"]) is not str or q["kind"] not in {"AGGREGATOR_FIRM", "QUOTER_SIMULATION", "AGGREGATOR_INDICATIVE"}:
        raise DossierError("Unknown quote kind")
    if q["kind"] == "AGGREGATOR_FIRM":
        expiry = _time(q["expires_at_unix"], "quote expiry")
        if expiry <= observed:
            raise DossierError("Quote expired at observation")
    elif q["expires_at_unix"] is not None:
        raise DossierError("Nonfirm quote cannot claim firm validity")
    if q["embedded_quote_costs"] != list(EMBEDDED):
        raise DossierError("Unknown quote fee semantics; never re-add embedded costs")
    return q, digest


def _optional_nonnegative(row, field, maximum, *, positive=False):
    if row[field] is None:
        return None
    return _int(row[field], int(positive), maximum, field)


def _network(artifact, quote, quote_sha):
    if artifact is None:
        return None, ["network"]
    row, _ = _artifact(artifact, NETWORK_FIELDS, "ARZ_NORMALIZED_ROUTER_BOUND_V1", "network")
    if row["kind"] != "CONDITIONAL_ROUTER_SIMULATION_BOUND":
        raise DossierError("Unrelated receipt or nonrouter gas cannot be used as a follower bound")
    if row["quote_sha256"] != quote_sha or row["block_hash"] != quote["block_hash"] or _int(row["block_number"], 1, 2**63 - 1, "network block number") != quote["block_number"]:
        raise DossierError("Network evidence not bound to exact quote block")
    at = _time(row["asof_unix"], "network asof")
    if not quote["block_timestamp_unix"] <= at <= quote["observed_at_unix"]:
        raise DossierError("Network evidence must be same-block and available as-of quote")
    numbers = {
        "l1_wei": _optional_nonnegative(row, "l1_wei", 10**20),
        "l2_gas_units": _optional_nonnegative(row, "l2_gas_units", 20_000_000, positive=True),
        "l2_base_fee_wei_per_gas": _optional_nonnegative(row, "l2_base_fee_wei_per_gas", 10**14),
        "l2_priority_fee_wei_per_gas": _optional_nonnegative(row, "l2_priority_fee_wei_per_gas", 10**14),
        "operator_fee_wei": _optional_nonnegative(row, "operator_fee_wei", 10**20),
        "operator_fee_scalar": _optional_nonnegative(row, "operator_fee_scalar", 2**32-1),
        "operator_fee_constant": _optional_nonnegative(row, "operator_fee_constant", 2**64-1),
        "eth_usdc_atomic_per_eth": _optional_nonnegative(row, "eth_usdc_atomic_per_eth", MAX_USDC_ATOMIC, positive=True),
    }
    sources = {
        "l1_source_sha256": ("l1_wei",),
        "l2_source_sha256": ("l2_gas_units", "l2_base_fee_wei_per_gas", "l2_priority_fee_wei_per_gas"),
        "operator_config_source_sha256": ("operator_fee_wei", "operator_fee_scalar", "operator_fee_constant"),
        "conversion_source_sha256": ("eth_usdc_atomic_per_eth",),
    }
    missing = [k for k, v in numbers.items() if v is None]
    fork = row["operator_fee_fork"]
    if fork is None:
        missing.append("operator_fee_fork")
    elif type(fork) is not str or fork not in {"pre-isthmus", "isthmus", "jovian"}:
        raise DossierError("Unknown declared OP Stack fork")
    for key, components in sources.items():
        if row[key] is None:
            missing.append(key)
        else:
            _sha(row[key], key)
        # Even explicitly zero-valued components need block-bound evidence.
        if any(numbers[k] is not None for k in components) and row[key] is None:
            missing.append(f"{key}_bind")
    if missing:
        return None, sorted(set(missing))
    price = numbers["l2_base_fee_wei_per_gas"] + numbers["l2_priority_fee_wei_per_gas"]
    if price <= 0:
        raise DossierError("Nonpositive complete L2 gas price")
    l2 = numbers["l2_gas_units"] * price
    scalar, constant = numbers["operator_fee_scalar"], numbers["operator_fee_constant"]
    if fork == "pre-isthmus":
        if scalar or constant:
            raise DossierError("Operator config contradicts declared pre-Isthmus")
        operator_fee = 0
    elif fork == "isthmus":
        operator_fee = numbers["l2_gas_units"] * scalar // 1_000_000 + constant
    else:
        operator_fee = numbers["l2_gas_units"] * scalar * 100 + constant
    if operator_fee != numbers["operator_fee_wei"]:
        raise DossierError("Operator fee contradicts declared-fork formula")
    total_wei = numbers["l1_wei"] + l2 + numbers["operator_fee_wei"]
    # Conservative round UP to USDC atomic units; no binary float, no double count.
    total_atomic = (total_wei * numbers["eth_usdc_atomic_per_eth"] + 10**18 - 1) // 10**18
    _int(total_atomic, 0, MAX_USDC_ATOMIC, "network total")
    return {"l1_wei": numbers["l1_wei"], "l2_wei": l2,
            "operator_fee_wei": operator_fee, "operator_fee_declared_fork": fork,
            "fork_activation_verified": False, "total_bound_wei": total_wei,
            "total_bound_usdc_atomic": total_atomic}, []


def _extra(artifact, component, quote, quote_sha):
    if artifact is None:
        return None
    row, _ = _artifact(artifact, EXTRA_FIELDS, "ARZ_NORMALIZED_EXTRA_BOUND_V1", component)
    if row["component"] != component or row["quote_sha256"] != quote_sha or row["kind"] != "ASOF_CONDITIONAL_ADDITIONAL_BOUND":
        raise DossierError("Wrong cost component or quote binding")
    if _time(row["asof_unix"], component + " asof") > quote["observed_at_unix"]:
        raise DossierError("Future additional cost bound")
    _sha(row["supporting_source_sha256"], component + " supporting digest")
    return _int(row["amount_usdc_atomic"], 0, MAX_USDC_ATOMIC, component)


def _leg(leg, side):
    _exact(leg, {"signal", "quote", "network", "extras"}, side + " leg")
    sig, sig_sha = _signal(leg["signal"], side)
    q, quote_sha = _quote(leg["quote"], side, sig, sig_sha)
    net, missing = _network(leg["network"], q, quote_sha)
    _exact(leg["extras"], EXTRAS, side + " extra cost components")
    extras = {key: _extra(leg["extras"][key], key, q, quote_sha) for key in EXTRAS}
    missing += [key for key, val in extras.items() if val is None]
    if q["kind"] != "AGGREGATOR_FIRM":
        missing.append("firm_route_quote")
    total = None if missing else net["total_bound_usdc_atomic"] + sum(extras.values())
    return sig, q, {"network_bound": net, "nonembedded_extra_cost_bounds_usdc_atomic": extras,
                   "total_additional_bound_usdc_atomic": total, "missing_or_unqualified": missing,
                   "quote_sha256": quote_sha}


def assess_dossier(dossier: dict[str, Any]) -> dict[str, Any]:
    """Compute only conditional economics; full executable/actual proof is always False."""
    _exact(dossier, {"schema", "profile", "buy", "sell"}, "dossier")
    if dossier["schema"] != "ARZ_FOLLOWER_COST_DOSSIER_V1" or type(dossier["profile"]) is not str or dossier["profile"] not in PROFILES:
        raise DossierError("Unapproved dossier schema/profile; no authenticity override")
    bs, bq, bd = _leg(dossier["buy"], "BUY")
    ss, sq, sd = _leg(dossier["sell"], "SELL")
    if bs["asset"] != ss["asset"] or bs["strategy_sha256"] != ss["strategy_sha256"]:
        raise DossierError("Mismatched roundtrip asset or strategy")
    if bq["amount_out_atomic"] != sq["amount_in_atomic"]:
        raise DossierError("SELL must consume exact BUY output token atoms")
    if ss["first_seen_unix"] < bq["observed_at_unix"] or sq["observed_at_unix"] <= bq["observed_at_unix"]:
        raise DossierError("Noncausal SELL signal/quote")
    if ss["bar_closed_unix"] <= bs["bar_closed_unix"]:
        raise DossierError("SELL candle must close after BUY candle in this 4h signal profile")
    if sq["block_number"] <= bq["block_number"] or sq["block_timestamp_unix"] <= bq["block_timestamp_unix"] or sq["block_hash"] == bq["block_hash"]:
        raise DossierError("SELL block must be later than BUY block")
    delta = sq["amount_out_atomic"] - REFERENCE_USDC_ATOMIC
    complete = not bd["missing_or_unqualified"] and not sd["missing_or_unqualified"]
    total = bd["total_additional_bound_usdc_atomic"] + sd["total_additional_bound_usdc_atomic"] if complete else None
    return {
        "profile": dossier["profile"], "status": "CONDITIONAL_ONLY_COSTS_UNVERIFIED" if complete else "INCOMPLETE_COSTS_UNVERIFIED",
        "asset": bs["asset"], "buy_usdc_atomic": REFERENCE_USDC_ATOMIC, "sell_usdc_atomic": sq["amount_out_atomic"],
        "quoted_price_difference_usdc_atomic": delta, "quote_embedded_costs_not_readded": list(EMBEDDED),
        "buy": bd, "sell": sd, "additional_bound_total_usdc_atomic": total,
        "conditional_net_usdc_atomic": delta - total if complete else None,
        "conditional_buy_debit_bound_usdc_atomic": REFERENCE_USDC_ATOMIC + bd["total_additional_bound_usdc_atomic"] if complete else None,
        "double_nonembedded_only_net_usdc_atomic": delta - 2*total if complete else None,
        "stress_note": "Doubling additional modeled costs is not doubled full-route cost: embedded costs require separate stressed quotes.",
        "source_authenticity_verified": False, "actual_paid_costs_verified": False,
        "complete_executable_costs_verified": False, "qualified_paper_fill": False,
        "financial_decision": "NO-GO", "live_trading": "DISABLED", "real_capital_authorized_usdc": 0,
    }
