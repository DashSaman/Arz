import math
import unittest
from scripts import strat01_primary_stress_absorption as p


class FrozenDiagnosticTests(unittest.TestCase):
    def test_completed_day_stress_and_absorption(self):
        t=p.START+40*p.DAY
        d={a:{x:(110.,90.,100.,100.) for x in range(t-p.LOOKBACK,t,p.DAY)} for a in p.ASSETS}
        d[p.BTC][t-p.DAY]=(99.,91.,96.,100.)
        d[p.ETH][t-p.DAY]=(99.,90.,96.,100.)
        self.assertTrue(p.evaluate_signal(d,t))
        d[p.BTC][t]=(1.,1.,1.,1e10)
        self.assertTrue(p.evaluate_signal(d,t)) # current bar/day never read
        d[p.BTC][t-p.DAY]=(110.,91.,96.,100.)
        self.assertFalse(p.evaluate_signal(d,t))
        d[p.BTC][t-p.DAY]=(99.,91.,96.,99.)
        self.assertFalse(p.evaluate_signal(d,t))
        del d[p.BTC][t-31*p.DAY]
        self.assertIsNone(p.evaluate_signal(d,t))

    def test_overlap_and_reserved_missing_window(self):
        from unittest.mock import patch
        first=p.START+40*p.DAY;end=first+10*p.DAY
        bar=p.Bar(100,100,100,100,1)
        bars={a:{x:bar for x in range(first-31*p.DAY,end,p.STEP)} for a in p.ASSETS}
        del bars[p.BTC][first+2*p.STEP]
        with patch.object(p,'evaluate_signal',return_value=True):e,c=p.schedule(bars,first,end)
        self.assertEqual([x['disposition'] for x in e],['INCOMPLETE_BTC_TRADE_CENSORED','OVERLAP_OR_SAME_BOUNDARY_SKIP','OVERLAP_OR_SAME_BOUNDARY_SKIP','OVERLAP_OR_SAME_BOUNDARY_SKIP','SCORED','OVERLAP_OR_SAME_BOUNDARY_SKIP','OVERLAP_OR_SAME_BOUNDARY_SKIP','OVERLAP_OR_SAME_BOUNDARY_SKIP','RIGHT_CENSORED','OVERLAP_OR_SAME_BOUNDARY_SKIP'])
        self.assertEqual(c['triggered'],10)

    def test_fixed_debit_and_missing_pair(self):
        t=p.START;bar=p.Bar(100,100,100,100,1)
        b={a:{x:bar for x in range(t,t+p.HORIZON+p.STEP,p.STEP)} for a in p.ASSETS}
        r,f=p.COSTS['mid_assumed'];expected=(((20.-f)/(1+r))*(1-r)-f)/20.-1
        self.assertAlmostEqual(p.trade_return(b,p.BTC,t,t+p.HORIZON,(r,f)),expected)
        del b[p.ETH][t+p.STEP]
        e=[{'disposition':'SCORED','entry_epoch':t,'exit_epoch':t+p.HORIZON}]
        p.attach_results(b,e)
        self.assertIsNone(e[0]['modeled_trade_returns']['mid_assumed']['eth_same_time_net_return_per_debit'])
        self.assertIsNone(e[0]['modeled_trade_returns']['mid_assumed']['btc_28_days_earlier_net_return_per_debit'])

    def test_bootstrap_events_not_inactive_zero_mean(self):
        v={p.START+3*p.DAY:.1,p.START+20*p.DAY:.1}
        r=p.block_bootstrap(v,p.START,p.START+60*p.DAY,7,reps=400)
        self.assertAlmostEqual(r['adjusted_lower'],.1)
        self.assertGreater(r['empty_draws'],0)
        self.assertEqual(r,p.block_bootstrap(v,p.START,p.START+60*p.DAY,7,reps=400))
        self.assertIsNone(p.block_bootstrap({p.START:.1},p.START,p.START+60*p.DAY,7,reps=10)['adjusted_lower'])

    def test_capped_account_delay_stop_and_no_reset(self):
        first=p.START+40*p.DAY;end=first+60*p.DAY
        bars={a:{t:p.Bar(100,100,100,100,1) for t in range(first,end,p.STEP)} for a in p.ASSETS}
        t=first+p.STEP
        # First held bar falls sharply; observed only through completed envelope; exit one bar after observation.
        bars[p.BTC][t]=p.Bar(100,100,50,50,1)
        bars[p.BTC][t+p.STEP]=p.Bar(50,50,50,50,1)
        bars[p.BTC][t+2*p.STEP]=p.Bar(40,40,40,40,1)
        events=[{'signal_epoch':first,'entry_epoch':t,'exit_epoch':t+p.HORIZON,'disposition':'SCORED'},{'signal_epoch':first+4*p.DAY,'entry_epoch':t+4*p.DAY,'exit_epoch':t+4*p.DAY+p.HORIZON,'disposition':'SCORED'}]
        r=p.account(bars,events,first,end,'candidate',(0.001,0.),reps=25)
        self.assertEqual(r['closed_cycles'],1);self.assertEqual(r['buy_fills'],1);self.assertEqual(r['skipped_entries'],1)
        self.assertEqual(r['soft_lock_utc'],p.source.utc(t+p.STEP));self.assertGreater(r['max_high_before_low_envelope_drawdown'],.1)
        self.assertAlmostEqual(r['ending_cash_usd'],80.+20./1.001*.4*.999)
        self.assertIsNone(r['ending_position']);self.assertFalse(r['all_gates']);self.assertLessEqual(r['max_all_in_buy_debit_usd'],20.)
        b=p.account(bars,events,first,end,'cash_only',(0.001,0.),reps=25);self.assertEqual(b['total_net_return'],0.)

    def test_pair_subsets_and_era_attribution(self):
        t=p.START+3*p.DAY
        base={'btc_triggered_net_return_per_debit':.1,'eth_same_time_net_return_per_debit':.06,'btc_28_days_earlier_net_return_per_debit':None}
        e=[{'signal_epoch':t,'disposition':'SCORED','modeled_trade_returns':{'mid_assumed':base}},{'signal_epoch':t+4*p.DAY,'disposition':'SCORED','modeled_trade_returns':{'mid_assumed':{**base,'btc_triggered_net_return_per_debit':-.1,'eth_same_time_net_return_per_debit':None,'btc_28_days_earlier_net_return_per_debit':.08}}}]
        r=p.event_summary(e,p.START,p.START+60*p.DAY,'mid_assumed',reps=10)
        self.assertEqual(r['own']['n'],2);self.assertEqual(r['peer_excess']['n'],1);self.assertEqual(r['lag_excess']['n'],1);self.assertEqual(r['eth_pairs_missing'],1);self.assertEqual(r['lag_pairs_missing'],1)
        self.assertAlmostEqual(r['peer_excess']['mean'],.04);self.assertAlmostEqual(r['lag_excess']['mean'],-.18)

if __name__=='__main__':unittest.main()
