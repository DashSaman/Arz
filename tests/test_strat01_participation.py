"""Offline participation tests with synthetic, synchronized hourly bars."""
from decimal import Decimal as D
import json
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_participation as p
from scripts.strat01_four_hour_spot import Bar, SCALE
from scripts.strat01_binance_holdout import Rule


I = 24*30
A, B = p.SYMBOLS[:2]


def fixture():
    bars = [Bar(i*3600, 100*SCALE, 101*SCALE, 99*SCALE, 100*SCALE,
                10000*SCALE, 1000, 1000000*SCALE, 500000*SCALE) for i in range(I+72)]
    return {s:list(bars) for s in p.SYMBOLS}


def rules():
    return {s:Rule(D(".001"), D(10000), D(".001"), D(5), D(900000), D("1e-8"))
            for s in p.SYMBOLS}


def account(m, factor=1, asset="quote", schedule=None):
    return p.simulate(m, rules(), dict.fromkeys(p.SYMBOLS, D("1e-8")), I, I+72,
                      {I:A} if schedule is None else schedule, factor, asset)


class ParticipationTests(unittest.TestCase):
    def test_frozen_inputs(self):
        plan = json.loads(p.spot.pinned(p.PLAN, p.PLAN_SHA))
        self.assertEqual(tuple(plan["symbols"]), p.SYMBOLS)
        self.assertEqual(tuple(plan["models"]), p.MODELS)
        self.assertEqual(p.COMPARISONS, 280+3*3*4*2)
        p.check_sources()

    def test_breadth_counts_disjoint_gainers_and_buys_smallest_positive(self):
        m = fixture()
        for j,s in enumerate(p.SYMBOLS[:5]):
            m[s][I-1] = m[s][I-1]._replace(close=(101 if j in (1,2) else 102)*SCALE)
        self.assertEqual(p.choose(m,I)["breadth_flip"], B)
        for s in (A,B):
            m[s][I-7] = m[s][I-7]._replace(close=101*SCALE)
        self.assertNotIn("breadth_flip",p.choose(m,I))

    def test_print_count_and_each_half_matter(self):
        m = fixture()
        for i in range(I-6,I):
            m[A][i] = m[A][i]._replace(trades=1500, taker_quote=600000*SCALE)
        self.assertEqual(p.choose(m,I)["small_prints"], A)
        m[A][I-1] = m[A][I-1]._replace(taker_quote=300000*SCALE)
        self.assertNotIn("small_prints",p.choose(m,I))
        m[A][I-1] = m[A][I-1]._replace(taker_quote=600000*SCALE, trades=1499)
        self.assertNotIn("small_prints",p.choose(m,I))

    def test_utc_rank_uses_same_delayed_slot_and_no_future(self):
        m = fixture()
        for j in range(1,20):
            i = I-j*24+13
            m[A][i] = m[A][i]._replace(open=101*SCALE)
        original = p.choose(m,I)
        self.assertEqual(original, {"utc_persistence":A})
        self.assertEqual(original, p.choose({s:v[:I] for s,v in m.items()}, I))
        m[A][I-11] = m[A][I-11]._replace(open=100*SCALE)
        self.assertNotIn("utc_persistence",p.choose(m,I))

    def test_bad_roster_clock_and_history(self):
        m = fixture()
        for k in (0,666,I+1,I+78):
            with self.assertRaises(ValueError):
                p.choose(m,k)
        m.pop(B)
        with self.assertRaises(ValueError):
            p.choose(m,I)

    def test_no_gap_or_duplicate_imputation(self):
        m = fixture()
        p.validate(m,0,I+72)
        m[B][I] = m[B][I-1]
        with self.assertRaises(ValueError):
            p.validate(m,0,I+72)

    def test_lag_exit_and_no_overlapping_trade(self):
        a = account(fixture(),schedule={I:A,I+6:B,I+12:A})
        self.assertEqual([f["ts"] for f in a["fills"]], [(I+1)*3600,(I+13)*3600])
        self.assertEqual([f["eligible"] for f in a["signals"]], [True,False,False])
        self.assertEqual(a["closed"],1)
        self.assertLess(a["end"],100)
        self.assertEqual(len(a["daily_equity"]),3)
        self.assertFalse(a["passed"])

    def test_base_fee_and_dust_are_debited_once(self):
        a = account(fixture(),asset="base")
        buy,sell = a["fills"]
        self.assertEqual(buy["fee_asset"], A[:-4])
        self.assertEqual(D(buy["units"]), D(".199"))
        self.assertEqual(D(buy["fee"]), D(".000199"))
        self.assertEqual(D(sell["units"]), D(".198"))
        self.assertEqual(D(a["dust"][A]), D(".000801"))
        expected = D(100) - D(".199")*D("100.1") + D(".198")*D("99.9") - D(".0197802")
        self.assertEqual(D(a["cash"]),expected)
        self.assertEqual(sell["fee_asset"],"USDT")
        self.assertTrue(a["checks"]["flat"])

    def test_stress_and_quote_reconciliation(self):
        regular = account(fixture())
        stress = account(fixture(),factor=2)
        self.assertLess(stress["end"],regular["end"])
        for a in (regular,stress):
            self.assertFalse(a["dust"])
            self.assertEqual(D(a["cash"]),D(100)+D(a["gross_move"])-D(a["adverse"])-D(a["fees"]))
            self.assertTrue(all(x["fee_asset"]=="USDT" for x in a["fills"]))

    def test_loss_lock_survives_midnight(self):
        m = fixture()
        m[A][I+2] = m[A][I+2]._replace(low=70*SCALE)
        a = account(m,schedule={I:A,I+24:B})
        self.assertEqual(a["halt"],"daily_loss")
        self.assertEqual(a["fills"][-1]["ts"],(I+4)*3600)
        self.assertFalse(a["signals"][-1]["eligible"])
        self.assertEqual(a["closed"],1)

    def test_retry_without_fake_exit(self):
        m = fixture()
        m[A][I+12]=m[A][I+12]._replace(quote=100*SCALE)
        a=account(m)
        self.assertEqual(a["fills"][-1]["ts"],(I+14)*3600)
        self.assertEqual(a["rejections"][0]["reason"],"liquidity_cap")

    def test_empty_path_is_not_evidence(self):
        a=account(fixture(),schedule={})
        self.assertIsNone(a["profit_factor"])
        self.assertIsNone(a["sharpe"])
        self.assertEqual(a["end"],100)
        self.assertFalse(a["passed"])

    def test_missing_or_tampered_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            with self.assertRaises(ValueError):
                p.load(path,"0"*64,False)
            (path/"first.json").write_text("{}")
            with self.assertRaises(ValueError):
                p.load(path,"0"*64,False)

    def test_utc_threshold_is_strict_and_all_history_is_lagged(self):
        m = fixture()
        for j in range(1,29):
            i = I-j*24+13
            m[A][i] = m[A][i]._replace(open=100*SCALE+41*SCALE//100)
        self.assertNotIn("utc_persistence", p.choose(m,I))
        for j in range(1,29):
            i = I-j*24+13
            m[A][i] = m[A][i]._replace(open=m[A][i].open+1)
        self.assertEqual(p.choose(m,I)["utc_persistence"], A)

    def test_blocked_sale_keeps_inventory_and_does_not_count_as_closed(self):
        m = fixture()
        for j in range(I+12, I+72):
            m[A][j] = m[A][j]._replace(quote=100*SCALE)
        a = account(m,asset="base")
        self.assertEqual(a["held"], A)
        self.assertFalse(a["checks"]["flat"])
        self.assertEqual(a["closed"],0)
        self.assertGreater(D(a["inventory_mark"]),0)
        self.assertIsNone(a["gross_move"])

    def test_reject_invalid_cases(self):
        m = fixture()
        for f,c in ((True,"base"), (3,"base"), (1,"third")):
            with self.assertRaises(ValueError):
                account(m,factor=f,asset=c)
        with self.assertRaises(ValueError):
            account(m,schedule={I+1:A})

    def test_split_sale_and_same_lot_residual_tracking(self):
        m = fixture()
        for j in range(I+13,I+72):
            m[A][j] = m[A][j]._replace(open=150*SCALE,high=150*SCALE,
                                       low=150*SCALE,close=150*SCALE)
        a = account(m,asset="base")
        self.assertEqual([x["side"] for x in a["fills"]], ["buy","sell","sell"])
        self.assertEqual(a["closed"],1)
        self.assertEqual(D(a["units"]),0)
        self.assertTrue(all(D(x["gross"]) <= D(25) for x in a["fills"]))
        self.assertEqual(D(a["dust"][A]),D(".000801"))

    def test_turnover_per_trade_is_separate_from_trade_count(self):
        m=fixture()
        for j in range(I-6,I):
            m[A][j] = m[A][j]._replace(trades=2000, quote=2000000*SCALE,
                                       taker_quote=1200000*SCALE)
        self.assertNotIn("small_prints",p.choose(m,I))
