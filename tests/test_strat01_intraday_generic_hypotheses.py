"""Synthetic timing and accounting tests; no profit evidence."""
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import strat01_intraday_generic_hypotheses as h

class IntradayGenericTests(unittest.TestCase):
    def setUp(self):
        self.first=h.legacy.midnight("2021-01-01")
        self.end=self.first+60*h.DAY
        self.step=14400

    def series(self, mode="rising"):
        rows={a:{} for a in h.ASSETS}
        for i,t in enumerate(range(self.first-h.WARMUP*self.step,self.end,self.step)):
            for a in h.ASSETS:
                p=100. if mode=="flat" else 100.*1.001**i
                if mode=="crash" and t>=self.first+4*self.step:
                    p*=.10
                rows[a][t]=h.legacy.Bar(t,p,p,p,p)
        return rows

    def replay(self,bars,model=h.CANDS[2],cost=h.COSTS["spot_stress"]):
        return h.replay(bars,self.first,self.end,self.step,model,cost,reps=100,ledger=True)

    def test_exact_frozen_protocol(self):
        p=h.verify_protocol()
        self.assertEqual(p["planned_rows"],126)
        self.assertEqual(len(h.WINDOWS)*len(h.CANDS)*len(h.COSTS)*len(h.BLOCKS),h.MULTIPLICITY)

    def test_invalid_frozen_protocol_refused(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"p"
            f.write_text("{}")
            with self.assertRaisesRegex(ValueError,"Frozen"):
                h.verify_protocol(f)

    def test_indicator_flat_rsi_z_and_strict_breakout(self):
        flat=[100.]*h.WARMUP
        self.assertEqual(h.rsi(flat),50.)
        self.assertEqual(h.zscore(flat),0.)
        for m in h.CANDS:
            with self.subTest(rule=m):
                self.assertIsNone(h.signal(m,flat)[0])

    def test_rsi_all_gain_and_all_loss(self):
        self.assertEqual(h.rsi(list(range(1,100))),100.)
        self.assertEqual(h.rsi(list(range(100,1,-1))),0.)

    def test_donchian_channel_excludes_latest_close(self):
        c=[100.]*95+[101.]
        self.assertAlmostEqual(h.signal(h.CANDS[2],c)[0],.01)
        self.assertFalse(h.signal(h.CANDS[2],c)[1])
        self.assertTrue(h.signal(h.CANDS[2],c,24)[1])

    def test_invalid_signal_history_refusal(self):
        for c in ([1.]*95,[1.]*95+[math.nan],[1.]*95+[0.]):
            with self.assertRaises(ValueError):
                h.signal(h.CANDS[0],c)
        with self.assertRaises(ValueError):
            h.signal("not_registered",[1.]*96)

    def test_coverage_refuses_missing_warmup_and_scoring(self):
        a=self.series()
        self.assertTrue(h.coverage(a,self.first,self.end,self.step))
        del a[h.ASSETS[0]][self.first-self.step]
        self.assertFalse(h.coverage(a,self.first,self.end,self.step))
        b=self.series()
        del b[h.ASSETS[1]][self.first+self.step]
        with self.assertRaisesRegex(ValueError,"incomplete"):
            self.replay(b)

    def test_cash_exact_equity(self):
        r=self.replay(self.series(),"cash_only")
        self.assertEqual(r["daily_marks"],[100.]*(61))
        self.assertEqual(r["paid_modeled_cost_usd"],0.)
        self.assertEqual(r["closed_position_cycles"],0)

    def test_signal_fill_delay_and_entry_budget(self):
        r=self.replay(self.series())
        f=r["fill_ledger"]
        self.assertGreater(len(f),0)
        self.assertEqual(f[0]["signal"],self.first)
        self.assertEqual(f[0]["fill"],self.first+self.step)
        self.assertEqual(f[0]["asset"],h.ASSETS[0])
        self.assertTrue(all(x["fill"]-x["signal"]==self.step for x in f))
        self.assertTrue(all(x["debit"]<=20.0+1e-10 for x in f if x["side"]=="BUY"))
        self.assertTrue(all(b["fill"]>a["fill"] for a,b in zip(f,f[1:])))

    def test_cost_order_on_constant_passive_path(self):
        b=self.series("flat")
        rows=[self.replay(b,"hold_WETH_passive",cost) for cost in h.COSTS.values()]
        self.assertTrue(rows[0]["total_account_net_return"]>rows[1]["total_account_net_return"]>rows[2]["total_account_net_return"])
        self.assertTrue(all(r["closed_position_cycles"]==0 and r["ending_open_asset"]=="WETH" for r in rows))

    def test_soft_stop_persists_after_gap_crash_no_new_buys(self):
        r=self.replay(self.series("crash"))
        self.assertTrue(r["soft_stop_triggered"])
        self.assertGreater(r["max_observed_open_close_drawdown"],.08)
        self.assertEqual(r["buy_count"],1)
        self.assertEqual(r["sell_count"],1)
        self.assertIsNone(r["ending_open_asset"])

    def test_turnover_fee_and_compound_accounting(self):
        r=self.replay(self.series())
        rel,fixed=h.COSTS["spot_stress"]
        self.assertAlmostEqual(r["paid_modeled_cost_usd"],r["gross_executed_notional_turnover_usd"]*rel+(r["buy_count"]+r["sell_count"])*fixed)
        self.assertAlmostEqual((1+r["geometric_daily_net_return"])**r["scored_days"]-1,r["total_account_net_return"])
        self.assertAlmostEqual(math.prod(1+x["net_return"] for x in r["nonoverlap_calendar_quarters"])-1,r["total_account_net_return"])
        self.assertEqual(r["buy_count"]-r["sell_count"],int(r["ending_open_asset"] is not None))

    def test_bootstrap_insufficient_days_and_deterministic(self):
        self.assertEqual(h.block_lower([.001]*60,30,100),(None,None))
        a=h.block_lower([.001]*120,7,100)
        self.assertEqual(a,h.block_lower([.001]*120,7,100))
        self.assertAlmostEqual(a[0],math.expm1(.001))

    def test_coverage_skip_enumerates_all_models_costs(self):
        data={"X":({a:{} for a in h.ASSETS},14400)}
        windows=(("X","test","2021-01-01","2021-04-01"),)
        with patch.object(h,"replay") as replay:
            rows=h.run_windows(data,windows)
            replay.assert_not_called()
        self.assertEqual(len(rows),21)
        self.assertEqual({(r["model"],r["cost"]) for r in rows},{(m,c) for m in h.MODELS for c in h.COSTS})
        self.assertTrue(all(r["status"]=="SKIP_INCOMPLETE_COVERAGE" and "total_account_net_return" not in r for r in rows))

    def test_warmup_and_minimum_days_guard(self):
        b=self.series()
        self.assertFalse(h.coverage(b,self.first,self.first+59*h.DAY,self.step))
        self.assertFalse(h.coverage(b,self.first+self.step,self.end,self.step))
        self.assertFalse(h.coverage(b,self.first,self.end,60))

if __name__=="__main__":
    unittest.main()
