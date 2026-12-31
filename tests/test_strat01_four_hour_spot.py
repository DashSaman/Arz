"""Counterexamples and independent accounting for the frozen spot challenge."""
import itertools
from decimal import Decimal
import tempfile
from pathlib import Path
import unittest

from scripts import strat01_four_hour_spot as s


def bars(prices):
    return [s.Bar(i*60, p, p+1, p-1, p) for i, p in enumerate(prices)]


class MinuteTests(unittest.TestCase):
    def test_pins_available_offline(self):
        for path, digest in ((s.PLAN, s.PLAN_SHA), (s.INPUTS, s.INPUTS_SHA), (s.SWITCH_PLAN,s.SWITCH_SHA),
                             (s.ATTRIBUTION, s.ATTRIBUTION_SHA),
                             (s.FINE_PLAN, s.FINE_PLAN_SHA), (s.FINE_INPUTS, s.FINE_INPUTS_SHA)):
            self.assertTrue(s.pinned(path, digest))

    def row(self, i, scale=1000):
        return [i*60*scale,"10","12","9","11","1",(i+1)*60*scale-1,"11",2,"0","0","0"]

    def test_microseconds_milliseconds_and_open_tail(self):
        for scale in (1000, 1000000):
            rows = [self.row(i, scale) for i in range(3)]
            result = s.normalize(rows, scale, 121)
            self.assertEqual([x.t for x in result], [0,60])
            self.assertEqual(result[-1].close, 11*10**8)
            self.assertEqual(len(s.normalize(rows,scale,180)),3)
            with self.assertRaises(ValueError):
                s.normalize(rows, scale, 59)

    def test_no_interpolation_or_bad_values(self):
        for key, value in ((0,0),(0,60001),(6,120000),(1,"NaN"),(2,"9"),(3,"11"),(4,"0"),
                           (5,"0"),(8,0),(8,True),(5,"0.000000001")):
            row=self.row(1)
            row[key]=value
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                s.normalize([self.row(0),row],1000,180)
        for times in ((0,2),(1,0),(0,0)):
            with self.assertRaises(ValueError):
                s.normalize([self.row(i) for i in times],1000,180)

    def test_receipt_pin_and_exclusive_output(self):
        with tempfile.TemporaryDirectory() as work:
            p=Path(work)/"untrusted"
            p.write_bytes(b"test")
            with self.assertRaises(ValueError):
                s.pinned(p,"0"*64)
            with self.assertRaises(FileExistsError):
                s.write(p,{"bad":True})
            self.assertEqual(p.read_bytes(),b"test")


