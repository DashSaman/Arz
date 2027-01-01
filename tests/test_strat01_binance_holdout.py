"""Synthetic tests for the pinned Binance Spot holdout, never scoring exchange data."""
import json
import math
from decimal import Decimal as D
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_binance_holdout as h
from scripts.strat01_four_hour_spot import Bar, SCALE, pinned


def rules():
    return {s: h.Rule(D(".001"), D("10000"), D(".001"), D(5), D("9000000"), D("1e-8"))
            for s in h.SYMBOLS}


def row(i, price=100, quote=1000000):
    p = int(price*SCALE)
    return Bar(i*3600, p, p+SCALE, p-SCALE, p, int(quote/price*SCALE), 100,
               quote*SCALE, quote*SCALE//2)


def data(days=10):
    return {sym: [row(i) for i in range(24*days)] for sym in h.SYMBOLS}


def fake_info():
    return {"symbols": [{"symbol": "SOLUSDT", "baseAsset": "SOL", "quoteAsset": "USDT",
        "isSpotTradingAllowed": True, "status": "TRADING", "quoteCommissionPrecision": 8,
        "orderTypes": ["MARKET"], "filters": [
            {"filterType":"LOT_SIZE","minQty":"0.001","maxQty":"10000","stepSize":"0.001"},
            {"filterType":"MARKET_LOT_SIZE","minQty":"0","maxQty":"9000","stepSize":"0"},
            {"filterType":"NOTIONAL","minNotional":"5","maxNotional":"9000000",
             "applyMinToMarket":True,"applyMaxToMarket":False}
        ]}]}


class SpotValidation(unittest.TestCase):
    def test_locked_hypotheses(self):
        plan = json.loads(pinned(h.PLAN, h.PLAN_SHA))
        self.assertEqual(tuple(plan["universe"]), h.SYMBOLS)
        self.assertEqual(set(plan["models"]), set(h.MODELS))
        self.assertEqual(h.month(0), "2024-01")
        self.assertEqual(h.month(33), "2026-10")
        self.assertEqual(h.month(34), "2026-11")

    def test_market_filters_reject_missing_duplicate_or_wrong_symbol(self):
        valid = h.rules_from(fake_info(), ("SOLUSDT",))["SOLUSDT"]
        self.assertEqual(valid.maximum, 9000)
        self.assertEqual(valid.step, D(".001"))
        for field, value in (("baseAsset","ETH"),("status","HALT"),("isSpotTradingAllowed",False),
                             ("quoteCommissionPrecision",True), ("orderTypes",[])):
            x = fake_info()
            x["symbols"][0][field] = value
            with self.assertRaises(ValueError):
                h.rules_from(x, ("SOLUSDT",))
        for duplicate in (True,False):
            x = fake_info()
            f = x["symbols"][0]["filters"]
            if duplicate:
                f.append(f[0])
            else:
                f.pop()
            with self.assertRaises(ValueError):
                h.rules_from(x, ("SOLUSDT",))

    def test_signal_distinct_rules_no_lookahead_and_ties(self):
        m = data()
        t = 192
        self.assertEqual(h.choose(m,t,"trend_pullback"),None)
        for sym in h.SYMBOLS:
            m[sym][t-13] = row(t-13,110)
            m[sym][t-1] = row(t-1,104)
        self.assertEqual(h.choose(m,t,"trend_pullback"),"LINKUSDT")
        m["LTCUSDT"][t-3] = row(t-3,93)
        self.assertEqual(h.choose(m,t,"relative_recovery"),"LTCUSDT")
        m["XRPUSDT"][t-1] = row(t-1,108,5000000)
        self.assertEqual(h.choose(m,t,"volume_expansion"),"XRPUSDT")
        for model in h.MODELS:
            truncated = {k:v[:t] for k,v in m.items()}
            self.assertEqual(h.choose(m,t,model),h.choose(truncated,t,model))
        with self.assertRaises(ValueError):
            h.choose(m,173,"trend_pullback")

    def test_gaps_and_misaligned_markets(self):
        m = data()
        for bad in (m["SOLUSDT"][:-1], m["SOLUSDT"][:10]+m["SOLUSDT"][9:-1]):
            with self.assertRaises(ValueError):
                h.synchronized({**m, "SOLUSDT":bad})

    def test_trade_clock_lots_cash_and_counterfactual(self):
        m = data()
        a = h.simulate(m, rules(), 192, 240, {192:"SOLUSDT"}, 1)
        self.assertEqual([x["ts"] for x in a["fills"]],[193*3600,203*3600])
        self.assertEqual(a["closed"],1)
        self.assertEqual(a["days"],2)
        self.assertAlmostEqual(a["daily_geometric"], math.sqrt(a["end"]/100)-1)
        self.assertEqual(a["profit_factor"],0)
        self.assertEqual(a["halt"],None)
        self.assertAlmostEqual(a["end"],100-.199*(100.1-99.9)-.199*200*.001)
        self.assertLess(h.simulate(m,rules(),192,240,{192:"SOLUSDT"},2)["end"],a["end"])

    def test_trailing_liquidity_and_exit_retry(self):
        m = data()
        m["LTCUSDT"][192] = row(192,quote=500)
        a = h.simulate(m,rules(),192,240,{192:"LTCUSDT"},1)
        self.assertEqual(a["end"],100)
        self.assertEqual(a["rejections"][0]["reason"],"liquidity_cap")
        m["LTCUSDT"][192] = row(192)
        m["LTCUSDT"][202] = row(202,quote=500)
        b = h.simulate(m,rules(),192,240,{192:"LTCUSDT"},1)
        self.assertEqual(b["fills"][1]["ts"],204*3600)
        self.assertEqual(b["closed"],1)

    def test_permanent_stop_and_no_reset_or_simultaneous_position(self):
        m = data()
        m["LINKUSDT"][194] = m["LINKUSDT"][194]._replace(low=70*SCALE)
        a = h.simulate(m,rules(),192,240,{192:"LINKUSDT",204:"SOLUSDT",216:"XRPUSDT"},1)
        self.assertEqual(a["closed"],1)
        self.assertEqual(a["halt"],"daily_loss")
        self.assertEqual(a["fills"][-1]["ts"],196*3600)
        self.assertEqual(a["daily_equity"][0],a["daily_equity"][1])
        self.assertGreater(a["drawdown"],.05)

    def test_rounding_conserves_quote(self):
        rule = rules()["SOLUSDT"]
        qty = h.affordable(rule,D("100.1"),D(20),D(".001"))
        self.assertEqual(qty, D(".199"))
        self.assertEqual(h.commission(rule,D(".123456789"),D(".001")), D(".00012346"))
        self.assertEqual(h.affordable(rule,D("100000"),D(9),D(".001")), 0)

    def test_incomplete_ledger_cannot_pass(self):
        m = data()
        for i in range(214,240):
            m["SOLUSDT"][i] = row(i, quote=100)
        a = h.simulate(m,rules(),192,240,{204:"SOLUSDT"},1)
        self.assertEqual(a["closed"],0)
        self.assertEqual(a["held"],"SOLUSDT")
        self.assertGreater(a["end"],float(a["cash"]))
        self.assertIsNone(a["profit_factor"])
        self.assertFalse(a["passed"])

    def test_missing_index_or_bad_hash_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                h.load(Path(tmp),Path(tmp)/"bad.json","0"*64,18)

    def test_partial_sell_follows_lot_and_does_not_inflate_closed_count(self):
        m = data()
        for i in range(203,205):
            m["SOLUSDT"][i] = row(i,price=140)
        a = h.simulate(m,rules(),192,240,{192:"SOLUSDT"},1)
        self.assertEqual(a["closed"],1)
        self.assertEqual(len(a["fills"]),3)
        self.assertEqual(sum(D(f["units"]) for f in a["fills"][1:]),D(a["fills"][0]["units"]))
        for f in a["fills"]:
            self.assertTrue(D(5) <= D(f["gross"]) <= D(25))
        self.assertAlmostEqual(100+float(a["cycles"][0]),a["end"])

    def test_no_buy_on_blocked_exit_and_no_fake_flatness(self):
        m = data()
        for i in (202,203):
            m["SOLUSDT"][i] = row(i,quote=1)
        a = h.simulate(m,rules(),192,240,{192:"SOLUSDT",204:"LINKUSDT"},1)
        self.assertEqual(a["closed"],1)
        self.assertFalse(a["signals"][1]["eligible"])
        self.assertEqual(a["fills"][-1]["ts"],205*3600)

    def test_calendar_limits_and_cost_case(self):
        m = data()
        for args in [(192,239,{},1),(192,240,{193:"LTCUSDT"},1),(192,240,{},True)]:
            with self.assertRaises(ValueError):
                h.simulate(m,rules(),*args)
        a = h.simulate(m,rules(),192,240,{},2)
        self.assertEqual(a["end"],100)
        self.assertEqual(a["closed"],0)
        self.assertFalse(a["passed"])
        self.assertIsNone(a["sharpe"])

    def test_volatility_sizing_and_constraints(self):
        seq = data()["XRPUSDT"]
        self.assertEqual(h.budget(seq,192,D(100)),20)
        self.assertEqual(h.budget(seq,192,D(11)),1)
        seq[185] = row(185,price=150)
        self.assertLess(h.budget(seq,192,D(100)),5)
        rule = rules()["XRPUSDT"]
        for quantity in (D(".0001"),D(".049"),D(".1022")):
            self.assertFalse(h.valid_lot(rule,quantity,D(100)))

    def test_deterministic_bootstrap_and_no_short_block_credit(self):
        a = h.simulate(data(39),rules(),192,936,{},1)
        self.assertEqual(a["corrected_lower"],{"7":0.0,"30":None})
        self.assertEqual(a["days"],31)
        self.assertFalse(a["checks"]["bounds"])
