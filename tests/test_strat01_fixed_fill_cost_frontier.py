import json
from pathlib import Path
import tempfile
import unittest
from decimal import Decimal as D
from scripts import strat01_fixed_fill_cost_frontier as f

ROOT = Path(__file__).resolve().parents[1]

def example(**changes):
    args=dict(final_cash=D("101"),final_equity=D("101"),account_return=D(".01"),
              cycle_net=D("1"),turnover=D("100"),paid=D(".3"),buys=2,sells=2,cycles=2,
              ending_asset=None,ending_units=0,rate=D(".001"),fixed=D(".05"))
    args.update(changes)
    return f.economics(**args)

class FixedFillTests(unittest.TestCase):
    def test_exact_cost_and_headroom(self):
        r=example()
        self.assertEqual(D(r["cost_free_fixed_path_pnl_usd"]),D("1.3"))
        self.assertEqual(D(r["fixed_path_break_even_signed_total_cost_bps_of_combined_turnover"]),D("130"))
        self.assertEqual(D(r["published_taker_fee_only_usd_on_reference_turnover"]),D(".1"))
        self.assertEqual(D(r["signed_remaining_cost_bps_after_taker_fee"]),D("120"))
        self.assertEqual(D(r["fixed_path_across_legs_bps_after_same_fixed_fee"]),D("110"))
        self.assertIsNone(r["actual_venue_cost_usd"])

    def test_cost_free_loss_not_clamped(self):
        r=example(final_cash=D("99"),final_equity=D("99"),account_return=D("-.01"),cycle_net=D("-1"))
        self.assertEqual(r["cost_free_fixed_path_sign"],"negative")
        self.assertEqual(D(r["fixed_path_break_even_signed_total_cost_bps_of_combined_turnover"]),D("-70"))
        self.assertEqual(r["published_taker_fee_only_sign"],"negative")

    def test_cost_sensitive_loser(self):
        r=example(final_cash=D("99.8"),final_equity=D("99.8"),account_return=D("-.002"),cycle_net=D("-.2"))
        self.assertEqual(r["historical_net_sign"],"negative")
        self.assertEqual(r["cost_free_fixed_path_sign"],"positive")
        self.assertEqual(r["published_taker_fee_only_sign"],"approximately_zero")

    def test_open_inventory(self):
        for changes in ({"ending_asset":"BTC"}, {"ending_units":D(".01")}):
            with self.subTest(changes=changes), self.assertRaises(ValueError): example(**changes)

    def test_incomplete_cycles(self):
        with self.assertRaises(ValueError): example(sells=1)

    def test_zero_turnover(self):
        with self.assertRaises(ValueError): example(turnover=0)

    def test_no_trades_not_positive(self):
        with self.assertRaises(ValueError): example(buys=0,sells=0,cycles=0)

    def test_report_return_mismatch(self):
        with self.assertRaises(ValueError): example(account_return=D(".02"))

    def test_cycle_mismatch(self):
        with self.assertRaises(ValueError): example(cycle_net=D("2"))

    def test_cash_equity_mismatch(self):
        with self.assertRaises(ValueError): example(final_equity=D("102"))

    def test_paid_cost_mismatch(self):
        with self.assertRaises(ValueError): example(paid=D(".31"))

    def test_invalid_nonfinite_boolean_and_text(self):
        for value in (True,"100",D("NaN"),D("Infinity"),D("-1"),D("1e13")):
            with self.subTest(value=value), self.assertRaises(ValueError): example(turnover=value)

    def test_duplicate_nonfinite_json(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError): f.strict_load(raw)

    def test_pinned_input_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); rel=next(iter(f.PINS))
            p=root/rel;p.parent.mkdir(parents=True);p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"SHA mismatch"): f.load_pinned(root,rel)

    def test_actual_committed_inputs(self):
        result=f.build(ROOT)
        self.assertEqual(result["summary"]["rows"],30)
        self.assertEqual(result["summary"]["historical_net_sign"],{"positive":8,"negative":22,"approximately_zero":0})
        self.assertEqual(result["summary"]["cost_free_fixed_path_sign"],{"positive":15,"negative":15,"approximately_zero":0})
        self.assertEqual(result["summary"]["net_negative_cost_free_positive"],7)
        self.assertEqual(result["by_family"]["weekly"]["net_negative_cost_free_positive"],0)
        self.assertEqual(result["financial_decision"],"NO-GO")
        self.assertTrue(all(x["not_a_new_backtest"] and x["actual_venue_pnl_usd"] is None for x in result["rows"]))

    def test_cli_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"result.json";out.write_text("original")
            with self.assertRaises(FileExistsError): f.main(["--root",str(ROOT),"--output",str(out)])
            self.assertEqual(out.read_text(),"original")

    def test_report_byte_identical(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/"a.json"; b=root/"b.json"
            f.main(["--root",str(ROOT),"--output",str(a)])
            f.main(["--root",str(ROOT),"--output",str(b)])
            self.assertEqual(a.read_bytes(),b.read_bytes())

class DailyDisagreementAuditTests(unittest.TestCase):
    def test_roundtrip_inverse_keeps_fixed_cost_on_both_legs(self):
        for rate, fixed in f.SHOCK_COST.values():
            buy = (D(20) - fixed) / (1 + rate)
            for factor in (D(".85"), D(1), D("1.2")):
                net = (buy * factor * (1 - rate) - fixed) / 20 - 1
                self.assertAlmostEqual(f.reference_return(net, rate, fixed), factor - 1)

    def test_false_nonpositive_proceeds_rejected(self):
        with self.assertRaises(ValueError):
            f.reference_return(D("-1"), D(".001"), D("0"))

    def test_event_sample_and_account_are_distinct(self):
        out = f.daily_disagreement(ROOT)
        self.assertEqual(out["event_counts"]["scored"], 471)
        self.assertEqual(out["event_counts"]["overlap_skips"], 84)
        self.assertEqual(len(out["event_diagnostics"]), 4)
        self.assertEqual(sorted(r["closed_cycles"] for r in out["account_paths"]), [18, 19, 20])
        self.assertEqual(out["financial_decision"], "NO-GO")
        self.assertIsNone(out["actual_venue_pnl_usd"])
        self.assertEqual(out["paper_days_credit"], 0)

    def test_event_costs_must_imply_identical_market_move(self):
        data = f.load_pinned(ROOT, f.DAILY_ATTEMPTS, f.DAILY_PINS)
        protocol = f.load_pinned(ROOT, f.DAILY_PROTOCOL, f.DAILY_PINS)
        row = next(e for e in data["events"] if e["disposition"] == "SCORED")
        row["modeled_trade_returns"]["fee_floor_sensitivity"]["loser_net_return_per_debit"] += D(".01")
        with self.assertRaisesRegex(ValueError, "implied same-event price return"):
            f.daily_events(data, protocol)

    def test_closed_account_cannot_substitute_open_inventory_or_wrong_growth(self):
        data = f.load_pinned(ROOT, f.DAILY_ATTEMPTS, f.DAILY_PINS)
        row = data["continuous_account_summaries"][0]
        for field, value in (("ending_position", "BTC-USD"), ("geometric_daily_net_return", D(".01")),
                             ("modeled_paid_costs_usd", D("999")), ("closed_cycles", False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                f.daily_account(dict(row, **{field: value}), 438)

    def test_fee_addback_is_a_deficit_even_before_account_charges(self):
        report = f.daily_disagreement(ROOT)
        for event in report["event_diagnostics"]:
            self.assertLess(D(event["mean_pre_cost_pct_per_debit"]), 0)
        for path in report["account_paths"]:
            self.assertFalse(path["cost_removal_alone_sufficient_on_these_fills"])
            net = D(path["ending_cash_usd"]) - D(100)
            self.assertLess(net, 0)
            gross = D(path["unchanged_fills_before_costs_usd"])
            self.assertAlmostEqual(net + D(path["modeled_paid_cost_usd"]), gross, places=8)
            self.assertLess(D(path["signed_break_even_bps_of_combined_turnover"]), 0)
            self.assertTrue(path["frozen_gate_failures"])

    def test_daily_output_is_canonical_lf_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "economics.json"
            args = ["--root", str(ROOT), "--daily-disagreement", "--output", str(target)]
            self.assertEqual(f.main(args), 0)
            raw = target.read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertEqual(json.loads(raw), f.daily_disagreement(ROOT))
            with self.assertRaises(FileExistsError):
                f.main(args)
            self.assertEqual(target.read_bytes(), raw)

    def test_stale_price_result_or_protocol_never_used(self):
        with tempfile.TemporaryDirectory() as work:
            for path in f.DAILY_PINS:
                target = Path(work) / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / path).read_bytes())
            for path in f.DAILY_PINS:
                target = Path(work) / path
                target.write_bytes(target.read_bytes() + b" ")
                with self.assertRaisesRegex(ValueError, "SHA mismatch"):
                    f.daily_disagreement(Path(work))
                target.write_bytes((ROOT / path).read_bytes())

if __name__=="__main__": unittest.main()