class AttributionTests(unittest.TestCase):
    def test_equivalent_round_trip_cost_and_no_feasible_break_even(self):
        self.assertIsNone(s.break_even_bps(1, 0))
        self.assertIsNone(s.break_even_bps(.9999, 1))
        self.assertEqual(s.break_even_bps(1, 8), 0)
        # A three-cycle path built from the same 2 bps wedge per leg.
        self.assertAlmostEqual(s.break_even_bps((10002/9998)**3, 3), 2)
        for gross, cycles in [(1.2,0), (0,1), (float("nan"),1), (1,-1), (1,True), (True,1)]:
            with self.subTest(gross=gross, cycles=cycles), self.assertRaises(ValueError):
                s.break_even_bps(gross, cycles)

    def test_cost_legs_match_independent_decimal_units(self):
        result = s.balances(120/100 * 85/110, 2)
        for key, fee, slip in [("gross",0,0), ("fee_only",10,0), ("price_only",0,5),
                               ("both",10,5), ("double",20,10)]:
            cash = Decimal(10)
            for entry, exit_price in [(100,120), (110,85)]:
                units = cash / entry / (1 + Decimal(slip)/10000) / (1 + Decimal(fee)/10000)
                cash = units * exit_price * (1 - Decimal(slip)/10000) * (1 - Decimal(fee)/10000)
            self.assertAlmostEqual(result[key], float(cash), places=12)

    def test_disjoint_counts_do_not_chain_and_no_trade_is_not_a_win(self):
        seq = bars([100]*481)
        report = s.attribute_sample(seq, s.measure(seq))
        self.assertEqual(report["rolling"]["count"], 242)
        self.assertEqual(report["disjoint"]["count"], 2)
        self.assertEqual(report["rolling"]["cash_wins"]["gross"], 0)
        self.assertEqual(report["disjoint"]["cash_and_hold_wins"]["both"], 0)
        self.assertIsNone(report["continuous"]["break_even_bps"])
        self.assertEqual(report["last"]["cycles"], 0)

    def test_gross_win_lost_to_friction_and_changed_parent_rejected(self):
        seq = bars([10000]*19 + list(range(10001,10020)) + [10020]*202)
        baseline = s.measure(seq)
        report = s.attribute_sample(seq, baseline)
        self.assertEqual(report["rolling"]["cash_wins"],
                         {"gross":1, "price_only":1, "fee_only":0, "both":0, "double":0})
        self.assertEqual(report["rolling"]["cash_and_hold_wins"]["gross"], 0)
        for key in ["sma_1x", "sma_2x"]:
            for section in (baseline["continuous"], baseline["outcomes"][key]):
                field = key if section is baseline["continuous"] else "last_end"
                section[field] += .001
                with self.assertRaises(ValueError):
                    s.attribute_sample(seq, baseline)
                section[field] -= .001
        with self.assertRaises(ValueError):
            s.attribute_sample(seq[:100]+seq[101:]+seq[-1:], baseline)

    def test_fail_closed_on_different_population_or_unpinned_result(self):
        seq = bars([100]*240)
        baseline = s.measure(seq)
        for key in ("rolling_windows", "disjoint_windows", "last_sma_cycles"):
            with self.subTest(field=key), self.assertRaises(ValueError):
                s.attribute_sample(seq, {**baseline, key: baseline[key]+1})
        baseline["outcomes"]["sma_2x"]["above_start"] += 1
        with self.assertRaisesRegex(ValueError, "Win count"):
            s.attribute_sample(seq, baseline)
        with tempfile.TemporaryDirectory() as work:
            (Path(work)/"spot-replay.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                s.attribution(Path(work))

    def test_all_prefix_decisions_survive_changed_future(self):
        seq = bars([100 + (17*i) % 31 for i in range(260)])
        for cut in range(20, len(seq)):
            changed = seq[:cut] + [b._replace(close=99999, high=99999) for b in seq[cut:]]
            self.assertEqual(s.decisions(changed)[:cut-19], s.decisions(seq[:cut]))


class ChallengeTests(unittest.TestCase):
    def test_one_shared_budget_can_rotate_but_cannot_double_spend(self):
        fixed=lambda seq:[s.Bar(i*60,p,p,p,p) for i,p in enumerate(seq)]
        left, right = fixed([10,20,10]), fixed([20,10,20])
        self.assertAlmostEqual(s.switched_ceiling(list(zip(left,right)),2),40)
        flat=fixed([10]*240)
        self.assertAlmostEqual(s.shared_windows(flat,flat,{})["upper_360_inconclusive_if_above_target"]["best_end"],10)
        with self.assertRaises(ValueError):
            s.shared_windows(flat,flat[1:]+flat[:1],{})

    def test_switch_bound_dominates_exhaustive_trade_orders(self):
        a,b = bars([80,70,100]),bars([35,55,50])
        best=10
        for order in itertools.combinations_with_replacement(range(3),4):
            i,j,q,r=order
            for first,second in itertools.product((a,b),repeat=2):
                best=max(best,10*first[j].high/first[i].low*second[r].high/second[q].low)
        self.assertGreaterEqual(s.switched_ceiling(list(zip(a,b)),2),best)

    def test_tied_aggregate_trade_times_use_consecutive_trade_ids(self):
        x=s.SCALE
        parent=s.Bar(10,10*x,10*x,9*x,9*x,5*x,3)
        first={"T":10091,"a":17,"f":10,"l":11,"p":"10","q":"3"}
        last={"T":10091,"a":18,"f":12,"l":12,"p":"9","q":"2"}
        rows=s.trade_sequence(parent,[first,last,dict(last,T=11000)])
        self.assertEqual(len(rows),2)
        self.assertEqual([r.trades for r in rows],[2,1])
        for change in ({"q":"1"},{"a":19},{"f":13,"l":13},{"p":"8"},{"T":10090},{"T":11000}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                s.trade_sequence(parent,[first,dict(last,**change)])
        with self.assertRaises(ValueError):
            s.trade_sequence(parent,[first,last,last])

    def test_refinement_never_creates_additional_gains(self):
        parent=s.Bar(0,100,102,100,102,2,2)
        parts={0:[s.Bar(0,100,100,100,100,1,1),s.Bar(1,102,102,102,102,1,1)]}
        s.reconcile(parent,parts[0])
        original=10*s.ceiling([parent])[1]
        self.assertGreater(original,1000)
        self.assertAlmostEqual(s.tighten([parent],parts,original),10.2,places=9)
        with self.assertRaises(ValueError):
            s.reconcile(parent,parts[0][::-1])
        self.assertEqual(s.tighten([parent],{},original),original)
        with self.assertRaises(ValueError):
            s.ceiling([parent],-1)

    def test_hindsight_including_repeated_extremes_cannot_beat_bound(self):
        seq=bars([20,13,22,17])
        for k in (1,2,3):
            # Enumerate every ordering with repeats including within-minute cycles.
            best=Decimal(1)
            for n in range(1,k+1):
                for events in itertools.combinations_with_replacement(range(len(seq)),2*n):
                    cash=Decimal(1)
                    for a,b in zip(events[::2],events[1::2]):
                        cash*=Decimal(seq[b].high)/Decimal(seq[a].low)
                    best=max(best,cash)
            single,upper=s.ceiling(seq,k)
            self.assertGreaterEqual(upper,float(best))
            self.assertAlmostEqual(single,23/12)
        self.assertAlmostEqual(s.ceiling([s.Bar(0,10,12,10,11)],3)[1],1.2**3)

    def test_next_plus_one_open_exit_and_fees(self):
        seq=bars([100]*19+[110,115]+[120]*219)
        rules=s.decisions(seq)
        self.assertEqual(rules[0],(21,True))
        self.assertEqual(next(row for row in rules if not row[1]),(42,False))
        gross,n=s.replay(seq,rules,0,len(seq))
        self.assertEqual(n,1)
        self.assertAlmostEqual(gross,1)
        for k in (1,2):
            fee=Decimal(k)/1000
            slip=Decimal(k)/2000
            expected=Decimal(10)/(1+slip)/(1+fee)*(1-slip)*(1-fee)
            self.assertAlmostEqual(s.net(gross,n,k), float(expected),places=12)

    def test_no_entry_on_terminal_open_and_no_leakage(self):
        prefix=bars([100]*237+[111,115,119])
        self.assertEqual(s.replay(prefix,s.decisions(prefix),0,240),(1.,0))
        seq=bars([100]*19+list(range(101,350)))
        r=s.decisions(seq)
        self.assertEqual(s.replay(seq,r,0,240),s.replay(seq[:240],s.decisions(seq[:240]),0,240))
        self.assertEqual(s.replay(seq,r,0,240),(seq[239].close/seq[21].open,1))
        self.assertEqual(s.replay(seq,r,10,250),(seq[249].close/seq[31].open,1))

    def test_reset_challenges_not_chained_as_continuous(self):
        seq=bars([100]*480)
        r=s.measure(seq)
        self.assertEqual(r["rolling_windows"],241)
        self.assertEqual(r["disjoint_windows"],2)
        self.assertEqual(r["outcomes"]["sma_1x"]["best_end"],10)
        self.assertLess(r["outcomes"]["hold_1x"]["best_end"],10)
        self.assertEqual(r["continuous"]["sma_2x"],10)
        self.assertEqual(r["outcomes"]["sma_1x"]["above_target"],0)
        with self.assertRaises(ValueError):
            s.measure(seq[:239])
        with self.assertRaises(ValueError):
            s.measure(seq[:250]+seq[251:])
