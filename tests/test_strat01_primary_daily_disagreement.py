import math
import unittest
from unittest.mock import patch
from scripts import strat01_primary_daily_disagreement as p


class DailyDisagreementTests(unittest.TestCase):
    def setUp(self):
        self.first=p.START+5*p.DAY
        self.end=self.first+8*p.DAY

    def bars(self):
        return {a:{t:p.Bar(100,100,100,100,1) for t in range(self.first-2*p.DAY,self.end,p.STEP)} for a in p.ASSETS}

    def event(self,signal,asset=p.BTC,disposition="SCORED"):
        return dict(signal_epoch=signal,entry_epoch=signal+p.STEP,exit_epoch=signal+p.STEP+p.DAY,
                    selected_loser=asset,prior_winner=p.ETH if asset==p.BTC else p.BTC,disposition=disposition)

    def test_strict_opposite_sign_historical_completed(self):
        t=self.first
        days={a:{t-2*p.DAY:(110,90,100,100),t-p.DAY:(110,90,100,100)} for a in p.ASSETS}
        days[p.BTC][t-p.DAY]=(110,90,99,100)
        days[p.ETH][t-p.DAY]=(110,90,101,100)
        self.assertEqual(p.decision(days,t),(p.BTC,p.ETH))
        days[p.BTC][t]=(1,1,1,1)
        self.assertEqual(p.decision(days,t),(p.BTC,p.ETH))
        days[p.ETH][t-p.DAY]=(110,90,100,100)
        self.assertEqual(p.decision(days,t),())
        del days[p.BTC][t-2*p.DAY]
        self.assertIsNone(p.decision(days,t))

    def test_overlap_reserved_even_missing_and_tail(self):
        bars=self.bars()
        del bars[p.BTC][self.first+2*p.STEP]
        with patch.object(p,"decision",return_value=(p.BTC,p.ETH)):
            e,c=p.schedule(bars,self.first,self.first+7*p.DAY)
        self.assertEqual([x["disposition"] for x in e],
                         ["INCOMPLETE_LOSER_TRADE_CENSORED","OVERLAP_OR_SAME_BOUNDARY_SKIP",
                          "SCORED","OVERLAP_OR_SAME_BOUNDARY_SKIP","SCORED","OVERLAP_OR_SAME_BOUNDARY_SKIP","RIGHT_CENSORED"])
        self.assertEqual(c["triggered"],7)

    def test_incomplete_prior_not_signal(self):
        bars=self.bars()
        del bars[p.ETH][self.first-p.DAY+p.STEP]
        _,counts=p.schedule(bars,self.first,self.end)
        self.assertGreaterEqual(counts["unavailable_signal_day"],2)
        self.assertEqual(counts.get("triggered",0),0)

    def test_fee_math_and_unmatched_winner(self):
        bars=self.bars()
        e=[self.event(self.first)]
        del bars[p.ETH][e[0]["entry_epoch"]]
        p.attach_results(bars,e)
        r,f=p.COSTS["mid_assumed"]
        raw=e[0]["modeled_trade_returns"]["mid_assumed"]
        self.assertAlmostEqual(raw["loser_net_return_per_debit"],(20-f)/(1+r)*(1-r)/20-f/20-1)
        self.assertIsNone(raw["same_time_winner_net_return_per_debit"])

    def test_account_asset_selection_and_bench(self):
        bars=self.bars();e=[self.event(self.first)]
        x=e[0]["exit_epoch"]
        # Returns differ only by asset at exit open; high-before-low still safe.
        bars[p.BTC][x]=p.Bar(110,110,110,110,1)
        bars[p.ETH][x]=p.Bar(101,101,101,101,1)
        c,logs=p.account(bars,e,self.first,self.end,"loser_candidate",(.001,0))
        w,_=p.account(bars,e,self.first,self.end,"winner_same_timing_control",(.001,0))
        self.assertEqual(c["closed_cycle_asset_counts"],{p.BTC:1})
        self.assertEqual(w["closed_cycle_asset_counts"],{p.ETH:1})
        self.assertGreater(c["total_net_return"],w["total_net_return"])
        self.assertAlmostEqual(c["ending_cash_usd"],80+20/1.001*1.1*.999)
        self.assertAlmostEqual(sum(logs.values()),math.log(c["ending_cash_usd"]/100))
        self.assertLessEqual(c["max_all_in_buy_debit_usd"],20)

    def test_permanent_stop_delayed_and_no_reset(self):
        bars=self.bars();t=self.first+p.STEP
        e=[self.event(self.first),self.event(self.first+2*p.DAY,p.ETH)]
        bars[p.BTC][t]=p.Bar(100,100,50,50,1)
        bars[p.BTC][t+p.STEP]=p.Bar(50,50,50,50,1)
        bars[p.BTC][t+2*p.STEP]=p.Bar(40,40,40,40,1)
        c,_=p.account(bars,e,self.first,self.end,"loser_candidate",(.001,0))
        self.assertEqual(c["buy_fills"],1);self.assertEqual(c["closed_cycles"],1)
        self.assertEqual(c["skipped_entries"],1)
        self.assertEqual(c["soft_lock_utc"],p.source.utc(t+p.STEP))
        self.assertGreater(c["max_high_before_low_envelope_drawdown"],.10)
        self.assertAlmostEqual(c["ending_cash_usd"],80+20/1.001*.4*.999)

    def test_terminal_censored_entry_mark_not_fake_fill(self):
        bars=self.bars()
        e=[self.event(self.end-p.DAY,disposition="RIGHT_CENSORED")]
        c,_=p.account(bars,e,self.first,self.end,"loser_candidate",(.001,0))
        self.assertEqual(c["buy_fills"],1);self.assertEqual(c["closed_cycles"],0)
        self.assertEqual(c["ending_position"],p.BTC)
        self.assertAlmostEqual(c["ending_cash_usd"],80.)
        self.assertAlmostEqual(c["final_exit_cost_adjusted_equity_usd"],80+20/1.001*.999)

    def test_common_bootstrap_and_no_imputed_zeros(self):
        t=self.first
        v={"own":{t+3*p.DAY:.1,t+20*p.DAY:.1},"pair":{t+3*p.DAY:-.2,t+20*p.DAY:-.2},
           "sparse":{t+.0*p.DAY:0.}}
        a=p.block_bootstrap_many(v,t,t+60*p.DAY,7,reps=400)
        b=p.block_bootstrap_many(v,t,t+60*p.DAY,7,reps=400)
        self.assertEqual(a,b);self.assertAlmostEqual(a["own"]["adjusted_lower"],.1)
        self.assertAlmostEqual(a["pair"]["adjusted_lower"],-.2)
        self.assertGreater(a["own"]["empty_draws"],0)
        self.assertEqual(a["own"]["empty_draws"],a["pair"]["empty_draws"])
        self.assertIsNone(a["sparse"]["adjusted_lower"])

    def test_event_pair_subset_and_era(self):
        e=[self.event(self.first),self.event(self.first+2*p.DAY)]
        for idx,r in enumerate(e):
            r["modeled_trade_returns"]={c:{"loser_net_return_per_debit":.1 if idx==0 else -.1,
                                           "same_time_winner_net_return_per_debit":.06 if idx==0 else None} for c in p.COSTS}
        r=p.event_summaries(e,"x",self.first,self.first+60*p.DAY,reps=10)[0]
        self.assertEqual(r["loser"]["n"],2);self.assertEqual(r["paired_loser_excess"]["n"],1)
        self.assertEqual(r["missing_winner_pair"],1)
        self.assertAlmostEqual(r["paired_loser_excess"]["mean"],.04)
        self.assertAlmostEqual(r["mathematical_equal_asset_choice_mean"],.08)

    def test_cash_baseline(self):
        r,_=p.account(self.bars(),[self.event(self.first)],self.first,self.end,"cash_only",(.005,.05))
        self.assertEqual(r["total_net_return"],0.)
        self.assertEqual(r["closed_cycles"],0)

if __name__=="__main__":
    unittest.main()
