"""Synthetic local fixtures. Nothing here is an actual exchange record."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from scripts import strat01_spot_settlement_cost_intake as m

def h(x):return hashlib.sha256(x.encode()).hexdigest()
RAW=b"SYNTHETIC PRIVATE STATEMENT BYTES ONLY"

def synthetic():
    def leg(side,time,price,bid,ask,qty,fee,asset):
        hour="01" if side=="BUY" else "02"
        return {"side":side,"order_id_sha256":h(side+"order"),
            "reference":{"signal_utc":f"2026-01-02T{hour}:00:00Z","observed_utc":f"2026-01-02T{hour}:01:00Z","bid":bid,"ask":ask,"receipt_sha256":h(side+"ref")},
            "submitted_utc":f"2026-01-02T{hour}:01:01Z",
            "fills":[{"trade_id_sha256":h(side+"fill"),"executed_utc":f"2026-01-02T{hour}:01:02Z","quantity_base":qty,"price_quote_per_base":price,"fee_amount":fee,"fee_asset":asset}]}
    costs={k:{"status":"NOT_APPLICABLE_CLAIMED","amount_quote":"0","receipt_sha256":h(k)} for k in m.ANCILLARY}
    costs["conversion"]={"status":"MEASURED","amount_quote":"0.02","receipt_sha256":h("conversion")}
    costs["withdrawal"]={"status":"UNKNOWN","amount_quote":None,"receipt_sha256":None}
    return {"schema_version":1,"classification":"UNAUTHENTICATED_SANITIZED_USER_EXPORT",
        "venue":"TOOBIT_SPOT","market":"BTC/USDT","statement_sha256":m.sha(RAW),
        "interval_start_utc":"2026-01-02T00:00:00Z","interval_end_utc":"2026-01-03T00:00:00Z",
        "opening_quote_cash":"100","closing_quote_cash":"100.77","opening_base":"0","closing_base":"0",
        "cycles":[{"cycle_id_sha256":h("cycle"),"buy":leg("BUY","x","100","99","101","0.1","0.001","BTC"),
                  "sell":leg("SELL","x","110","109","111","0.099","0.1","USDT"),"ancillary":costs}]}

class CostIntake(unittest.TestCase):
    def setUp(self):self.b=synthetic();self.c=self.b["cycles"][0]
    def run_ok(self):
        r=m.analyze(self.b,RAW)
        self.assertEqual(r["financial_decision"],"NO-GO")
        self.assertFalse(r["actual_all_in_cost_verified"])
        self.assertFalse(r["actual_execution_authenticated"])
        self.assertIsNone(r["actual_full_net_pnl"])
        return r
    def invalid(self,why):
        with self.assertRaisesRegex(m.Invalid,why):m.analyze(self.b,RAW)
    def test_one_positive_receipt_cannot_fund_two_costs(self):
        fees = self.c["ancillary"]
        fees["failed_attempt_fee"] = fees["conversion"].copy()
        self.b["closing_quote_cash"] = "100.75"
        self.invalid("DUPLICATE_CHARGE_RECEIPT")

    def test_one_positive_receipt_cannot_be_charged_again_in_later_cycle(self):
        second = copy.deepcopy(self.c)
        second["cycle_id_sha256"] = h("second")
        for side, hour in (("buy", "03"), ("sell", "04")):
            leg = second[side]
            leg["order_id_sha256"] = h(side + "2")
            leg["reference"]["receipt_sha256"] = h(side + "ref2")
            leg["fills"][0]["trade_id_sha256"] = h(side + "fill2")
            for obj, key in ((leg["reference"], "signal_utc"), (leg["reference"], "observed_utc"),
                             (leg, "submitted_utc"), (leg["fills"][0], "executed_utc")):
                obj[key] = obj[key][:11] + hour + obj[key][13:]
        self.b["cycles"].append(second)
        self.b["closing_quote_cash"] = "101.54"
        self.invalid("DUPLICATE_CHARGE_RECEIPT")
        second["ancillary"]["conversion"]["receipt_sha256"] = h("new conversion")
        self.assertEqual(self.run_ok()["cycles_reconciled"], 2)

    def test_base_buy_fee_quote_sell_fee(self):
        r=self.run_ok();x=r["rows"][0]
        self.assertEqual(m.D(x["quote_trade_pnl"]),m.D(".79"))
        self.assertEqual(m.D(x["signed_execution_cost_vs_reference_mid"]),m.D(".2"))
        self.assertEqual(m.D(x["commission_quote_equivalent_at_reference_mid"]),m.D(".2"))
        self.assertEqual(m.D(x["net_after_declared_known_ancillary"]),m.D(".77"))
        self.assertEqual(x["unknown_ancillary_components"],["withdrawal"])
        self.assertEqual(r["ancillary_unknown_cycles"],1)
    def test_split_fills_exact(self):
        buy=self.c["buy"];a=buy["fills"][0];b=copy.deepcopy(a)
        a["quantity_base"]="0.04";a["fee_amount"]="0.0004"
        b["quantity_base"]="0.06";b["fee_amount"]="0.0006";b["trade_id_sha256"]=h("second");b["executed_utc"]="2026-01-02T01:01:03Z";buy["fills"].append(b)
        r=self.run_ok();self.assertEqual(r["fills_reconciled"],3);self.assertEqual(m.D(r["total_quote_trade_pnl"]),m.D(".79"))
    def test_later_fill_cannot_fund_earlier_base_fee(self):
        fills = self.c["buy"]["fills"]
        first = fills[0]
        first.update(quantity_base="0.0005")
        fills.append(dict(first, trade_id_sha256=h("second"), quantity_base="0.0995",
                          fee_amount="0", executed_utc="2026-01-02T01:01:03Z"))
        self.invalid("NEGATIVE_INTRAFILL_BASE_BALANCE")

    def test_later_sale_cannot_cover_negative_cash_after_first_fill(self):
        self.b.update(opening_quote_cash="10", closing_quote_cash="10.77")
        fills = self.c["sell"]["fills"]
        first = fills[0]
        first.update(quantity_base="0.0001")
        fills.append(dict(first, trade_id_sha256=h("second"), quantity_base="0.0989",
                          fee_amount="0", executed_utc="2026-01-02T02:01:03Z"))
        self.invalid("NEGATIVE_INTRAFILL_QUOTE_BALANCE")
        self.b.update(opening_quote_cash="11", closing_quote_cash="11.77")
        self.assertEqual(self.run_ok()["fills_reconciled"], 3)

    def test_mixed_fee_assets_and_prices_reconcile_once(self):
        fills = self.c["buy"]["fills"]
        first = fills[0]
        first.update(quantity_base="0.04", price_quote_per_base="101")
        second = dict(first, trade_id_sha256=h("second"), quantity_base="0.06",
                      price_quote_per_base="102", fee_amount="0.03", fee_asset="USDT")
        fills.append(second)
        # 0.099 BTC delivered. Debit 4.04 + 6.12 + 0.03, credit 10.89 - 0.10.
        self.b["closing_quote_cash"] = "100.58"
        row = self.run_ok()["rows"][0]
        self.assertEqual(m.D(row["quote_trade_pnl"]), m.D("0.60"))
        self.assertEqual(m.D(row["commission_paid_in_base"]), m.D("0.001"))
        self.assertEqual(m.D(row["commission_paid_in_quote"]), m.D("0.13"))
        self.assertEqual(m.D(row["signed_execution_cost_vs_reference_mid"]), m.D("0.39"))
        self.assertEqual(m.D(row["net_after_declared_known_ancillary"]), m.D("0.58"))
        costs = sum(m.D(row[key]) for key in (
            "reference_spread_cost", "signed_price_and_delay_deviation",
            "commission_quote_equivalent_at_reference_mid"))
        self.assertEqual(costs, m.D("0.39"))
        self.assertEqual(m.D(row["reference_mid_pnl"]) - costs, m.D("0.60"))

    def test_unfilled_or_incomplete_sell_cannot_close_a_cycle(self):
        fills = self.c["sell"]["fills"]
        partial = dict(fills[0], quantity_base="0.05")
        fills.clear()
        self.invalid("MISSING_OR_EXCESS_FILLS")
        fills.append(partial)
        self.invalid("BASE_INVENTORY_NOT_CLOSED_OR_DUST")

    def test_sale_fee_in_base(self):
        s=self.c["sell"]["fills"][0];s["fee_asset"]="BTC";s["fee_amount"]="0.001";s["quantity_base"]="0.098"
        self.b["closing_quote_cash"]="100.76"
        r=self.run_ok();self.assertEqual(m.D(r["total_quote_trade_pnl"]),m.D(".78"))
    def test_quote_buy_fee(self):
        b=self.c["buy"]["fills"][0];b["fee_asset"]="USDT";b["fee_amount"]="0.1"
        self.c["sell"]["fills"][0]["quantity_base"]="0.1"
        self.b["closing_quote_cash"]="100.78";r=self.run_ok();self.assertEqual(m.D(r["total_quote_trade_pnl"]),m.D(".80"))
    def test_no_unknown_not_authentication(self):
        self.c["ancillary"]["withdrawal"]={"status":"NOT_APPLICABLE_CLAIMED","amount_quote":"0","receipt_sha256":h("w")}
        r=self.run_ok();self.assertEqual(r["ancillary_unknown_cycles"],0);self.assertEqual(r["cost_status"],"COST_UNVERIFIED")
    def test_dust_rejected(self):
        self.c["sell"]["fills"][0]["quantity_base"]="0.098";self.invalid("BASE_INVENTORY_NOT_CLOSED_OR_DUST")
    def test_quote_cash_mismatch(self):
        self.b["closing_quote_cash"]="100.78";self.invalid("QUOTE_BALANCE_RECONCILIATION_FAILED")
    def test_no_credit_for_impossible_cash(self):
        self.b["opening_quote_cash"]="1";self.invalid("INSUFFICIENT_RECONCILED_CASH")
    def test_unknown_not_zero(self):
        self.c["ancillary"]["withdrawal"]["amount_quote"]="0";self.invalid("UNKNOWN_MUST_NOT_BE_ZERO")
    def test_missing_ancillary(self):
        self.c["ancillary"].pop("withdrawal");self.invalid("MISSING_ANCILLARY_COMPONENT")
    def test_fee_asset_requires_conversion(self):
        self.c["sell"]["fills"][0]["fee_asset"]="TOOBIT";self.invalid("UNSUPPORTED_FEE_ASSET")
    def test_wrong_venue(self):
        self.b["venue"]="COINBASE";self.invalid("WRONG_VENUE_OR_MARKET")
    def test_wrong_pair(self):
        self.b["market"]="ETH/USDC";self.invalid("WRONG_VENUE_OR_MARKET")
    def test_statement_mismatch(self):
        self.b["statement_sha256"]=h("other");self.invalid("STATEMENT_HASH_MISMATCH")
    def test_duplicate_order(self):
        self.c["sell"]["order_id_sha256"]=self.c["buy"]["order_id_sha256"];self.invalid("DUPLICATE_ORDER")
    def test_duplicate_fill(self):
        self.c["sell"]["fills"][0]["trade_id_sha256"]=self.c["buy"]["fills"][0]["trade_id_sha256"];self.invalid("DUPLICATE_FILL")
    def test_reused_reference(self):
        self.c["sell"]["reference"]["receipt_sha256"]=self.c["buy"]["reference"]["receipt_sha256"];self.invalid("REUSED_REFERENCE")
    def test_reference_timing(self):
        self.c["buy"]["reference"]["observed_utc"]="2026-01-02T01:00:59Z";self.invalid("NONCAUSAL_REFERENCE")
    def test_fill_before_submit(self):
        self.c["buy"]["fills"][0]["executed_utc"]="2026-01-02T01:00:59Z";self.invalid("FILL_TIME_INVALID")
    def test_crossed_book(self):
        self.c["buy"]["reference"]["bid"]="102";self.invalid("CROSSED_OR_LOCKED_REFERENCE")
    def test_invalid_nonfinite_number(self):
        for v in (None,True,"NaN","-1","1e-2","Infinity","0.0000000000001"):
            with self.subTest(v=v):
                self.c["buy"]["fills"][0]["fee_amount"]=v;self.invalid("INVALID_OR_UNKNOWN_DECIMAL")
    def test_non_numeric_cash_and_duplicate_json(self):
        for b in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(m.Invalid):m.strict(b)
    def test_private_cli_no_overwrite_and_nonpromotion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);b=root/"normalized.json";s=root/"private.dat";o=root/"out.json";b.write_text(json.dumps(self.b));s.write_bytes(RAW)
            args=["--normalized",str(b),"--private-statement",str(s),"--output",str(o)]
            self.assertEqual(m.main(args),2)
            result=json.loads(o.read_text());self.assertEqual(result["state"],"LOCAL_ARITHMETIC_RECONCILED_AUTHENTICATION_MISSING")
            if os.name=="posix": self.assertEqual(o.stat().st_mode & 0o077,0)
            self.assertNotIn(h("BUYfill"),o.read_text());self.assertNotIn("SYNTHETIC PRIVATE STATEMENT",o.read_text())
            with self.assertRaises(FileExistsError):m.main(args)
    def test_missing_local_file_refused(self):
        with tempfile.TemporaryDirectory() as d:
            r=m.intake(Path(d)/"not_file",Path(d)/"other")
            self.assertEqual(r["state"],"REJECTED_INCOMPLETE_OR_INCONSISTENT");self.assertFalse(r["actual_fee_verified"])
    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a";b=root/"b";a.write_bytes(RAW);b.symlink_to(a)
            with self.assertRaisesRegex(m.Invalid,"INVALID_LOCAL_FILE"):m.load_raw(b)
if __name__=="__main__":unittest.main()
