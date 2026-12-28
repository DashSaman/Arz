"""Synthetic diagnostic fixtures; no market, router or investment proof."""
import hashlib
import json
import unittest

from arz.follower_cost_evidence import (CHAIN_ID, EMBEDDED, EXTRAS, MARKETS, USDC,
                                         DossierError, assess_dossier, strict_loads)


def artifact(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"content_utf8": raw, "sha256": hashlib.sha256(raw.encode()).hexdigest()}


def build_leg(side, seen, block, qty, *, asset="WETH", strategy="a"*64, kind="AGGREGATOR_FIRM"):
    signal = artifact({"schema": "ARZ_NORMALIZED_SIGNAL_V1", "chain_id": CHAIN_ID,
                       "asset": asset, "side": side, "first_seen_unix": seen,
                       "bar_closed_unix": seen // 14_400 * 14_400,
                       "bar_source_sha256": "b"*64, "strategy_sha256": strategy})
    token, pool = MARKETS[asset]
    observed = seen + 65
    digest = "0x" + f"{block:064x}"
    q = artifact({"schema": "ARZ_NORMALIZED_QUOTE_V1", "kind": kind, "chain_id": CHAIN_ID,
                  "asset": asset, "side": side, "pool_address": pool, "pool_fee_ppm": 500,
                  "router_address": "0x" + "e"*40, "token_in": USDC if side=="BUY" else token,
                  "token_out": token if side=="BUY" else USDC,
                  "amount_in_atomic": 20_000_000 if side=="BUY" else qty,
                  "amount_out_atomic": qty if side=="BUY" else 20_100_000,
                  "observed_at_unix": observed, "block_timestamp_unix": seen+60,
                  "block_number": block, "block_hash": digest, "signal_sha256": signal["sha256"],
                  "expires_at_unix": observed + 30 if kind == "AGGREGATOR_FIRM" else None,
                  "embedded_quote_costs": EMBEDDED})
    network = artifact({"schema": "ARZ_NORMALIZED_ROUTER_BOUND_V1", "kind": "CONDITIONAL_ROUTER_SIMULATION_BOUND",
                        "quote_sha256": q["sha256"], "block_number": block, "block_hash": digest,
                        "asof_unix": observed, "l1_wei": 400_000_000,
                        "l2_gas_units": 200_000, "l2_base_fee_wei_per_gas": 5_000_000,
                        "l2_priority_fee_wei_per_gas": 1_000_000, "operator_fee_wei": 100_000_000,
                        "operator_fee_fork": "jovian", "operator_fee_scalar": 5, "operator_fee_constant": 0,
                        "eth_usdc_atomic_per_eth": 2_500_000_000, "l1_source_sha256": "c"*64,
                        "l2_source_sha256": "d"*64, "operator_config_source_sha256": "e"*64,
                        "conversion_source_sha256": "f"*64})
    extras = {key: artifact({"schema": "ARZ_NORMALIZED_EXTRA_BOUND_V1", "kind": "ASOF_CONDITIONAL_ADDITIONAL_BOUND",
                             "component": key, "quote_sha256": q["sha256"], "asof_unix": observed,
                             "amount_usdc_atomic": 2000 if key == "post_quote_adverse_move_including_mev" else 500,
                             "supporting_source_sha256": "1"*64}) for key in EXTRAS}
    return {"signal": signal, "quote": q, "network": network, "extras": extras}


def bundle():
    t = 14_400*150_000
    return {"schema": "ARZ_FOLLOWER_COST_DOSSIER_V1", "profile": "SYNTHETIC_TEST_ONLY",
            "buy": build_leg("BUY", t, 100, 10**16),
            "sell": build_leg("SELL", t+14_400, 200, 10**16)}


def replace(art, **changes):
    return artifact(dict(json.loads(art["content_utf8"]), **changes))


