"""Synthetic timing, portfolio, accounting and coverage tests; no profit proof."""
import math
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import strat01_weekly_cross_asset as h


class WeeklyCrossAssetTests(unittest.TestCase):
    def setUp(self):
        self.first=h.legacy.midnight("2021-01-04")  # Monday
        self.end=self.first+16*h.DAY
        self.cost=h.legacy.Cost(0.0015,0.01)

    def series(self,mode="rotation",first=None,end=None):
        first=self.first if first is None else first;end=self.end if end is None else end
        bars={a:{} for a in h.ASSETS}
        for i,t in enumerate(range(first-h.WARMUP*h.STEP,end,h.STEP)):
            for a in h.ASSETS:
                if mode=="flat":
                    p=100. if a=="WETH" else 200.
                elif mode=="rotation":
                    p=100.*1.001**min(i,h.WARMUP) if a=="WETH" else 200.*1.01**max(0,i-h.WARMUP)
                elif mode=="both":
                    p=100.*1.001**i if a=="WETH" else 200.*1.0005**i
                else:
                    raise RuntimeError("Unknown fixture")
                bars[a][t]=h.legacy.Bar(t,p,p,p,p)
        return bars

    def execute(self,bars,model=h.CANDIDATES[0],cost=None,first=None,end=None,mode="year"):
        return h.replay(bars,self.first if first is None else first,self.end if end is None else end,
                        model,cost or self.cost,mode,reps=100,ledger=True)

    def test_exact_frozen_protocol_and_family(self):
        self.assertEqual(h.TOTAL,54)
        self.assertEqual(h.CANDIDATE_TOTAL,24)
        self.assertEqual(h.MULTIPLICITY,48)
        self.assertEqual(h.legacy.sha256(h.PROTOCOL_PATH.read_bytes()),h.PROTOCOL_SHA)
        self.assertEqual(h.legacy.sha256(Path(h.legacy.__file__).read_bytes()),h.LOADER_SHA)

    def test_monday_cadence_utc_only(self):
        self.assertTrue(h.weekly_boundary(self.first))
        self.assertFalse(h.weekly_boundary(self.first+h.STEP))
        self.assertFalse(h.weekly_boundary(self.first+h.DAY))
        self.assertTrue(h.weekly_boundary(self.first+7*h.DAY))

    def test_no_signal_waterfall_when_both_assets_flat(self):
        r=self.execute(self.series("flat"))
        self.assertEqual(r["daily_marks"],[100.]*(16+1))
        self.assertEqual(r["closed_position_cycles"],0)
        self.assertEqual(r["geometric_daily_net_return"],0.)
        self.assertIsNone(r["closed_cycle_profit_factor"])

    def test_breadth_gate_requires_both_positive(self):
        hist={
            "WETH":[100.*1.001**i for i in range(h.WARMUP)],
            "cbBTC":[200.]*h.WARMUP,
        }
        self.assertEqual(h.weekly_target(h.CANDIDATES[0],hist),("WETH",.2))
        self.assertEqual(h.weekly_target(h.CANDIDATES[1],hist),(None,0.0))

    def test_risk_adjusted_ranking_prefers_smoother_positive_return(self):
        def points_to_history(values):
            history=[100.]*h.WARMUP
            offset=h.WARMUP-169
            for i,v in enumerate(values):
                history[offset+6*i]=v
            return history
        noisy=[100.*math.exp(.015*i+(.10 if i%2 else 0.0)) for i in range(29)]
        smooth=[100.*math.exp(.008*i) for i in range(29)]
        hist={"WETH":points_to_history(noisy),"cbBTC":points_to_history(smooth)}
        self.assertEqual(h.weekly_target(h.CANDIDATES[0],hist)[0],"WETH")
        self.assertEqual(h.weekly_target(h.CANDIDATES[2],hist)[0],"cbBTC")
        f=h.weekly_target(h.CANDIDATES[2],{"WETH":hist["WETH"],"cbBTC":[100.]*h.WARMUP})[1]
        self.assertGreater(f,0)
        self.assertLess(f,h.FRACTION)

    def test_first_signal_fill_delayed_cap_exact(self):
        r=self.execute(self.series("both"))
        first=r["fill_ledger"][0]
        self.assertEqual(first["signal_ts"],self.first)
        self.assertEqual(first["ts"],self.first+h.STEP)
        self.assertEqual(first["side"],"BUY")
        self.assertLessEqual(first["debit"],h.CAP+1e-10)
        self.assertEqual(r["closed_position_cycles"],0)
        self.assertIsNone(r["closed_cycle_profit_factor"])
        self.assertEqual(r["ending_open_asset"],"WETH")

    def test_non_monday_begin_waits_until_monday_for_candidate(self):
        first=self.first+h.DAY
        end=first+10*h.DAY
        r=self.execute(self.series("both",first,end),first=first,end=end)
        fill=r["fill_ledger"][0]
        self.assertEqual(fill["signal_ts"],self.first+7*h.DAY)
        self.assertEqual(fill["ts"],self.first+7*h.DAY+h.STEP)

    def test_rotation_distinct_two_boundaries_same_prior_signal(self):
        r=self.execute(self.series("rotation"))
        fills=r["fill_ledger"]
        self.assertGreaterEqual(len(fills),3)
        self.assertEqual((fills[0]["side"],fills[0]["asset"]),("BUY","WETH"))
        self.assertEqual((fills[1]["side"],fills[1]["asset"]),("SELL","WETH"))
        self.assertEqual((fills[2]["side"],fills[2]["asset"]),("BUY","cbBTC"))
        monday=self.first+7*h.DAY
        self.assertEqual(fills[1]["signal_ts"],monday)
        self.assertEqual(fills[2]["signal_ts"],monday)
        self.assertEqual(fills[1]["ts"],monday+h.STEP)
        self.assertEqual(fills[2]["ts"],monday+2*h.STEP)
        self.assertEqual(len(set(x["ts"] for x in fills)),len(fills))
        self.assertEqual(r["rotation_sale_to_later_buy_scheduled_count"],1)

    def test_later_bar_changes_do_not_change_preceding_fills(self):
        bars=self.series("rotation")
        base=self.execute(bars)
        after=self.first+2*h.DAY
        for a in h.ASSETS:
            for t in range(after,self.end,h.STEP):
                bars[a][t]=h.legacy.Bar(t,1.,1.,1.,1.)
        altered=self.execute(bars)
        self.assertEqual([x for x in base["fill_ledger"] if x["ts"]<after],
                         [x for x in altered["fill_ledger"] if x["ts"]<after])

    def test_risk_stop_gap_cannot_force_same_open_sale(self):
        gap=self.first+2*h.STEP
        bars=self.series("both")
        bars["WETH"][gap]=h.legacy.Bar(gap,1.,1.,1.,1.)
        r=self.execute(bars)
        fills=r["fill_ledger"]
        self.assertEqual(fills[1]["side"],"SELL")
        self.assertEqual(fills[1]["signal_ts"],gap)
        self.assertEqual(fills[1]["ts"],gap+h.STEP)
        self.assertTrue(r["soft_stop_triggered"])
        self.assertGreater(r["max_observed_open_close_drawdown"],h.HARD_DD)
        self.assertEqual(r["buy_count"],1)

    def test_rotation_sell_gap_risk_stop_vetoes_followup_asset_entry(self):
        bars=self.series("rotation")
        monday=self.first+7*h.DAY
        sell_at=monday+h.STEP
        bars["WETH"][sell_at]=h.legacy.Bar(sell_at,1.,1.,1.,1.)
        r=self.execute(bars)
        self.assertTrue(r["soft_stop_triggered"])
        self.assertEqual(r["closed_position_cycles"],1)
        self.assertEqual(r["buy_count"],1)
        self.assertEqual(r["rotation_sale_to_later_buy_scheduled_count"],0)
        self.assertIsNone(r["ending_open_asset"])

    def test_same_initial_hold_exposure_risk_matched_vs_passive(self):
        bars=self.series("both")
        for t in range(self.first+2*h.STEP,self.end,h.STEP):
            bars["WETH"][t]=h.legacy.Bar(t,1.,1.,1.,1.)
        stop=self.execute(bars,"hold_WETH_stop")
        passive=self.execute(bars,"hold_WETH_passive")
        self.assertEqual(stop["fill_ledger"][0],passive["fill_ledger"][0])
        self.assertTrue(stop["soft_stop_triggered"])
        self.assertEqual(stop["closed_position_cycles"],1)
        self.assertFalse(passive["soft_stop_applied"])
        self.assertFalse(passive["soft_stop_triggered"])
        self.assertEqual(passive["closed_position_cycles"],0)
        self.assertEqual(passive["ending_open_asset"],"WETH")
        self.assertIsNone(passive["all_numeric_diagnostics_pass"])

    def test_cash_benchmark_zero_costs_and_no_candidate_gate(self):
        r=self.execute(self.series("rotation"),"cash_only")
        self.assertEqual(r["buy_count"],0)
        self.assertEqual(r["paid_modeled_cost_usd"],0)
        self.assertEqual(r["total_account_net_return"],0)
        self.assertIsNone(r["block_lower_descriptive"])
        self.assertIsNone(r["numeric_proxy_threshold_diagnostics"])

    def test_same_holding_stress_cost_lowers_compounded_value(self):
        bars=self.series("both")
        mid=self.execute(bars,"hold_WETH_passive")
        stress=self.execute(bars,"hold_WETH_passive",h.legacy.Cost(.003,.05))
        self.assertLess(stress["total_account_net_return"],mid["total_account_net_return"])
        self.assertGreater(stress["paid_modeled_cost_usd"],mid["paid_modeled_cost_usd"])

    def test_nonoverlap_year_partition_carries_account_and_geometric_identity(self):
        first=h.legacy.midnight("2020-12-28")
        end=h.legacy.midnight("2021-01-10")
        r=self.execute(self.series("both",first,end),first=first,end=end)
        f=r["nonoverlap_temporal_folds"]
        self.assertEqual([x["fold"] for x in f],["2020","2021"])
        self.assertEqual([x["days"] for x in f],[4,9])
        self.assertEqual(f[0]["end_equity_usd"],f[1]["start_equity_usd"])
        self.assertTrue(math.isclose(math.prod(1+x["net_return"] for x in f),1+r["total_account_net_return"]))
        self.assertEqual(sum(x["buy_fills"] for x in f),r["buy_count"])
        self.assertFalse(any(x["complete_calendar_fold"] for x in f))

    def test_partition_rejects_equity_reset_and_gap(self):
        a={"day":self.first,"equity_start":100.,"equity_end":101.,"buys":0,"sells":0,"fees":0.,"held_bars":0,"risk_lock":False}
        b={**a,"day":self.first+h.DAY,"equity_start":100.,"equity_end":102.}
        with self.assertRaises(ValueError):
            h.partition([a,b],"quarter")
        c={**b,"day":self.first+2*h.DAY,"equity_start":101.}
        with self.assertRaises(ValueError):
            h.partition([a,c],"quarter")

    def test_quarter_edges_and_complete_fold(self):
        first=h.legacy.midnight("2020-03-31")
        last=h.legacy.midnight("2020-07-02")
        rows=[{"day":t,"equity_start":100.,"equity_end":100.,"buys":0,"sells":0,"fees":0.,"held_bars":0,"risk_lock":False} for t in range(first,last,h.DAY)]
        f=h.partition(rows,"quarter")
        self.assertEqual([x["fold"] for x in f],["2020-Q1","2020-Q2","2020-Q3"])
        self.assertEqual([x["complete_calendar_fold"] for x in f],[False,True,False])
        self.assertEqual([x["days"] for x in f],[1,91,1])

    def test_bootstrap_short_and_zero(self):
        self.assertEqual(h.block_lower([0.]*119,30,100),(None,None))
        self.assertEqual(h.block_lower([0.]*120,30,100),(0.,0.))
        self.assertEqual(h.block_lower([0.]*28,7,100),(0.,0.))

    def test_missing_bar_refuses_scoring(self):
        bars=self.series("both")
        del bars["WETH"][self.first+h.STEP]
        with self.assertRaises(ValueError):
            self.execute(bars)

    def test_source_receipt_identity_rejects_unpinned_input(self):
        with patch.object(h.legacy,"load_dataset",return_value=({},{"dataset_class":"BASE_DEX_CANDLES_UNVERIFIED","csv_sha256":"a"*64},"b"*64)):
            with self.assertRaises(ValueError):
                h.run_input("NATIVE",Path("unused"),Path("unused"))


if __name__=="__main__":
    unittest.main()
