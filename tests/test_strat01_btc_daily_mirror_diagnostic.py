import math
from datetime import date,timedelta
import unittest
try:
    from scripts.strat01_btc_daily_mirror_diagnostic import Bar,block_bootstrap,signal,simulate,metrics,WARMUP,longest_positive_volume_run
except ModuleNotFoundError:
    from strat01_btc_daily_mirror_diagnostic import Bar,block_bootstrap,signal,simulate,metrics,WARMUP,longest_positive_volume_run

def bars(closes,opens=None):
    opens=opens or closes
    return [Bar(date(2000,1,1)+timedelta(days=i),o,max(c,o),min(c,o),c,1.0) for i,(c,o) in enumerate(zip(closes,opens))]

class FrozenDiagnosticTests(unittest.TestCase):
    def test_cash_all_days_costs_zero(self):
        b=bars([10]*(WARMUP+3));s=simulate(b,WARMUP,len(b),'cash','entry_budget_capped_at_20_usd',.0015,.01)
        self.assertEqual(s['nav'],[100]*4);self.assertEqual(s['fees'],0);self.assertEqual(s['entry_count'],0)
    def test_hold20_next_open_final_close_two_fees(self):
        b=bars([10]*WARMUP+[13,20],[10]*WARMUP+[10,13]);rel=.0015;fixed=.01
        s=simulate(b,WARMUP,len(b),'hold20','entry_budget_capped_at_20_usd',rel,fixed)
        notional=(20-fixed)/(1+rel);proceeds=notional*2*(1-rel)-fixed
        self.assertAlmostEqual(s['nav'][-1],80+proceeds)
        self.assertAlmostEqual(s['fees'],(notional+2*notional)*rel+2*fixed)
        self.assertEqual(s['entry_count'],1);self.assertEqual(s['exit_count'],1)
    def test_open_signal_causality(self):
        seq=[10]*99+[20,20,20]
        original=bars(seq)
        mutated=bars(seq[:100]+[1,999])
        for name in ('sma20_gt_sma100','return30_gt_0'):
            self.assertTrue(signal(original,100,name))
            self.assertEqual(signal(original,100,name),signal(mutated,100,name))
        # Prior history flat, jump during current bar is not allowed into current signal.
        b=bars([10]*100+[100,100])
        self.assertFalse(signal(b,100,'sma20_gt_sma100'))
        self.assertTrue(signal(b,101,'sma20_gt_sma100'))
        s=simulate(b,100,102,'sma20_gt_sma100','entry_budget_capped_at_20_usd',.0015,.01)
        self.assertEqual(s['nav'][1],100)
        self.assertLess(s['nav'][-1],100)
    def test_double_cost_lowers_constant_hold(self):
        b=bars([10]*(WARMUP+2));s1=simulate(b,WARMUP,len(b),'hold20','entry_budget_capped_at_20_usd',.0015,.01)
        s2=simulate(b,WARMUP,len(b),'hold20','entry_budget_capped_at_20_usd',.003,.02)
        self.assertLess(s2['nav'][-1],s1['nav'][-1]);self.assertGreater(s2['fees'],s1['fees'])
    def test_zero_volume_in_warmup_refuses(self):
        b=bars([10]*(WARMUP+1));b[0]=Bar(b[0].date,10,10,10,10,0)
        with self.assertRaises(ValueError):simulate(b,WARMUP,len(b),'cash','entry_budget_capped_at_20_usd',0,0)
    def test_bootstrap_constant_log_exact(self):
        out=block_bootstrap([.001]*64,reps=10)
        self.assertAlmostEqual(out['p05_cumulative_return'],math.expm1(.064))
        self.assertAlmostEqual(out['p05_geometric_daily_return'],math.expm1(.001))
        self.assertTrue(out['short_window_less_than_4_blocks_warning'])
    def test_capped_and_uncapped_compounding_distinct(self):
        c=[10]*99+[20,40,10,20,40];o=[10]*99+[20,20,40,40,20]
        b=bars(c,o)
        cap=simulate(b,100,104,'return30_gt_0','entry_budget_capped_at_20_usd',0,0)
        theoretical=simulate(b,100,104,'return30_gt_0','uncapped_20pct_equity_theoretical',0,0)
        self.assertAlmostEqual(cap['nav'][-1],140)
        self.assertAlmostEqual(theoretical['nav'][-1],144)
        self.assertEqual(cap['entry_count'],2)
        self.assertEqual(theoretical['entry_count'],2)
    def test_longest_positive_volume_tie_earliest(self):
        b=bars([10]*5);b[2]=Bar(b[2].date,10,10,10,10,0)
        self.assertEqual(longest_positive_volume_run(b),(b[0].date,b[1].date))
    def test_geometry_and_drawdown(self):
        m=metrics(dict(nav=[100,90,110,99],closed_cycle_pnl=[-1],entry_count=1,exit_count=1,fees=0,
            skipped_entries_budget_below_fixed=0,days_with_inventory_intraday=1),bootstrap=False)
        self.assertAlmostEqual(m['net_return'],-.01);self.assertAlmostEqual(m['max_drawdown_daily_closes_incl_initial'],.1)
        self.assertAlmostEqual((1+m['geometric_daily_return'])**3,.99)
        self.assertEqual(m['profit_factor_net_cycles'],0)

if __name__=='__main__':unittest.main()
