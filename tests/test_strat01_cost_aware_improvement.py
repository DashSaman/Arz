"""Synthetic regressions; engineered paths are never evidence of profit."""
import json
import math
import tempfile
import unittest
from pathlib import Path

from scripts import strat01_cost_aware_improvement as h


class FrozenCostAwareImprovementTests(unittest.TestCase):
    def setUp(self):
        self.first = h.legacy.midnight("2021-01-01")
        self.end = self.first + 4 * h.DAY
        self.cost = h.legacy.Cost(0.0015, 0.01)

    def series(self, mode="flat"):
        data = {a:{} for a in h.ASSETS}
        for i,t in enumerate(range(self.first-h.WARMUP*h.STEP,self.end,h.STEP)):
            for a in h.ASSETS:
                price = (100.0 if mode=="flat" else 100.0*1.005**i) if a=="WETH" else 200.
                data[a][t] = h.legacy.Bar(t,price,price,price,price)
        return data

    def execute(self, data, strategy=h.STRATEGIES[0], cost=None):
        return h.replay(data,self.first,self.end,strategy,cost or self.cost,reps=100,ledger=True)

    def test_exact_frozen_protocol_family_and_loader(self):
        self.assertEqual(h.ATTEMPTS,180)
        self.assertEqual(h.MULTIPLICITY,360)
        self.assertEqual(h.legacy.sha256(h.PROTOCOL_PATH.read_bytes()),h.PROTOCOL_SHA)
        self.assertEqual(h.legacy.sha256(Path(h.legacy.__file__).read_bytes()),h.LEGACY_SHA)

    def test_all_flat_cash_marks_count_every_day(self):
        for strategy in h.STRATEGIES:
            with self.subTest(strategy=strategy):
                result=self.execute(self.series(),strategy)
                self.assertEqual(result["daily_marks"],[100.]*5)
                self.assertEqual(result["geometric_daily_net_return"],0.)
                self.assertEqual(result["buy_count"],0)
                self.assertEqual(result["cash_benchmark_return"],0.)
                self.assertIsNone(result["closed_cycle_profit_factor"])

    def test_all_variants_delay_first_fill_by_full_extra_bar_and_cap(self):
        for strategy in h.STRATEGIES:
            with self.subTest(strategy=strategy):
                result=self.execute(self.series("rising"),strategy)
                fill=result["fill_ledger"][0]
                self.assertEqual(fill["side"],"BUY")
                self.assertEqual(fill["signal_ts"],self.first)
                self.assertEqual(fill["ts"],self.first+h.STEP)
                self.assertLessEqual(fill["debit"],h.CAP+1e-10)
                self.assertEqual(result["closed_position_cycles"],0)
                self.assertEqual(result["ending_open_asset"],"WETH")
                self.assertTrue(math.isclose((1+result["geometric_daily_net_return"])**result["days"],
                                             result["final_exit_cost_adjusted_equity_usd"]/100))

    def test_future_changes_do_not_change_preceding_fill_ledger(self):
        data=self.series("rising")
        original=self.execute(data,"slow_daily_vol")
        after=self.first+2*h.DAY
        for a in h.ASSETS:
            for t in range(after,self.end,h.STEP):
                data[a][t]=h.legacy.Bar(t,5.,5.,5.,5.)
        modified=self.execute(data,"slow_daily_vol")
        self.assertEqual([x for x in original["fill_ledger"] if x["ts"]<after],
                         [x for x in modified["fill_ledger"] if x["ts"]<after])

    def test_soft_stop_new_gap_cannot_force_same_open_sale(self):
        data=self.series("rising")
        gap=self.first+2*h.STEP
        data["WETH"][gap]=h.legacy.Bar(gap,1.,1.,1.,1.)
        result=self.execute(data)
        sell=[x for x in result["fill_ledger"] if x["side"]=="SELL"][0]
        self.assertEqual(sell["signal_ts"],gap)
        self.assertEqual(sell["ts"],gap+h.STEP)
        self.assertEqual(result["soft_stop_boundary_utc"],h.legacy.utc(gap))
        self.assertTrue(result["soft_stop_triggered"])
        self.assertGreater(result["max_observed_open_close_drawdown"],h.HARD_DD)
        self.assertEqual(result["buy_count"],1)
        self.assertFalse(result["all_numeric_diagnostics_pass"])

    def test_close_only_stop_does_not_sell_at_next_boundary_without_lag(self):
        data=self.series("rising")
        close_bar=self.first+h.STEP
        old=data["WETH"][close_bar]
        data["WETH"][close_bar]=h.legacy.Bar(close_bar,old.open,old.high,1.,1.)
        r=self.execute(data)
        sell=[x for x in r["fill_ledger"] if x["side"]=="SELL"][0]
        self.assertEqual(sell["signal_ts"],close_bar+h.STEP)
        self.assertEqual(sell["ts"],close_bar+2*h.STEP)

    def test_lagged_volatility_sizing_falls_with_prior_vol(self):
        quiet=[100.0]*h.WARMUP
        volatile=[100.*(1.3 if (i//6)%2 else 1.) for i in range(h.WARMUP)]
        a=h.budget_fraction("slow_daily_vol", quiet)
        b=h.budget_fraction("slow_daily_vol", volatile)
        self.assertAlmostEqual(a,0.20)
        self.assertLess(b,a)
        self.assertGreater(b,0.)
        self.assertEqual(h.budget_fraction("slow_daily_hysteresis",volatile),0.20)

    def test_hysteresis_prevents_small_spread_entry_but_holds_existing(self):
        c=[100.]*(h.WARMUP-30)+[100.6]*30
        hist={"WETH":c,"cbBTC":[200.]*h.WARMUP}
        self.assertIsNone(h.target_asset("slow_daily_hysteresis",hist,None))
        self.assertEqual(h.target_asset("slow_daily_hysteresis",hist,"WETH"),"WETH")

    def test_dual_confirmation_rejects_negative_long_momentum_despite_trend(self):
        c=[100.]*(h.WARMUP-30)+[103.]*30
        c[-121]=200.
        hist={"WETH":c,"cbBTC":[200.]*h.WARMUP}
        self.assertEqual(h.target_asset("slow_daily_vol",hist,None),"WETH")
        self.assertIsNone(h.target_asset("slow_dual_daily_vol",hist,None))

    def test_cost_stress_lower_than_mid_for_same_holding_path(self):
        mid=self.execute(self.series("rising"),"slow_daily_hysteresis")
        stress=self.execute(self.series("rising"),"slow_daily_hysteresis",h.legacy.Cost(0.003,0.05))
        self.assertLess(stress["total_account_net_return"],mid["total_account_net_return"])
        self.assertGreater(stress["modeled_paid_costs_usd"],mid["modeled_paid_costs_usd"])
        self.assertEqual(mid["buy_count"],stress["buy_count"])

    def test_missing_bar_refuses_replay(self):
        data=self.series("rising")
        del data["WETH"][self.first+h.STEP]
        with self.assertRaises(ValueError):
            self.execute(data)

    def test_bootstrap_short_and_zero(self):
        self.assertEqual(h.block_lower([0.]*27,7,100),(None,None))
        self.assertEqual(h.block_lower([0.]*119,30,100),(None,None))
        self.assertEqual(h.block_lower([0.]*120,30,100),(0.,0.))
        self.assertEqual(h.block_lower([0.]*28,7,100),(0.,0.))

    def test_native_receipt_bound_to_exact_manifest_and_never_promoted(self):
        manifest={"dataset_class":"BASE_DEX_CANDLES_UNVERIFIED","csv_sha256":"a"*64}
        receipt={
            "schema_version":1,
            "parent_protocol_sha256":h.PROTOCOL_SHA,
            "classification":"NATIVE_HISTORICAL_POOL_CANDLES_RESEARCH_ONLY",
            "data_csv_sha256":"a"*64,
            "data_manifest_sha256":"b"*64,
            "source_and_coverage_note":"synthetic receipt test, not market evidence",
            "freeze_before_new_outcomes":True,
            "verified_execution_costs":False,
            "fresh_oos_verified":False,
        }
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"native.json"
            p.write_text(json.dumps(receipt),encoding="utf-8")
            self.assertEqual(h.frozen_input_receipt(manifest,"b"*64,p)["source_data_class"],"BASE_DEX_CANDLES_UNVERIFIED")
            with self.assertRaises(ValueError):
                h.frozen_input_receipt(manifest,"c"*64,p)
            with self.assertRaises(ValueError):
                h.frozen_input_receipt(manifest,"b"*64,None)
            receipt["verified_execution_costs"]=True
            p.write_text(json.dumps(receipt),encoding="utf-8")
            with self.assertRaises(ValueError):
                h.frozen_input_receipt(manifest,"b"*64,p)

    def test_no_proxy_input_identity_promotion(self):
        ok={"dataset_class":"CEX_PROXY","csv_sha256":h.PROXY_SHA}
        self.assertEqual(h.frozen_input_receipt(ok,"ignored",None)["source_data_class"],"CEX_PROXY")
        altered={"dataset_class":"CEX_PROXY","csv_sha256":"a"*64}
        with self.assertRaises(ValueError):
            h.frozen_input_receipt(altered,"ignored",None)


if __name__=="__main__":
    unittest.main()
