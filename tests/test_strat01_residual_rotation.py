"""Synthetic checks for causal volatility selection, controls and sealed inputs."""
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_residual_rotation as r
from scripts.strat01_four_hour_spot import Bar

A, B, C = r.SYMBOLS[:3]
END = 198


def market():
    return {s: [Bar(i*3600, 100, 150, 50, 100, 1, 1, 100, 50)
                for i in range(END+4)] for s in r.SYMBOLS}


def jump(m, symbol, prior, latest):
    for j in range(END-25, END):
        m[symbol][j] = m[symbol][j]._replace(close=100+prior)
    m[symbol][END-1] = m[symbol][END-1]._replace(close=100+prior+latest)


class ResidualRotationTests(unittest.TestCase):
    def test_registration_and_exact_comparison_budget(self):
        self.assertEqual(tuple(r.plan()["symbols"]), r.SYMBOLS)
        self.assertEqual(r.COMPARISONS, 934+2*(3*2*4+6))
        self.assertEqual(r.h.month(-8), "2023-05")
        self.assertEqual(r.h.month(-1), "2023-12")

    def test_fast_ranks_expansion_instead_of_price_gain(self):
        m = market()
        jump(m, A, 1, 3)
        jump(m, B, 5, 5)
        self.assertEqual(r.select(m, END), {"fast": A, "slow": B})
        self.assertEqual(r.select({s:v[:END] for s,v in m.items()}, END), r.select(m, END))
        m[B][END] = m[B][END]._replace(close=100000)
        self.assertEqual(r.select(m, END), {"fast": A, "slow": B})

    def test_common_market_jump_has_no_residual(self):
        m = market()
        for s in r.SYMBOLS:
            jump(m, s, 1, 9)
        self.assertEqual(r.select(m, END), {})

    def test_no_duplicate_control_or_single_qualifier(self):
        m = market()
        jump(m, A, 1, 3)
        self.assertEqual(r.select(m, END), {})
        jump(m, B, 1, 3)
        self.assertEqual(r.select(m, END), {})
        jump(m, C, 0, 10)
        self.assertEqual(r.select(m, END), {})

    def test_negative_contribution_and_no_expansion_veto(self):
        for prior, change in [(2, -4), (10, 1), (0, 4)]:
            m = market()
            jump(m, A, 1, 3)
            jump(m, B, prior, change)
            self.assertEqual(r.select(m, END), {})
        m = market()
        jump(m, A, 1, 3)
        jump(m, B, 2, 1)
        m[B][END-2] = m[B][END-2]._replace(close=112)
        self.assertEqual(r.select(m, END), {})

    def test_ties_at_one_end_are_alphabetical(self):
        m = market()
        jump(m, A, 1, 3)
        jump(m, B, 1, 3)
        jump(m, C, 5, 5)
        self.assertEqual(r.select(m, END), {"fast": A, "slow": C})

    def test_invalid_boundaries_roster_and_clock(self):
        m = market()
        for i in (192, END-1, END+6, True):
            with self.assertRaises(ValueError):
                r.select(m, i)
        m[B][END-3] = m[B][END-4]
        with self.assertRaises(ValueError):
            r.select(m, END)
        del m[A]
        with self.assertRaises(ValueError):
            r.select(m, END)

    def test_comparator_cannot_be_promoted_or_rescue_a_failure(self):
        fast = [{"end": 105, "passed": True} for _ in range(4)]
        slow = [{"end": 104, "passed": True} for _ in range(4)]
        self.assertTrue(r.beats_control(fast, slow))
        slow[1]["end"] = 105
        self.assertFalse(r.beats_control(fast, slow))
        slow[1]["end"] = 100
        self.assertFalse(r.beats_control(fast+[{"passed": False}], slow))
        self.assertFalse(r.beats_control([], []))

    def test_input_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"early.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Unregistered"):
                r.earlier(root, "a"*64)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                r.earlier(root, r.EARLY_SHA)

    def test_early_period_is_sealed_against_later_prices(self):
        from decimal import Decimal
        from tests.test_strat01_participation import fixture, rules

        bars = fixture()
        # One month of warm-up followed by a full month and one extra bar.
        end = (r.h.epoch(2)-r.h.epoch(0))//3600
        start = (r.h.epoch(1)-r.h.epoch(0))//3600
        for s in r.SYMBOLS:
            bars[s] = [bars[s][0]._replace(t=r.h.epoch(0)+j*3600) for j in range(end+1)]
        inputs = bars, rules(), dict.fromkeys(r.SYMBOLS, Decimal("1e-8"))
        decisions = {start: {"fast": A, "slow": B}, end: {"fast": B, "slow": A}}
        first = r.replay(inputs, decisions, "fast", (1, 2), True)
        bars[A][end] = bars[A][end]._replace(close=1, open=1)
        self.assertEqual(first, r.replay(inputs, decisions, "fast", (1, 2), True))
        self.assertEqual(len(first), 7)
        self.assertTrue(all(len(a["signals"]) == 1 and a["days"] == 29 for a in first))
        self.assertEqual(first[4]["fills"][0]["ts"], bars[A][start+2].t)
        self.assertEqual(first[5]["rejections"][0]["reason"], "liquidity_cap")
