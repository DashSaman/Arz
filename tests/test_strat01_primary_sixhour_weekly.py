import math
import unittest
from scripts import strat01_primary_sixhour_weekly as p
from scripts import strat01_historical_compounding as canonical
from scripts import strat01_weekly_cross_asset as original


class Cases(unittest.TestCase):
    def test_isolated_and_constants(self):
        legacy,weekly=p.adapted()
        self.assertEqual((legacy.STEP,weekly.WARMUP,weekly.ASSETS),(21600,130,("ETH-USD","BTC-USD")))
        self.assertEqual((canonical.STEP,canonical.WARMUP,canonical.ASSETS),(14400,194,("WETH","cbBTC")))
        self.assertEqual((original.STEP,original.MULTIPLICITY),(14400,48))
        self.assertEqual(weekly.CANDIDATES,original.CANDIDATES)
        self.assertEqual(weekly.COSTS,original.COSTS)
        for k in ('INITIAL','CAP','FRACTION','RESERVE','MIN_NOTIONAL','SOFT_DD','HARD_DD','TARGET_VOL','VOL_FLOOR','REPS','BLOCKS','SEED'):
            self.assertEqual(getattr(original,k),getattr(weekly,k))

    def test_exact_daily_equivalence(self):
        daily=[float(100+i) for i in range(29)]
        def closes(size,stride):
            v=[12.3]*size; v[-(28*stride+1)::stride]=daily; return v
        old=closes(194,6); new=closes(130,4)
        self.assertEqual(original.prior_stats(old), p.prior_stats_6h(new))
        with self.assertRaises(ValueError): p.prior_stats_6h(new[1:])
        new[-5]=0
        with self.assertRaises(ValueError): p.prior_stats_6h(new)

    def test_targets_and_breadth(self):
        _,w=p.adapted()
        x={p.ASSETS[0]:[100+i for i in range(130)],p.ASSETS[1]:[200-i for i in range(130)]}
        self.assertEqual(w.weekly_target(w.CANDIDATES[0],x),(p.ASSETS[0],0.2))
        self.assertEqual(w.weekly_target(w.CANDIDATES[1],x),(None,0.0))
        self.assertEqual(w.weekly_target(w.CANDIDATES[2],x)[0],p.ASSETS[0])
        self.assertEqual(w.weekly_target(w.CANDIDATES[3],x),(None,0.0))

    def test_synthetic_delay_caps_and_reconciliation(self):
        l,w=p.adapted(); first=l.midnight('2024-01-01'); end=first+35*p.DAY
        bars={a:{} for a in p.ASSETS}
        for i,t in enumerate(range(first-p.WARMUP*p.STEP,end,p.STEP)):
            for k,a in enumerate(p.ASSETS):
                price=100*math.exp(i*(0.002 if k==0 else -0.001))
                bars[a][t]=l.Bar(t,price,price,price,price)
        r=w.replay(bars,first,end,w.CANDIDATES[0],l.Cost(*w.COSTS['mid']),"year",reps=25,ledger=True)
        self.assertEqual(r['fill_ledger'][0]['signal_ts'],first)
        self.assertEqual(r['fill_ledger'][0]['ts'],first+p.STEP)
        self.assertEqual(r['buy_count'],1)
        self.assertLessEqual(r['max_all_in_buy_debit_usd'],20)
        self.assertGreaterEqual(r['ending_cash_usd'],10)
        self.assertAlmostEqual(math.prod((b/a) for a,b in zip(r['daily_marks'],r['daily_marks'][1:])),r['final_exit_cost_adjusted_equity_usd']/100)
        # Removing a required bar fails rather than inventing input.
        del bars[p.ASSETS[0]][first]
        with self.assertRaises(ValueError):w.replay(bars,first,end,w.CANDIDATES[0],l.Cost(*w.COSTS['mid']),"year",reps=25)

    def test_era_continuity(self):
        l,w=p.adapted()
        def fold(a,b,x,y):
            return {'start_utc_inclusive':a+'T00:00:00Z','end_utc_exclusive':b+'T00:00:00Z','start_equity_usd':x,'end_equity_usd':y,'days':(l.midnight(b)-l.midnight(a))//p.DAY,'closed_cycles':1,'buy_fills':1,'modeled_paid_costs_usd':.5,'risk_lock_active_at_fold_end':False}
        fs=[fold('2018-09-12','2021-01-01',100,108),fold('2021-01-01','2024-01-01',108,94),fold('2024-01-01','2026-12-28',94,107)]
        r=p.aggregate_eras(fs,l);self.assertEqual(len(r),3);self.assertFalse(r[0]['complete_declared_era']);self.assertTrue(r[1]['complete_declared_era']);self.assertAlmostEqual(math.prod(1+x['net_return'] for x in r),1.07)
        fs[1]['start_equity_usd']=100
        with self.assertRaises(ValueError):p.aggregate_eras(fs,l)

if __name__=='__main__':unittest.main()
