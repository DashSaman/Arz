"""Synthetic, independent controls for the four-hour quote decision path."""
from decimal import Decimal as D
import unittest

from scripts import strat01_spot_scalp as s


def pair(value, size="100"):
    p = D(str(value))
    return s.Book(p-D(".001"),p+D(".001"),D(size),D(size))


def tick(first=10, second=10):
    return {"AAAUSDT":pair(first),"BBBUSDT":pair(second)}


def rules():
    return {sym:s.h.Rule(D(".001"),D(10000),D(".001"),D(5),D(900000),D(".00000001"))
            for sym in tick()}


class VirtualChecks(unittest.TestCase):
    def test_declared_plan_and_causal_entry(self):
        self.assertTrue(s.pinned(s.PLAN,s.PLAN_SHA))
        ledger = s.Virtual(1)
        history = []
        for v in (10,10,10,10.05):
            history.append(tick(v))
            receipt = ledger.step(history,rules())
        self.assertEqual(receipt["pending"],"AAAUSDT")
        self.assertEqual(ledger.events,[])
        history.append(tick(10.2))
        ledger.step(history,rules())
        self.assertEqual(ledger.held,"AAAUSDT")
        self.assertEqual(ledger.entered,4)
        self.assertGreaterEqual(ledger.cash,1)
        self.assertEqual(ledger.events[0]["step"],4)
        self.assertEqual(ledger.units,D(".880"))
        self.assertGreater(D(".881")*D("10.201")*D("1.0005")*D("1.001"),9)
        with self.assertRaises(ValueError):
            ledger.step(history,rules())

    def test_costed_exit_is_next_quote_and_risk_halt_persists(self):
        ledger = s.Virtual(1)
        history = []
        for v in (10,10,10,10.1,10.1,9.4,9.3,12,15):
            history.append(tick(v))
            ledger.step(history,rules())
        self.assertTrue(ledger.halted)
        self.assertIsNone(ledger.held)
        self.assertEqual([x["step"] for x in ledger.events],[4,6])
        self.assertLess(ledger.cash, D("9.7"))
        self.assertAlmostEqual(float(10+sum(ledger.pnls)),float(ledger.cash))

    def test_stale_or_invalid_depth_does_not_create_quote(self):
        row = dict(symbol="AAAUSDT",bidPrice="10",askPrice="10.01",bidQty="5",askQty="6")
        self.assertEqual(s.book(row).mid,D("10.005"))
        for bad in [dict(row,bidQty="0"),dict(row,askPrice="9"),dict(row,bidPrice="NaN")]:
            with self.assertRaises(ValueError):
                s.book(bad)
        with self.assertRaises(ValueError):
            s.quotes([row,row],list(tick()))

    def test_no_forced_trade_and_fixed_holding_exit(self):
        for factor in (1,2):
            cash,hold = s.Virtual(factor),s.Virtual(factor)
            history = []
            for _ in range(241):
                history.append(tick())
                cash.step(history,rules())
                hold.step(history,rules(),"BBBUSDT")
            self.assertEqual(cash.cash,10)
            self.assertFalse(cash.events)
            self.assertLess(hold.cash,10)
            self.assertEqual([e["step"] for e in hold.events],[1,240])

    def test_undersized_depth_rejects_and_sale_can_remain_open(self):
        a,b = s.Virtual(1),s.Virtual(1)
        xs,ys = [],[]
        for i in range(241):
            xs.append({**tick(),"AAAUSDT":pair(10,".001" if i==1 else "100")})
            ys.append({**tick(),"AAAUSDT":pair(10,".001" if i==240 else "100")})
            a.step(xs,rules(),"AAAUSDT")
            b.step(ys,rules(),"AAAUSDT")
        self.assertFalse(a.events[0]["filled"])
        self.assertEqual(a.cash,10)
        self.assertIsNone(b.summary()["end_if_flat"])
        self.assertFalse(b.events[-1]["filled"])

    def test_deadline_and_bound_for_two_successive_rotations(self):
        hist = [tick(10,20),tick(20,10),tick(10,20)]
        self.assertEqual(s.hindsight(hist),40)
        a = s.Virtual(1)
        history = []
        for i in range(241):
            history.append(tick(10 if i<231 else 20))
            a.step(history,rules())
        self.assertFalse(a.events)

    def test_time_exit_uses_eight_intervals(self):
        v = s.Virtual(2)
        h = []
        for i in range(13):
            h.append(tick(10 if i<3 else 10.1))
            v.step(h,rules())
        self.assertEqual([x["step"] for x in v.events],[4,12])
        self.assertLess(v.cash,10)
