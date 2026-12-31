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


class ChallengeTests(unittest.TestCase):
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
