"""Synthetic unit tests of offline public event reconciliation; no live calls."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arz.follower_cost_evidence import MARKETS, USDC
from scripts import strat01_public_pool_cost_sample as m

TX = "0x" + "ab" * 32
TS = "2026-12-28T00:00:00Z"


def trade(asset="WETH", side="BUY", amount="20.000001", index=1, tx=TX):
    token = MARKETS[asset][0]
    asset_amount = "0.01" if asset == "WETH" else "0.0004"
    from_addr, to_addr = (USDC, token) if side == "BUY" else (token, USDC)
    from_q, to_q = (amount, asset_amount) if side == "BUY" else (asset_amount, amount)
    return {"id": f"base_123_{tx}_{index}_456", "kind": "sell" if side == "BUY" else "buy",
            "tx_hash": tx, "block_number": 123, "block_timestamp": TS,
            "from_token_address": from_addr, "to_token_address": to_addr,
            "from_token_amount": from_q, "to_token_amount": to_q}


def swapdata(a, b):
    return "0x" + "".join(f"{v % m.U256:064x}" for v in (a, b, 2**96, 123, -1))


def evidence(asset, side="BUY"):
    selected = m.normalize_trade(asset, trade(asset, side))
    a = 10**16 if asset == "WETH" else 40_000
    u = selected["usdc_atomic"]
    signed_asset, signed_usdc = (-a, u) if side == "BUY" else (a,-u)
    amount0, amount1 = (signed_asset,signed_usdc) if MARKETS[asset][0] < USDC else (signed_usdc,signed_asset)
    return selected, {"asset": asset, "receipt": {"status": "ok", "result":"success", "hash": TX,
        "block_number": 123, "timestamp": TS, "gas_used":"100", "gas_price":"7", "base_fee_per_gas":"5",
        "l1_fee":"10", "transaction_burnt_fee":"500", "priority_fee":"200", "gas_limit":"1000",
        "max_fee_per_gas":"9", "max_priority_fee_per_gas":"2", "fee":{"type":"actual","value":"710"},
        "historic_exchange_rate":None, "exchange_rate":"1600.61"}, "transaction_url":m.SOURCE+TX,
        "logs_url":m.SOURCE+TX+"/logs", "log_matches":[{"transaction_hash":TX,"block_number":123,
        "index":1,"address":MARKETS[asset][1], "topics":[m.SWAP_TOPIC], "data":swapdata(amount0,amount1)}],
        "reported_other_log_count":3,"other_logs_next_page":None}


class SampleTests(unittest.TestCase):
    def test_address_direction_not_provider_kind(self):
        for a in MARKETS:
            for s in ("BUY", "SELL"):
                x = m.normalize_trade(a, trade(a,s)); self.assertEqual(x["side"],s)
                self.assertNotEqual(x["provider_kind"].upper(),s)

    def test_invalid_token_pair(self):
        r = trade(); r["to_token_address"] = USDC
        with self.assertRaises(ValueError): m.normalize_trade("WETH", r)

    def test_fractional_usdc_atomic(self):
        with self.assertRaises(ValueError): m.normalize_trade("WETH", trade(amount="20.0000001"))

    def test_invalid_block_in_trade_id(self):
        r = trade(); r["block_number"] += 1
        with self.assertRaises(ValueError): m.normalize_trade("WETH", r)

    def test_size_selection_and_tie(self):
        rs = [trade(amount="19.5", index=2),trade(amount="20.5",index=1),trade(amount="14.9",index=3)]
        out = m.choose("WETH", rs, expected_n=3)
        self.assertEqual(out["BUY"]["selected"]["log_index"],1)
        self.assertEqual(out["BUY"]["events_15_to_25_usdc"],2)
        self.assertIsNone(out["SELL"]["selected"])
        self.assertEqual(out["BUY"]["same_asset_events_same_transaction_in_sample"],3)

    def test_size_band_inclusive(self):
        rs = [trade(amount="15", index=2),trade(amount="25",index=1),trade(amount="25.000001",index=3)]
        self.assertEqual(m.choose("WETH",rs,3)["BUY"]["events_15_to_25_usdc"],2)

    def test_duplicate_event_different_opaque_suffix(self):
        r=trade(); q=dict(r); q["id"]=q["id"][:-3]+"999"
        with self.assertRaises(ValueError): m.choose("WETH", [r,q],2)

    def test_wrong_cardinality(self):
        with self.assertRaises(ValueError): m.choose("WETH", [trade()])

    def test_nonfinite_or_exponents(self):
        for d in ("NaN","1e6","-20","+20"):
            with self.assertRaises(ValueError): m.normalize_trade("WETH",trade(amount=d))

    def test_signed_abi_decode(self):
        for a,b in ((123,-456),(-456,123)):
            self.assertEqual(m.decode_swap({"topics":[m.SWAP_TOPIC],"data":swapdata(a,b)}),(a,b))

    def test_bad_abi(self):
        for d in (swapdata(1,2),swapdata(0,2),"0x00"):
            with self.assertRaises(ValueError): m.decode_swap({"topics":[m.SWAP_TOPIC],"data":d})

    def test_wrong_topic(self):
        with self.assertRaises(ValueError): m.decode_swap({"topics":["0x00"],"data":swapdata(1,-2)})

    def test_weth_display_precision(self):
        x = m.amount_reconciliation("WETH","0.0133611658072122",13361165807212210)
        self.assertEqual(x["provider_minus_abi_atomic_exact_fraction"],"-10")
        self.assertEqual(x["provider_display_resolution_atomic_exact_fraction"],"100")
        with self.assertRaises(ValueError): m.amount_reconciliation("WETH","0.0133611658072122",13361165807212251)
        with self.assertRaises(ValueError): m.amount_reconciliation("WETH","0.013361165807212200",13361165807212210)

    def test_cbbtc_exact(self):
        self.assertEqual(m.amount_reconciliation("cbBTC","0.00040049",40049)["amount_match"],"EXACT")
        with self.assertRaises(ValueError): m.amount_reconciliation("cbBTC","0.000400",40049)

    def test_reconciled_fee_identity_and_gates(self):
        for a in MARKETS:
            for side in ("BUY","SELL"):
                selected, x = evidence(a, side); out = m.reconcile(a,selected,x,2)
                self.assertEqual(out["reconciled_l2_wei"],700)
                self.assertEqual(out["explorer_reported_actual_fee_wei"],710)
                self.assertTrue(out["l1_plus_l2_identity_verified"])
                self.assertIsNone(out["operator_fee_wei"])
                self.assertFalse(out["verified_complete_network_cost"])
                self.assertFalse(out["verified_wallet_paid_full_fee"])
                self.assertTrue(out["whole_transaction_cost_not_allocated_to_swap_leg"])
                self.assertIsNone(out["exact_usdc_fee"])
                self.assertIsNone(out["historic_usd_network_fee"])

    def test_receipt_identity_rejections(self):
        for k,v in (("hash","0x00"),("block_number",124),("timestamp","2026-12-28T00:00:02Z"),("status","error")):
            selected,x=evidence("WETH"); x["receipt"][k]=v
            with self.assertRaises(ValueError): m.reconcile("WETH",selected,x,1)

    def test_log_identity_rejections(self):
        for k,v in (("transaction_hash","0x00"),("block_number",124),("index",2),("address",USDC)):
            selected,x=evidence("cbBTC"); x["log_matches"][0][k]=v
            with self.assertRaises(ValueError): m.reconcile("cbBTC",selected,x,1)

    def test_exact_usdc_amount_mismatch(self):
        selected,x=evidence("WETH"); x["log_matches"][0]["data"]=swapdata(-10**16,20_000_002)
        with self.assertRaises(ValueError): m.reconcile("WETH",selected,x,1)

    def test_wrong_swap_sign(self):
        selected,x=evidence("WETH"); x["log_matches"][0]["data"]=swapdata(10**16,-20_000_001)
        with self.assertRaises(ValueError): m.reconcile("WETH",selected,x,1)

    def test_fee_mismatch(self):
        selected,x=evidence("WETH"); x["receipt"]["fee"]["value"]="711"
        with self.assertRaises(ValueError): m.reconcile("WETH",selected,x,1)

    def test_burn_or_priority_mismatch(self):
        for k in ("transaction_burnt_fee","priority_fee"):
            selected,x=evidence("WETH"); x["receipt"][k]="501"
            with self.assertRaises(ValueError): m.reconcile("WETH",selected,x,1)

    def test_unverified_historic_fx(self):
        selected,x=evidence("cbBTC"); x["receipt"]["historic_exchange_rate"]="1600.61"
        with self.assertRaises(ValueError): m.reconcile("cbBTC",selected,x,1)

    def test_source_pins(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"WETH.jsonl"; p.write_text("abc")
            with self.assertRaises(ValueError): m.pinned_read(p)
            with patch.dict(m.PINS,{p.name:hashlib.sha256(b"abc").hexdigest()}):
                self.assertEqual(m.pinned_read(p),"abc")

    def test_untrusted_url(self):
        selected,x=evidence("cbBTC"); x["logs_url"]="https://example.test/receipt"
        with self.assertRaises(ValueError): m.reconcile("cbBTC",selected,x,1)

    def test_missing_operator_not_zero_even_if_sum_matches(self):
        selected,x=evidence("cbBTC"); self.assertIsNone(m.reconcile("cbBTC",selected,x,1)["operator_fee_wei"])


if __name__ == "__main__": unittest.main()
