"""Synthetic fixtures only. No network or archived prices."""
from decimal import Decimal as D
from pathlib import Path
import json
import tempfile
import unittest

from scripts import strat01_range_release as r
from scripts.strat01_four_hour_spot import Bar, SCALE
from scripts.strat01_binance_holdout import Rule

START = 408
N = START + 96


def bar(i, o=100, high=101, low=99, close=100, quote=500000):
    return Bar(i*3600, o*SCALE, high*SCALE, low*SCALE, close*SCALE,
               5000*SCALE, 100, quote*SCALE, quote*SCALE//2)


def source():
    return {s:[bar(i) for i in range(N)] for s in r.SYMBOLS}


def filters():
    return {s:Rule(D(".001"), D(1000), D(".001"), D(5), D(500000), D("1e-8"))
            for s in r.SYMBOLS}


def breakout(m, s, close=103):
    for i in range(START-4,START):
        m[s][i]=bar(i, high=close+1, close=close, quote=750000)


class RangeTests(unittest.TestCase):
    def test_contract_uses_the_original_protocol_and_cost_model(self):
        p=json.loads(r.spot.pinned(r.PLAN,r.PLAN_SHA))
        self.assertEqual(tuple(p["symbols"]), r.SYMBOLS)
        self.assertTrue(r.spot.pinned(Path(r.h.__file__),r.PARENT_SHA))

    def test_uses_only_prior_bars_with_strict_ceiling_and_alphabetical_ties(self):
        m=source()
        a,b=r.SYMBOLS[:2]
        self.assertIsNone(r.choose(m, START))
        breakout(m,a,101)
        self.assertIsNone(r.choose(m, START))
        breakout(m,b)
        breakout(m,a)
        self.assertEqual(r.choose(m, START), a)
        breakout(m,b,105)
        self.assertEqual(r.choose(m, START), b)
        self.assertEqual(r.choose({s:rows[:START] for s,rows in m.items()}, START), b)
        with self.assertRaises(ValueError):
            r.choose(m, START-1)

    def test_noisy_range_and_subthreshold_turnover_block(self):
        m=source()
        s=r.SYMBOLS[0]
        breakout(m,s)
        m[s][START-5]=bar(START-5, low=85)
        self.assertIsNone(r.choose(m, START))
        m[s][START-5]=bar(START-5)
        m[s][START-3]=bar(START-3,quote=749999)
        self.assertIsNone(r.choose(m, START))
        with self.assertRaises(ValueError):
            r.choose(m, 384)

    def test_no_forward_fill_on_duplicate_gap_or_untraded_hour(self):
        for bad in (bar(16), bar(14), bar(15,quote=0),bar(15)._replace(trades=0)):
            m=source()
            m[r.SYMBOLS[-1]][15]=bad
            with self.assertRaises(ValueError):
                r.validate(m,0,N)

    def test_delayed_buy_and_trailing_exit(self):
        m=source()
        s=r.SYMBOLS[0]
        m[s][START+1]=bar(START+1,o=101)
        m[s][START+2]=bar(START+2,low=96,close=97)
        a=r.simulate(m,filters(),START,N,{START:s},1)
        buy,sale=a["fills"]
        self.assertEqual([x["ts"]//3600 for x in (buy,sale)],[START+1,START+4])
        self.assertEqual(D(buy["price"]), D("101.101"))
        self.assertEqual(sale["trigger"],"channel")
        self.assertEqual(a["closed"],1)
        self.assertLess(a["end"],100)
        self.assertAlmostEqual(a["end"]-100, float(a["cycles"][0]))
        self.assertEqual(a["days"],4)
        self.assertIsNone(a["corrected_lower"]["30"])
        self.assertFalse(a["passed"])

    def test_cost_stress_time_exit_and_cash_reconciliation(self):
        m=source()
        a,b=r.SYMBOLS[:2]
        schedule={START:a,START+4:b}
        results=[r.simulate(m,filters(),START,N,schedule,f) for f in (1,2)]
        self.assertLess(results[1]["end"],results[0]["end"])
        for x in results:
            self.assertEqual(x["fills"][-1]["ts"]//3600,START+73)
            self.assertFalse(x["signals"][1]["eligible"])
            self.assertEqual(x["closed"],1)
            self.assertEqual(D(x["gross_move"]),0)
            self.assertEqual(D(x["cash"]),D(100)-D(x["fees"])-D(x["adverse"]))
            self.assertAlmostEqual((x["end"]/100)**.25-1,x["daily_geometric"])

    def test_risk_lock_survives_midnight_and_delayed_sale(self):
        s=r.SYMBOLS[0]
        m=source()
        m[s][START+1]=bar(START+1,low=40)
        a=r.simulate(m,filters(),START,N,{START:s,START+48:s},1)
        self.assertEqual(a["halt"],"max_drawdown")
        self.assertEqual(a["fills"][-1]["ts"]//3600,START+3)
        self.assertEqual(a["closed"],1)
        self.assertFalse(a["signals"][-1]["eligible"])
        self.assertFalse(a["passed"])

    def test_blocked_exit_carried_without_a_fictitious_sale(self):
        s=r.SYMBOLS[0]
        m=source()
        for i in range(START+72,N):
            m[s][i]=bar(i,quote=1)
        a=r.simulate(m,filters(),START,N,{START:s},1)
        self.assertEqual(a["held"],s)
        self.assertGreater(a["end"],float(a["cash"]))
        self.assertEqual(a["closed"],0)
        self.assertEqual(len(a["rejections"]),23)
        self.assertFalse(a["passed"])

    def test_windfall_reduces_over_two_hours_without_dust(self):
        m=source()
        s=r.SYMBOLS[0]
        for i in range(START+72,N):
            m[s][i]=bar(i,150,151,149,150)
        a=r.simulate(m,filters(),START,N,{START:s},1)
        self.assertEqual(len(a["fills"]),3)
        self.assertEqual(a["closed"],1)
        self.assertIsNone(a["held"])
        self.assertTrue(all(5<=D(row["gross"])<=25 for row in a["fills"]))

    def test_veto_rounds_lot_and_preserves_cash(self):
        rule=filters()[r.SYMBOLS[0]]
        self.assertFalse(r.can_sell(rule,D(".051"),100*SCALE,1))
        self.assertTrue(r.can_sell(rule,D(".060"),100*SCALE,1))
        self.assertFalse(r.can_sell(rule,D(".0604"),100*SCALE,1))
        self.assertFalse(r.can_sell(rule,D(".0556"),100*SCALE,2))

    def test_cash_and_unavailable_metrics_are_distinct(self):
        flat=r.simulate(source(),filters(),START,N,{},1)
        self.assertEqual(flat["end"],100)
        self.assertIsNone(flat["profit_factor"])
        self.assertIsNone(flat["sharpe"])
        self.assertFalse(flat["passed"])
        self.assertEqual(flat["daily_equity"],[100.]*4)

    def test_missing_inputs_and_unsafe_paths_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                r.study(Path(tmp),"a"*64,False)
            with self.assertRaises(ValueError):
                r.study(Path(tmp),"x",True)

    def test_panels_share_the_prior_end_and_never_restart_equity(self):
        days = (r.h.epoch(35)-r.h.epoch(11))//86400
        account = {"daily_equity":[100-(i+1)/100 for i in range(days)]}
        panels = r.panels(account,[11,17,23,29,35])
        self.assertEqual(sum(p["days"] for p in panels),730)
        for left,right in zip(panels,panels[1:]):
            self.assertEqual(left["end"],right["initial"])
        self.assertAlmostEqual(panels[-1]["end"],92.70)
        with self.assertRaises(ValueError):
            r.panels(account,[11,17,23,29])

    def test_bad_cost_or_clock_never_scores(self):
        for cost in (0,True,3):
            with self.assertRaises(ValueError):
                r.simulate(source(),filters(),START,N,{},cost)
        for schedule in ({START+1:r.SYMBOLS[0]}, {START:"ETHUSDT"}, {N:r.SYMBOLS[0]}):
            with self.assertRaises(ValueError):
                r.simulate(source(),filters(),START,N,schedule,1)
