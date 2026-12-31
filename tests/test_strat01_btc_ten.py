"""Deterministic causal model and account checks, no external data."""
import math
import unittest
from decimal import Decimal as D

from scripts import strat01_btc_ten as btc
from scripts import strat01_participation as p
from scripts.strat01_four_hour_spot import Bar, SCALE


def fixture():
    n = 183 * 24
    bars = []
    for i in range(n):
        price = (10000 + (i//24) * 5 + i % 20)*SCALE
        bars.append(Bar(btc.h.epoch(0)+3600*i, price, price+SCALE, price-SCALE, price,
                        100*SCALE, 1000, 1000000*SCALE, 600000*SCALE))
    return bars


class ModelTests(unittest.TestCase):
    def test_plan_and_all_variants(self):
        self.assertEqual(tuple(btc.plan()["models"]), btc.NAMES)
        self.assertEqual(len(btc.NAMES),10)
        self.assertEqual(len(btc.variants([True]*10)),21)
        self.assertEqual(btc.COMPARISONS,352+3*(21*4+3)*2)

    def test_quorum_stays_fixed_on_ablation(self):
        v = btc.variants([True]*7+[False]*3)
        self.assertTrue(v["all"])
        self.assertFalse(v["drop_power"])
        self.assertTrue(v["drop_flow"])
        self.assertTrue(v["power"])
        self.assertFalse(v["flow"])
        with self.assertRaises(ValueError):
            btc.variants([True]*9)
        with self.assertRaises(ValueError):
            btc.variants([1]*10)

    def test_future_session_never_affects_vote(self):
        bars = fixture()
        end = 182*24
        a = btc.decision(bars,end)
        self.assertEqual(a,btc.decision(bars[:end],end))
        bars[end+1] = bars[end+1]._replace(open=10**20)
        self.assertEqual(a,btc.decision(bars,end))
        self.assertEqual(len(a[0]),10)
        self.assertTrue(a[0][-1])
        self.assertEqual(a[1],"sideways")
        for i in (179*24,end+1,len(bars)+24):
            with self.assertRaises(ValueError):
                btc.decision(bars,i)

    def test_signal_math_and_flat_inputs(self):
        self.assertAlmostEqual(btc.harmonic([.01]*84),.01)
        self.assertAlmostEqual(btc.harmonic([math.cos(i*math.tau/7) for i in range(84)]),1.)
        self.assertTrue(btc.logistic([(1.,0.,0.,0.)]*90,[1]*90,(1.,0.,0.,0.)))
        self.assertFalse(btc.logistic([(1.,0.,0.,0.)]*90,[0]*90,(1.,0.,0.,0.)))
        bars = fixture()
        price = 10000*SCALE
        flat = [r._replace(open=price,close=price,high=price,low=price) for r in bars]
        self.assertEqual(btc.decision(flat,182*24)[0],[False]*10)

    def test_validation_does_not_bridge_gaps(self):
        bars = fixture()
        btc.validate(bars,len(bars))
        bars[11] = bars[10]
        with self.assertRaises(ValueError):
            btc.validate(bars,len(bars))
        with self.assertRaises(ValueError):
            btc.validate(fixture()[:-1],len(bars))

    def test_delay_low_liquidity_and_costs(self):
        seq = fixture()
        s = "BTCUSDT"
        rule = btc.h.Rule(D(".00001"),D(1000),D(".00001"),D(5),D(900000),D("1e-8"))
        start = 182*24
        def sim(**kw):
            return p.simulate({s:seq},{s:rule},{s:D("1e-8")},start,len(seq),
                              {start:s},1,"quote",symbols=(s,),comparisons=874,**kw)
        one,two = sim(),sim(delay=2)
        self.assertEqual([x["ts"] for x in one["fills"]],[seq[start+j].t for j in (1,13)])
        self.assertEqual([x["ts"] for x in two["fills"]],[seq[start+j].t for j in (2,14)])
        self.assertLess(one["end"],100)
        thin = sim(thin=True)
        self.assertEqual(thin["rejections"][0]["reason"],"liquidity_cap")
        self.assertEqual(thin["end"],100)
        for delay in [0,True,3]:
            with self.assertRaises(ValueError):
                sim(delay=delay)

    def test_regimes_attribute_every_day_without_resets(self):
        r = btc.regimes([99.,101.,103.,102.],["up","up","down","sideways"])
        self.assertEqual(r["up"]["days"],2)
        self.assertAlmostEqual(math.prod(1+x["return"] for x in r.values()),1.02)
        self.assertEqual(btc.regimes([100.],["up"])["down"]["return"],None)
        with self.assertRaises(ValueError):
            btc.regimes([100.,102.],["up"])

    def test_delayed_risk_sale_and_permanent_lock(self):
        seq = fixture()
        start = 180*24
        s = btc.SYMBOL
        rule = btc.h.Rule(D(".00001"),D(1000),D(".00001"),D(5),D(900000),D("1e-8"))
        for low, reason in ((8500,"daily_loss"),(6000,"max_drawdown")):
            seq[start+2] = seq[start+2]._replace(low=low*SCALE)
            a = p.simulate({s:seq},{s:rule},{s:D("1e-8")},start,len(seq),
                           {start:s,start+24:s},1,"quote",symbols=(s,),comparisons=874,delay=2)
            self.assertEqual(a["halt"],reason)
            self.assertEqual(a["fills"][-1]["ts"],seq[start+5].t)
            self.assertEqual(a["fills"][-1]["trigger"],"risk")
            self.assertFalse(a["signals"][-1]["eligible"])
            self.assertEqual(a["closed"],1)

    def test_prior_regime_uses_no_current_day_price(self):
        seq = fixture()
        start = 180*24
        for pct, expected in ((94,"down"),(95,"sideways"),(105,"sideways"),(106,"up")):
            price = seq[start-31*24+23].close*pct//100
            seq[start-1] = seq[start-1]._replace(close=price)
            self.assertEqual(btc.decision(seq,start)[1],expected)
