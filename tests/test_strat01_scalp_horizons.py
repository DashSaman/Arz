"""Deterministic challenge clocks, accounting and feasibility checks."""
from decimal import Decimal as D
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_scalp_horizons as h


def sample(blocks, jump=False):
    markets = {s:[] for s in h.t.SYMBOLS}
    for series in markets.values():
        for i in range(blocks*240+1):
            price = 10 if not jump or i<3 else 11 if i<5 else 9
            series.append(h.t.Minute(h.START+i*60,price*h.spot.SCALE,1000000*h.spot.SCALE))
    rules = {s:h.t.h.Rule(D(".001"),D(9999),D(".001"),D(5),D(100000),D(".00000001"))
             for s in markets}
    return markets,rules


class HorizonTests(unittest.TestCase):
    def test_cash_limit_even_with_best_possible_prices(self):
        self.assertEqual(h.limit(240),2290)
        self.assertEqual(h.limit(1440),13690)
        for bad in (0,True,-1,24.0,1441):
            with self.assertRaises(ValueError):
                h.limit(bad)
        h.check_sources()

    def test_independent_best_case_action_recursion(self):
        # Alternative states on a fictional grid allowing perfect fills.
        for n in (240,1440):
            cash, invested = 10, None
            for _ in range(n+1):
                cash, invested = max(cash, invested+25 if invested is not None else 0), max(
                    cash-6, invested if invested is not None else 0)
            self.assertEqual(cash,h.limit(n))

    def test_explicit_entry_and_exit_constraints(self):
        market, rules = sample(1)
        rule = rules[h.t.SYMBOLS[0]]
        ledger = h.t.Guarded(1)
        quote = h.t.proxy(10*h.spot.SCALE,1000000*h.spot.SCALE,1)
        ledger.cash = D("6.5")
        self.assertFalse(ledger.execute(quote,rule,"buy")[-1])
        ledger.units = D("2.51")
        self.assertFalse(ledger.execute(quote,rule,"sell")[-1])
        ledger.units = D("2.49")
        self.assertTrue(ledger.execute(quote,rule,"sell")[-1])

    def test_microsecond_clock_and_silent_bar(self):
        row = ["0","10","10","10","10","1","59999999","10","1","1","10","0"]
        self.assertEqual(h.minute(row,0).close,10*h.spot.SCALE)
        row[8]="0"
        with self.assertRaises(ValueError):
            h.minute(row,0)
        for j in (5,7,9,10):
            row[j]="0"
        self.assertIsNone(h.minute(row,0))
        row[6]="59999"
        with self.assertRaises(ValueError):
            h.minute(row,0)

    def test_day_is_six_shared_blocks_and_no_free_tail(self):
        data,rules=sample(7)
        result=h.run(data,rules,1)
        self.assertEqual(result["day"]["scheduled"],1)
        self.assertEqual(result["day"]["tail"],240)
        self.assertEqual(result["day"]["ties"],1)
        self.assertEqual(result["four"]["scheduled"],7)
        self.assertEqual(result["continuous"]["blocks"],7)
        self.assertEqual(result["continuous"]["closed"],0)
        self.assertEqual(result["day"]["windows"][0]["start"],"2026-09-01T00:01:00Z")

    def test_risk_lock_persists_within_day(self):
        data,rules=sample(6,True)
        a=h.run(data,rules,1)
        day=a["day"]["windows"][0]
        self.assertTrue(day["stopped"])
        self.assertEqual(day["closed"],1)
        self.assertEqual(day["end_if_flat"],a["continuous"]["end_if_flat"])
        self.assertEqual([(x["block"],x["step"]) for x in day["events"]],[(0,4),(0,6)])
        self.assertEqual(a["day"]["losses"],1)

    def test_missing_shared_endpoint_invalidates_both_windows(self):
        data,rules=sample(12)
        data[h.t.SYMBOLS[0]][1440]=None
        a=h.run(data,rules,2)
        self.assertEqual(a["continuous"]["blocks"],5)
        self.assertFalse(a["continuous"]["complete"])
        self.assertEqual(a["day"]["available"],0)
        self.assertIsNone(a["day"]["best"])
        self.assertEqual(a["four"]["available"],10)
        self.assertEqual(a["day"]["wins"],0)

    def test_open_and_unavailable_are_not_flat_losses(self):
        a=h.summarize([{"end_if_flat":None,"untraded_minute":["pair"]},
                       {"end_if_flat":None,"closed":1,"stopped":True}],0)
        self.assertEqual((a["open"],a["flat"],a["available"],a["losses"]),(1,0,1,0))
        self.assertIsNone(a["median"])

    def test_empty_first_block_and_disordered_clock(self):
        data,rules=sample(1)
        data[h.t.SYMBOLS[0]][0]=None
        a=h.run(data,rules,1)
        self.assertIsNone(a["continuous"]["end_if_flat"])
        data[h.t.SYMBOLS[1]][3]=data[h.t.SYMBOLS[1]][2]
        with self.assertRaises(ValueError):
            h.run(data,rules,1)

    def test_no_unpinned_data(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                h.load(Path(d))
