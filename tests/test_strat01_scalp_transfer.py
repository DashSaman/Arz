import unittest
from decimal import Decimal as D
from fractions import Fraction

from scripts import strat01_scalp_transfer as t


def rule():
    return t.h.Rule(D(".001"), D(9999), D(".001"), D(5), D(100000), D(".00000001"))


def block(jump=False, last=10):
    data = {}
    for symbol in t.SYMBOLS:
        data[symbol] = [
            t.Minute(i * 60, int((last if i == 240 else 10.1 if jump and i >= 3 else 10) * t.spot.SCALE),
                     1000000 * t.spot.SCALE) for i in range(241)]
    return data


class TransferChecks(unittest.TestCase):
    def test_purchase_can_pass_and_first_sale_fail(self):
        for qty, entry in ((".036", "142.83269"), (".240", "21.25123")):
            q, price = D(qty), D(entry)
            self.assertTrue(t.h.valid_lot(rule(), q, price))
            self.assertFalse(t.can_exit(rule(), q, price, 1))
        self.assertTrue(t.can_exit(rule(), D(".6"), D(10), 2))
        with self.assertRaises(ValueError):
            t.can_exit(rule(), D(".6"), D(10), 0)

    def test_guard_after_lot_rounding(self):
        account = t.Guarded(1)
        market = t.proxy(10*t.spot.SCALE, 200000*t.spot.SCALE, 1)
        from dataclasses import replace
        tight = replace(rule(), notional=D("8.5"))
        self.assertFalse(account.execute(market, tight, "buy")[-1])
        self.assertTrue(account.execute(market, rule(), "buy")[-1])
        self.assertEqual(market.ask, D("10.005"))
        self.assertEqual(market.bid, D("9.995"))
        self.assertFalse(t.proxy(10*t.spot.SCALE, 49999*t.spot.SCALE, 1).liquid())

    def test_price_ceiling_encloses_exact_rotations_and_removes_old_max(self):
        markets = block()
        s = t.SYMBOLS[0]
        markets[s][0] = t.Minute(0, 3*t.spot.SCALE, 100000*t.spot.SCALE)
        for series in markets.values():
            series.append(t.Minute(241*60, 10*t.spot.SCALE, 100000*t.spot.SCALE))
        x = t.rolling(markets)
        self.assertEqual(x["available"], 2)
        self.assertEqual(x["over_target_upper"], 0)
        self.assertGreaterEqual(Fraction(x["max_upper"]), Fraction(100, 3))
        self.assertLess(float(x["max_upper"]), 33.334)
        markets[s][0] = None
        x = t.rolling(markets)
        self.assertEqual(x["available"], 1)
        self.assertEqual(D(x["max_upper"]), 10)

    def test_gap_is_never_an_idle_day(self):
        data = block()
        for series in data.values():
            series.extend(t.Minute(i*60, 10*t.spot.SCALE, 100000*t.spot.SCALE)
                          for i in range(241, 721))
        data[t.SYMBOLS[0]][250] = None
        report = t.simulate(data, {s:rule() for s in t.SYMBOLS}, 1)
        self.assertEqual(report["continuous"]["blocks"], 1)
        self.assertIsNone(report["windows"][1]["end_if_flat"])
        self.assertEqual(report["available"], 2)
        self.assertEqual(report["wins"], 0)

    def test_delay_and_carry_even_through_stop(self):
        rules = {s:rule() for s in t.SYMBOLS}
        data = block(True)
        for series in data.values():
            series[5:] = [t.Minute(i*60, 9*t.spot.SCALE, 100000*t.spot.SCALE)
                          for i in range(5, 241)]
        trial = t.Guarded(1)
        t.play(trial, t.history(data, 0, 1), rules, False)
        self.assertEqual([x["step"] for x in trial.events], [4, 6])
        self.assertTrue(trial.halted)
        cash = trial.cash
        t.play(trial, t.history(block(True), 0, 1), rules, True)
        self.assertEqual(trial.cash, cash)
        self.assertEqual(len(trial.events), 2)

    def test_unsold_inventory_is_carried_and_not_executed_twice(self):
        rules = {s:rule() for s in t.SYMBOLS}
        trial = t.Guarded(1)
        data = block(True)
        for series in data.values():
            series[5:] = [t.Minute(i*60, 4*t.spot.SCALE, 100000*t.spot.SCALE)
                          for i in range(5, 241)]
        t.play(trial, t.history(data, 0, 1), rules, False)
        self.assertIsNone(trial.summary()["end_if_flat"])
        self.assertTrue(trial.halted)
        t.play(trial, t.history(block(), 0, 1), rules, True)
        self.assertIsNone(trial.held)
        self.assertEqual(trial.events[-1]["step"], 1)
        self.assertEqual(len(trial.pnls), 1)
        self.assertTrue(trial.halted)

    def test_untraded_and_malformed_minutes(self):
        row = ["0","10","10","10","10","0","59999","0","0","0","0","0"]
        self.assertIsNone(t.minute(row, 0))
        with self.assertRaises(ValueError):
            t.minute(row, 60)
        row[5] = "1"
        with self.assertRaises(ValueError):
            t.minute(row, 0)
        row[8], row[7] = "1", "10"
        self.assertEqual(t.minute(row, 0).close, 10*t.spot.SCALE)
        row[6] = "60000"
        with self.assertRaises(ValueError):
            t.minute(row, 0)
