"""Synthetic regressions for offline six-hour shock study (no provider calls)."""
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import strat01_primary_six_hour_shock as m


START=m.epoch("2018-03-01")


def history(days=10, op=100.0):
    return {a:{t:m.Bar(t,op,op,op,op,10.) for t in range(START-m.WARMUP_DAYS*m.DAY,START+days*m.DAY,m.STEP)}
            for a in m.ASSETS}


def setbar(bars,t,op=None,hi=None,lo=None,cl=None,vol=None):
    v=bars[t]
    bars[t]=m.Bar(t,op if op is not None else v.op,hi if hi is not None else v.hi,
                  lo if lo is not None else v.lo,cl if cl is not None else v.cl,
                  vol if vol is not None else v.vol)


class ShockStudyTests(unittest.TestCase):
    def test_strict_json_duplicate_and_nonfinite(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(ValueError): m.strict_json(raw)

    def test_epoch_canonical_utc_and_no_other_offset(self):
        p=m.epoch("2018-01-01")
        self.assertEqual(p,m.epoch("2018-01-01T00:00:00.000Z"))
        self.assertEqual(p,m.epoch("2018-01-01T00:00:00+00:00"))
        with self.assertRaises(ValueError): m.epoch("2018-01-01T00:00:00+01:00")

    def test_numeric_nonfinite_rejects(self):
        for x in ("inf","NaN","-1", "0"):
            with self.assertRaises(ValueError): m.numeric(x)
        self.assertEqual(m.numeric("0",0),0)

    def test_window_excludes_exact_gap_and_full_warmup(self):
        start=m.FIRST
        days={d for d in range(start,start+400*m.DAY,m.DAY) if d!=start+160*m.DAY}
        w=m.window("x",start,start+400*m.DAY,days)
        self.assertEqual(w["incomplete_days_utc"],[m.iso(start+160*m.DAY)])
        self.assertIn(m.iso(start+195*m.DAY),w["warmup_unavailable_complete_days_utc"])
        self.assertEqual(w["selected_start_utc"],m.iso(start+196*m.DAY))
        self.assertEqual(w["scored_days"],204)

    def test_window_earliest_tie(self):
        start=m.FIRST
        end=start+311*m.DAY
        days={d for d in range(start,end,m.DAY) if d!=start+155*m.DAY}
        w=m.window("x",start,end,days)
        self.assertEqual(w["selected_start_utc"],m.iso(start+35*m.DAY))
        self.assertEqual(w["scored_days"],120)

    def test_window_too_short_is_skip(self):
        start=m.FIRST
        days=set(range(start,start+100*m.DAY,m.DAY))
        w=m.window("x",start,start+100*m.DAY,days)
        self.assertIsNone(w["selected_start_utc"])
        self.assertEqual(w["scored_days"],0)

    def test_complete_days_requires_exact_four_per_asset(self):
        d=history(2)
        del d[m.ASSETS[0]][START+m.STEP]
        self.assertNotIn(START,m.complete_days(d))
        self.assertIn(START+m.DAY,m.complete_days(d))

    def test_peer_shock_recovery_is_relative_not_univariate(self):
        d=history()
        a,b=d[m.ASSETS[0]],d[m.ASSETS[1]]
        # Prior daily residuals alternate, causal shock is meaningful.
        for i in range(1,33):
            t=START-i*m.DAY-m.STEP
            v=100+(i%2)*.5
            setbar(a,t,op=v,hi=v,lo=v,cl=v)
        setbar(a,START-m.STEP,op=96.,hi=96.,lo=96.,cl=96.)
        setbar(a,START-2*m.STEP,op=95.,hi=95.,lo=95.,cl=95.)
        sig=m.candidate_signal("peer_shock_recovery",d,START)
        self.assertEqual(sig[0],m.ASSETS[0])
        self.assertGreater(sig[2],sig[1])
        setbar(b,START-m.STEP,op=90.,hi=90.,lo=90.,cl=90.)
        # Peer now fell, and no laggard with last-bar recovery.
        self.assertIsNone(m.candidate_signal("peer_shock_recovery",d,START))

    def test_signal_ignores_any_future_prices(self):
        d=history()
        s=m.candidate_signal("peer_shock_recovery",d,START)
        setbar(d[m.ASSETS[0]],START,op=1000,hi=1000,lo=1000,cl=1000)
        self.assertEqual(m.candidate_signal("peer_shock_recovery",d,START),s)

    def test_cash_is_zero_cost_and_zero_drawdown(self):
        r=m.replay("cash_only","heavy_assumed",history(3),START,START+3*m.DAY,bootstrap=False)
        self.assertEqual(r["ending_equity_after_modeled_liquidation_cost"],100.)
        self.assertEqual(r["closed_cycles"],0)
        self.assertEqual(r["conservative_possible_intrabar_drawdown_bound"],0.)
        self.assertEqual(r["net_geometric_daily_return"],0.)

    def test_flat_passive_liquidation_value_pays_both_costs(self):
        r=m.replay("btc_passive20","heavy_assumed",history(3),START,START+3*m.DAY,bootstrap=False)
        gross=(20-.05)/1.005
        expected=80+gross*(1-.005)-.05
        self.assertAlmostEqual(r["ending_equity_after_modeled_liquidation_cost"],expected)
        self.assertEqual(r["closed_cycles"],0)
        self.assertEqual(r["ending_inventory_asset"],m.ASSETS[0])
        self.assertAlmostEqual(r["recorded_modeled_paid_cost"],20-gross)
        self.assertLessEqual(r["maximum_all_in_buy_debit"],20)
        self.assertIsNone(r["profit_factor"])

    def test_delayed_fill_uses_0600_open_not_signal_bar(self):
        d=history(3)
        for t in range(START+m.STEP,START+3*m.DAY,m.STEP):
            setbar(d[m.ASSETS[0]],t,op=200.,hi=200.,lo=200.,cl=200.)
        r=m.replay("btc_passive20","fee_floor_sensitivity",d,START,START+3*m.DAY,bootstrap=False)
        self.assertAlmostEqual(r["ending_inventory_units"],20/1.001/200)
        self.assertLess(r["ending_equity_after_modeled_liquidation_cost"],100)

    def test_high_before_low_envelope_locks_and_exits_only_after_close(self):
        d=history(5)
        t=START+m.STEP
        setbar(d[m.ASSETS[0]],t,hi=120.,lo=40.,cl=100.)
        # Executable modeled exit due t+2*STEP, NOT t+STEP.
        setbar(d[m.ASSETS[0]],t+m.STEP,op=10.,hi=100.,lo=10.,cl=100.)
        r=m.replay("btc_stop20","fee_floor_sensitivity",d,START,START+5*m.DAY,bootstrap=False)
        self.assertTrue(r["soft_lock"])
        self.assertEqual(r["lock_timestamp"],m.iso(t+m.STEP))
        self.assertEqual(r["closed_cycles"],1)
        self.assertEqual(r["buys"],1)
        self.assertGreater(r["conservative_possible_intrabar_drawdown_bound"],.08)
        self.assertGreater(r["cash"],99.) # would be ~82 if exit illegally occurred at immediate next low open

    def test_gap_cannot_force_instant_exit_at_same_open(self):
        d=history(4)
        t=START+2*m.STEP
        setbar(d[m.ASSETS[0]],t,op=10.,hi=100.,lo=10.,cl=100.)
        r=m.replay("btc_stop20","fee_floor_sensitivity",d,START,START+4*m.DAY,bootstrap=False)
        self.assertEqual(r["lock_timestamp"],m.iso(t))
        self.assertEqual(r["closed_cycles"],1)
        self.assertGreater(r["cash"],99.)

    def test_candidate_cooldown_and_cycles(self):
        d=history(13)
        with patch.object(m,"candidate_signal",return_value=(m.ASSETS[0],0.,.1)):
            r=m.replay("peer_shock_recovery","fee_floor_sensitivity",d,START,START+13*m.DAY,bootstrap=False)
        self.assertEqual(r["closed_cycles"],2)
        self.assertEqual(r["buys"],3)
        self.assertEqual(r["losses"],2)
        self.assertLess(r["ending_equity_after_modeled_liquidation_cost"],100.)

    def test_missing_scoring_or_warmup_bar_refuses_entire_replay(self):
        for t in (START,START-m.DAY):
            d=history(3)
            del d[m.ASSETS[1]][t]
            with self.assertRaises(ValueError): m.replay("cash_only","fee_floor_sensitivity",d,START,START+3*m.DAY,bootstrap=False)

    def test_block_bootstrap_constant_series_and_short_window(self):
        self.assertEqual(m.block_bounds([0.]*119,30,reps=10),(None,None,0))
        a,b,n=m.block_bounds([.001]*120,30,reps=20)
        self.assertAlmostEqual(a,math.expm1(.001))
        self.assertAlmostEqual(b,a)
        self.assertEqual(n,20)

    def test_loader_aborts_on_unpinned_combined(self):
        with tempfile.TemporaryDirectory() as z:
            p=Path(z)
            (p/"BTC-USD.csv").write_bytes(b"bad")
            (p/"BTC-USD.meta.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError,"frozen authorized input"):
                m.load_asset(p,"BTC-USD")

    def test_gate_requires_all_not_one(self):
        r={"ending_equity_after_modeled_liquidation_cost":110.,"net_geometric_daily_return":.01,
           "closed_cycles":100,"profit_factor":1.5,"conservative_possible_intrabar_drawdown_bound":.10,
           "daily_block_lower_bounds":{"7":{"adjusted":.001},"30":{"adjusted":.001}}}
        matched={x:{"ending_equity_after_modeled_liquidation_cost":100.} for x in ("cash_only","btc_passive20","eth_passive20")}
        self.assertTrue(m.numeric_pass(r,matched)[1])
        r["profit_factor"]=1.49
        self.assertFalse(m.numeric_pass(r,matched)[1])

if __name__=="__main__":
    unittest.main()