def modify_quote(leg, **changes):
    leg["quote"] = replace(leg["quote"], **changes)
    digest = leg["quote"]["sha256"]
    leg["network"] = replace(leg["network"], quote_sha256=digest)
    leg["extras"] = {key: replace(art, quote_sha256=digest) for key, art in leg["extras"].items()}


class FollowerDossierTests(unittest.TestCase):
    def assert_no_authority(self, out):
        self.assertFalse(out["source_authenticity_verified"])
        self.assertFalse(out["actual_paid_costs_verified"])
        self.assertFalse(out["complete_executable_costs_verified"])
        self.assertFalse(out["qualified_paper_fill"])
        self.assertEqual(out["financial_decision"], "NO-GO")
        self.assertEqual(out["live_trading"], "DISABLED")
        self.assertEqual(out["real_capital_authorized_usdc"], 0)

    def test_exact_conditional_cost_math(self):
        r = assess_dossier(bundle())
        # 200,000*(5m+1m) + 400m + 100m = 1,200,500,000,000 wei.
        # 2,500 USDC/ETH inferred in SYNTHETIC fixture => ceil(3001.25 micro-USDC)=3002.
        self.assertEqual(r["buy"]["network_bound"]["l2_wei"], 1_200_000_000_000)
        self.assertEqual(r["buy"]["network_bound"]["total_bound_usdc_atomic"], 3002)
        self.assertEqual(r["buy"]["total_additional_bound_usdc_atomic"], 6502)
        self.assertEqual(r["additional_bound_total_usdc_atomic"], 13004)
        self.assertEqual(r["conditional_net_usdc_atomic"], 86996)
        self.assertEqual(r["conditional_buy_debit_bound_usdc_atomic"], 20_006_502)
        self.assertEqual(r["double_nonembedded_only_net_usdc_atomic"], 73992)
        self.assertEqual(r["quote_embedded_costs_not_readded"], list(EMBEDDED))
        self.assert_no_authority(r)

    def test_complete_unverified_local_is_never_paid_proof(self):
        b = bundle()
        b["profile"] = "LOCAL_NORMALIZED_UNAUTHENTICATED"
        self.assert_no_authority(assess_dossier(b))

    def test_unknown_cost_preserves_null(self):
        for field in ("l1_wei", "l2_priority_fee_wei_per_gas", "operator_fee_wei", "operator_fee_scalar", "operator_fee_fork", "eth_usdc_atomic_per_eth"):
            with self.subTest(field=field):
                b = bundle()
                b["buy"]["network"] = replace(b["buy"]["network"], **{field: None})
                r = assess_dossier(b)
                self.assertIsNone(r["conditional_net_usdc_atomic"])
                self.assertIn(field, r["buy"]["missing_or_unqualified"])
                self.assert_no_authority(r)

    def test_zero_operator_requires_explicit_source(self):
        b = bundle()
        b["buy"]["network"] = replace(b["buy"]["network"], operator_fee_wei=0, operator_fee_scalar=0,
                                         operator_config_source_sha256=None)
        r = assess_dossier(b)
        self.assertIsNone(r["conditional_net_usdc_atomic"])
        self.assertIn("operator_config_source_sha256", r["buy"]["missing_or_unqualified"])

    def test_explicit_zero_supported_only_conditionally(self):
        b = bundle()
        b["buy"]["network"] = replace(b["buy"]["network"], operator_fee_wei=0, operator_fee_scalar=0)
        out = assess_dossier(b)
        self.assertEqual(out["buy"]["network_bound"]["operator_fee_wei"], 0)
        self.assert_no_authority(out)

    def test_operator_declared_fork_arithmetic(self):
        for fork, scalar, const, expected in (("pre-isthmus",0,0,0), ("isthmus",500_000_000,17,100_000_017),
                                               ("jovian",5,17,100_000_017)):
            with self.subTest(fork=fork):
                b=bundle()
                b["buy"]["network"] = replace(b["buy"]["network"], operator_fee_fork=fork,
                                               operator_fee_scalar=scalar, operator_fee_constant=const,
                                               operator_fee_wei=expected)
                out = assess_dossier(b)
                self.assertEqual(out["buy"]["network_bound"]["operator_fee_wei"], expected)
                self.assertFalse(out["buy"]["network_bound"]["fork_activation_verified"])
        b=bundle()
        b["buy"]["network"] = replace(b["buy"]["network"], operator_fee_wei=0)
        with self.assertRaisesRegex(DossierError, "declared-fork"):
            assess_dossier(b)

    def test_missing_additional_bounds(self):
        for key in EXTRAS:
            with self.subTest(key=key):
                b = bundle()
                b["sell"]["extras"][key] = None
                r = assess_dossier(b)
                self.assertIn(key, r["sell"]["missing_or_unqualified"])
                self.assertIsNone(r["conditional_net_usdc_atomic"])

    def test_missing_whole_network(self):
        b = bundle()
        b["sell"]["network"] = None
        self.assertIsNone(assess_dossier(b)["conditional_net_usdc_atomic"])

    def test_nonfirm_quoter_rejects_complete_condition(self):
        b = bundle()
        modify_quote(b["buy"], kind="QUOTER_SIMULATION", expires_at_unix=None)
        r = assess_dossier(b)
        self.assertIn("firm_route_quote", r["buy"]["missing_or_unqualified"])
        self.assertIsNone(r["conditional_net_usdc_atomic"])

    def test_buy_input_exact_atomic(self):
        b = bundle()
        modify_quote(b["buy"], amount_in_atomic=19_999_999)
        with self.assertRaisesRegex(DossierError, "exact 20"):
            assess_dossier(b)

    def test_sell_exact_bought_atoms(self):
        b = bundle()
        modify_quote(b["sell"], amount_in_atomic=10**16-1)
        with self.assertRaisesRegex(DossierError, "exact BUY output"):
            assess_dossier(b)

    def test_reject_other_pool_chains_or_wrong_token(self):
        for change in ({"pool_address":"0x"+"7"*40}, {"chain_id":1}, {"token_in":USDC},
                       {"pool_fee_ppm":3000}, {"router_address":"0x"+"0"*40}):
            with self.subTest(change=change):
                b = bundle()
                modify_quote(b["sell"], **change)
                with self.assertRaises(DossierError):
                    assess_dossier(b)

    def test_observation_window_and_block_before_follower(self):
        t = 14_400*150_000
        for change in ({"observed_at_unix":t+59}, {"block_timestamp_unix":t+59},
                       {"observed_at_unix":t+91}, {"block_timestamp_unix":t+66}):
            with self.subTest(change=change):
                b = bundle()
                modify_quote(b["buy"], **change)
                with self.assertRaisesRegex(DossierError, "Noncausal"):
                    assess_dossier(b)

    def test_60_and_90_boundaries_accepted(self):
        t = 14_400*150_000
        for delta in (60, 90):
            with self.subTest(delta=delta):
                b = bundle()
                modify_quote(b["buy"], observed_at_unix=t+delta, block_timestamp_unix=t+delta)
                b["buy"]["network"] = replace(b["buy"]["network"], asof_unix=t+delta)
                b["buy"]["extras"] = {k:replace(a, asof_unix=t+delta) for k,a in b["buy"]["extras"].items()}
                self.assert_no_authority(assess_dossier(b))

    def test_expired_quote(self):
        b = bundle()
        t = 14_400*150_000
        modify_quote(b["buy"], expires_at_unix=t+65)
        with self.assertRaisesRegex(DossierError, "expired"):
            assess_dossier(b)

    def test_noncausal_sell_signal_rejected(self):
        b = bundle()
        t = 14_400*150_000
        b["sell"] = build_leg("SELL", t+64, 200, 10**16)
        with self.assertRaisesRegex(DossierError, "Noncausal SELL"):
            assess_dossier(b)

    def test_same_candle_exit_cannot_be_a_new_four_hour_signal(self):
        b=bundle()
        t=14_400*150_000
        b["sell"]=build_leg("SELL",t+66,200,10**16)
        with self.assertRaisesRegex(DossierError, "SELL candle"):
            assess_dossier(b)

    def test_sell_block_not_later(self):
        b = bundle()
        modify_quote(b["sell"], block_number=100)
        b["sell"]["network"] = replace(b["sell"]["network"], block_number=100)
        with self.assertRaisesRegex(DossierError, "later than BUY"):
            assess_dossier(b)

    def test_future_component_and_block_mismatch(self):
        for change in ({"asof_unix":14_400*150_000+66}, {"block_hash":"0x"+"d"*64}):
            with self.subTest(change=change):
                b = bundle()
                b["buy"]["network"] = replace(b["buy"]["network"], **change)
                with self.assertRaises(DossierError):
                    assess_dossier(b)
        b = bundle()
        b["buy"]["extras"]["approval"] = replace(b["buy"]["extras"]["approval"], asof_unix=14_400*150_000+66)
        with self.assertRaisesRegex(DossierError, "Future"):
            assess_dossier(b)

    def test_forbid_embedding_double_count_or_extra_fields(self):
        b = bundle()
        modify_quote(b["buy"], embedded_quote_costs=["pool_fee"])
        with self.assertRaisesRegex(DossierError, "fee semantics"):
            assess_dossier(b)
        b = bundle()
        b["buy"]["extras"]["pool_fee"] = b["buy"]["extras"]["approval"]
        with self.assertRaisesRegex(DossierError, "schema"):
            assess_dossier(b)

    def test_unrelated_public_receipt_not_bound(self):
        b = bundle()
        b["sell"]["network"] = replace(b["sell"]["network"], kind="UNRELATED_PUBLIC_RECEIPT")
        with self.assertRaisesRegex(DossierError, "Unrelated receipt"):
            assess_dossier(b)

    def test_quote_bytes_hash_mismatch(self):
        b = bundle()
        b["buy"]["quote"]["content_utf8"] += " "
        with self.assertRaisesRegex(DossierError, "digest mismatch"):
            assess_dossier(b)

    def test_signal_swap_rejected(self):
        b = bundle()
        b["buy"]["signal"] = replace(b["buy"]["signal"], strategy_sha256="2"*64)
        with self.assertRaisesRegex(DossierError, "bound to exact signal"):
            assess_dossier(b)

    def test_mismatched_strategy_rejected(self):
        b = bundle()
        b["sell"] = build_leg("SELL", 14_400*150_001, 200, 10**16, strategy="2"*64)
        with self.assertRaisesRegex(DossierError, "Mismatched roundtrip asset or strategy"):
            assess_dossier(b)

    def test_reject_unknown_nonfinite_bool_and_duplicate(self):
        for text in ('{"x":0,"x":1}', '{"x":NaN}', '{"x":1.5}'):
            with self.subTest(text=text):
                with self.assertRaises(DossierError):
                    strict_loads(text)
        for value in (True, -1):
            b = bundle()
            b["buy"]["network"] = replace(b["buy"]["network"], operator_fee_wei=value)
            with self.assertRaises(DossierError):
                assess_dossier(b)

    def test_no_caller_verification_override(self):
        b = bundle()
        b["complete_executable_costs_verified"] = True
        with self.assertRaises(DossierError):
            assess_dossier(b)
        b = bundle()
        b["profile"] = "VERIFIED"
        with self.assertRaises(DossierError):
            assess_dossier(b)

    def test_same_signal_block_prevented(self):
        b = bundle()
        # A bare digest copied to another component cannot bind that component.
        b["sell"]["extras"]["failed_attempts"] = b["buy"]["extras"]["failed_attempts"]
        with self.assertRaises(DossierError):
            assess_dossier(b)


if __name__ == "__main__":
    unittest.main()
