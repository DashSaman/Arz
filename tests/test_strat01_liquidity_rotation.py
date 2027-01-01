"""No-network checks for the liquidity cohort and full-account staged exits."""
from decimal import Decimal as D
import unittest

from scripts import strat01_liquidity_rotation as lab
from tests.test_strat01_participation import A, B, I, SCALE, fixture, rules


def setup_cash(m, *, style="staged", factor=1, fee="quote", thin=False, schedule=None, delay=1):
    return lab.simulate(m, rules(), dict.fromkeys(m, D("1e-8")), I, I+72,
                        {I:A} if schedule is None else schedule, style,
                        (fee, factor, delay, thin))


def signal_bars():
    bars = fixture()
    for s, past, latest in ((A, 1, 3), (B, 5, 5)):
        for j in range(I-25, I):
            price = (100+past+(latest if j == I-1 else 0))*SCALE
            bars[s][j] = bars[s][j]._replace(close=price, high=price)
    return bars


class LiquidityRotationTests(unittest.TestCase):
    def test_plan_and_inference_resolution(self):
        self.assertEqual(tuple(lab.plan()["transfer"]), lab.TRANSFER)
        self.assertEqual(lab.COMPARISONS, 994 + 2*2*2*3*7)
        self.assertGreaterEqual(.05*(lab.REPS+1)/lab.COMPARISONS, 2)
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            lab.transfer_inputs(None, "0"*64, lab.plan())

    def test_recurring_exit_liquidity_rank_is_causal(self):
        bars = signal_bars()
        self.assertEqual(lab.select(bars, I), {"fast": A, "liquid": A})
        for k in range(1, 15):
            i = I+12-24*k
            bars[A][i] = bars[A][i]._replace(quote=900000*SCALE)
        self.assertEqual(lab.select(bars, I), {"fast": A, "liquid": B})
        bars[A][I+12] = bars[A][I+12]._replace(quote=10**20)
        self.assertEqual(lab.select({s:x[:I] for s,x in bars.items()}, I), lab.select(bars, I))
        bars[B][I-1] = bars[B][I-1]._replace(quote=600000*SCALE)
        self.assertEqual(lab.select(bars, I)["liquid"], A)

    def test_wrong_roster_duplicate_and_untraded_history_fail(self):
        bars = signal_bars()
        with self.assertRaises(ValueError):
            lab.select(bars, I-1)
        bars[A][I-300] = bars[A][I-301]
        with self.assertRaises(ValueError):
            lab.select(bars, I)
        bars = signal_bars()
        bars[A][I-1] = bars[A][I-1]._replace(quote=0)
        with self.assertRaises(ValueError):
            lab.select(bars, I)
        del bars[A]
        with self.assertRaises(ValueError):
            lab.select(bars, I)

    def test_partial_liquidation_does_not_count_twice_or_allow_overlap(self):
        bars = fixture()
        a = setup_cash(bars, schedule={I:A, I+6:B, I+12:B, I+18:B})
        self.assertEqual([x["trigger"] for x in a["fills"]],
                         ["entry","stage","time","entry","stage","time"])
        self.assertEqual(a["closed"], 2)
        self.assertEqual(a["partial_sales"], 2)
        self.assertEqual([x["eligible"] for x in a["signals"]], [True,False,False,True])
        self.assertEqual([x["ts"]//3600-I for x in a["fills"]], [1,7,13,19,25,31])
        self.assertEqual(D(a["cash"]), D(100)+sum(map(D, a["cycles"])))
        self.assertLess(a["end"], 100)

    def test_actual_exit_changes_which_subsequent_entries_can_execute(self):
        m = fixture()
        for s in m:
            m[s] = [x._replace(quote=30000000*SCALE) for x in m[s]]
        for j in range(I+12, I+19):
            m[A][j] = m[A][j]._replace(quote=11000000*SCALE)
        schedule = {I:A, I+18:B}
        a = setup_cash(m, style="whole", thin=True, schedule=schedule)
        b = setup_cash(m, style="adaptive", thin=True, schedule=schedule)
        self.assertEqual(a["closed"], 1)
        self.assertEqual(b["closed"], 2)
        self.assertEqual(b["partial_sales"], 1)
        self.assertEqual([x["eligible"] for x in a["signals"]], [True,False])
        self.assertEqual([x["eligible"] for x in b["signals"]], [True,True])
        self.assertTrue(all(D(x["gross"]) <= 11 for x in b["fills"][1:3]))

    def test_small_position_never_staged_into_untradable_dust(self):
        rule = rules()[A]
        self.assertEqual(lab.sell_size(rule, D(".09"), D(100), D(20), "staged", True), 0)
        self.assertEqual(lab.sell_size(rule, D(".1"), D(100), D(20), "staged", True), 0)
        self.assertEqual(lab.sell_size(rule, D(".15"), D(100), D(6), "adaptive", False), D(".06"))
        self.assertEqual(lab.sell_size(rule, D(".15"), D(100), D(4), "adaptive", False), 0)

    def test_stressed_base_commission_and_full_account_identity(self):
        a = setup_cash(fixture(), fee="base", factor=2)
        buy, first, last = a["fills"]
        self.assertEqual(buy["fee_asset"], A[:-4])
        self.assertEqual(D(buy["cash"]), D(100)-D(buy["gross"]))
        self.assertEqual(D(buy["units"]), D(buy["fee"])+D(buy["residual"])
                         +D(first["units"])+D(last["units"]))
        self.assertEqual(D(a["cash"]), D(100)+D(a["gross_move"])-D(a["fees"])
                         -D(a["adverse"])-D(a["dust_cost"]))
        self.assertLess(a["end"], setup_cash(fixture(), fee="base")["end"])

    def test_exit_priority_and_permanent_lock_after_stage(self):
        m = fixture()
        m[A][I+8] = m[A][I+8]._replace(low=50*SCALE)
        a = setup_cash(m, schedule={I:A, I+24:B})
        self.assertTrue(a["halt"])
        self.assertEqual([x["trigger"] for x in a["fills"]], ["entry", "stage", "risk"])
        self.assertEqual(a["fills"][-1]["ts"], (I+10)*3600)
        self.assertFalse(a["signals"][-1]["eligible"])

    def test_end_with_inventory_never_forces_a_sale(self):
        a = setup_cash(fixture(), schedule={I+60:A})
        self.assertEqual(a["held"], A)
        self.assertEqual(a["closed"], 0)
        self.assertEqual(a["partial_sales"], 1)
        self.assertFalse(a["passed"])
        self.assertEqual(float(D(a["cash"])+D(a["inventory_mark"])), a["end"])

    def test_hard_limits_and_invalid_execution_cases(self):
        for kw in (dict(factor=0), dict(delay=True), dict(style="other"), dict(thin=1),
                   dict(fee="discount"), dict(schedule={I+1:A})):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                setup_cash(fixture(), **kw)

    def test_control_matches_original_cash_fills_and_signals(self):
        m = fixture()
        a = setup_cash(m, style="whole")
        old = lab.p.simulate(m, rules(), dict.fromkeys(m, D("1e-8")), I, I+72, {I:A}, 1, "quote")
        lab.verify_control(a, old)
        a["cash"] = "500"
        with self.assertRaises(ValueError):
            lab.verify_control(a, old)

    def test_controls_cannot_qualify_a_failed_primary(self):
        paths = {s+"/"+e:[{"passed":True, "end":101} for _ in lab.CASES]
                 for s in lab.SELECTORS for e in lab.EXITS}
        self.assertFalse(lab.screen(paths))
        for a in paths["liquid/staged"]:
            a["end"] = 102
        self.assertTrue(lab.screen(paths))
        paths["liquid/staged"][-1]["passed"] = False
        self.assertFalse(lab.screen(paths))
        paths["liquid/staged"].pop()
        with self.assertRaises(ValueError):
            lab.screen(paths)

    def test_capacity_binds_each_reduction_and_charges_each_actual_fill(self):
        bars = fixture()
        for s in bars:
            bars[s] = [b._replace(quote=30000000*SCALE) for b in bars[s]]
        for j in range(I+6, I+20):
            bars[A][j] = bars[A][j]._replace(quote=7000000*SCALE)
        a = setup_cash(bars, thin=True)
        self.assertEqual(a["partial_sales"], 2)
        self.assertEqual(a["closed"], 1)
        self.assertEqual(a["holding_hours"], [13])
        self.assertEqual(D(a["fees"]), sum(D(x["fee"]) for x in a["fills"]))
        self.assertTrue(all(D(x["gross"]) <= 7 for x in a["fills"][1:]))

    def test_risk_before_stage_cancels_the_scheduled_half(self):
        bars = fixture()
        bars[A][I+3] = bars[A][I+3]._replace(low=10*SCALE)
        a = setup_cash(bars, delay=2)
        self.assertEqual([x["trigger"] for x in a["fills"]], ["entry","risk"])
        self.assertEqual(a["fills"][-1]["ts"], (I+6)*3600)
        self.assertEqual(a["partial_sales"], 0)

    def test_failure_to_sell_does_not_synthesize_proceeds(self):
        bars = fixture()
        bars[A][I] = bars[A][I]._replace(quote=30000000*SCALE)
        a = setup_cash(bars, thin=True, schedule={I:A,I+24:B})
        self.assertEqual(a["closed"], 0)
        self.assertEqual(a["held"], A)
        self.assertEqual(a["open_hours"], 71)
        self.assertEqual(a["cash"], a["fills"][0]["cash"])
        self.assertEqual(a["fees"], a["fills"][0]["fee"])
        self.assertFalse(a["signals"][1]["eligible"])
        self.assertFalse(a["passed"])

    def test_transfer_has_same_selection_semantics_with_real_symbol_names(self):
        bars = dict(zip(lab.TRANSFER, signal_bars().values(), strict=True))
        self.assertEqual(lab.select(bars, I)["fast"], lab.TRANSFER[0])
        a = lab.simulate(bars, dict(zip(lab.TRANSFER, rules().values(), strict=True)),
                         dict.fromkeys(bars, D("1e-8")), I, I+72, {I:lab.TRANSFER[0]},
                         "staged", lab.CASES[0])
        self.assertEqual(a["closed"], 1)
        self.assertEqual(a["fills"][0]["symbol"], lab.TRANSFER[0])

    def test_guarded_retry_does_not_strand_the_observed_fil_remainder(self):
        rule = lab.h.Rule(D(".01"), D("100000"), D(".01"), D(5), D("9000000"), D("1e-8"))
        args = rule, D("1.70"), D("6.089904"), D("5.31566631566")
        self.assertEqual(lab.sell_size(*args, "staged", False), D(".87"))
        self.assertEqual(lab.sell_size(*args, "guarded", False), 0)
        self.assertEqual(lab.sell_size(*args[:3], D(20), "guarded", False), D("1.70"))

    def test_extra_buffer_applies_only_to_partial_orders(self):
        rule = rules()[A]
        self.assertEqual(lab.sell_size(rule, D(".15"), D(100), D(10), "guarded", False), D(".094"))
        self.assertEqual(lab.sell_size(rule, D(".05"), D(100), D(10), "guarded", False), D(".05"))
        account = setup_cash(fixture(), style="guarded")
        self.assertEqual(account["partial_sales"], 1)
        self.assertEqual(account["closed"], 1)
        self.assertEqual(lab.GUARD_COMPARISONS, lab.COMPARISONS+28)
