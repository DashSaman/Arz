"""Adversarial and reference checks for the offline filter and bounded signals."""
import copy
import csv
from decimal import Decimal
import math
from pathlib import Path
import statistics
from types import SimpleNamespace
import unittest

from arz.strategies import PARAMETERS, Strategy


class History(list):
    def __iter__(self):
        raise AssertionError("Signal walked all historical bars")


class SignalTests(unittest.TestCase):
    def test_only_read_the_registered_window(self):
        for name, p in PARAMETERS.items():
            n = p.get("slow") or p.get("window") or p["lookback"] + 1
            for length in (0, n-1, n, 319):
                values = [10 + math.sin(i / 3) for i in range(length)]
                for holding in (True, False):
                    expected = False
                    if length >= n:
                        if name == "trend":
                            expected = statistics.fmean(values[-12:]) > statistics.fmean(values[-48:])
                        elif name == "momentum":
                            expected = values[-1] / values[-13] - 1 > (0 if holding else .02)
                        else:
                            w = values[-24:]
                            z = (w[-1] - statistics.fmean(w)) / statistics.pstdev(w)
                            expected = z < 0 if holding else z <= -1.5
                    bars = History(SimpleNamespace(close=v) for v in values)
                    self.assertIs(Strategy(name).signal(bars, holding), expected)


class ConfirmationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from scripts import strat01_trend_confirmation as screen
        cls.screen = screen
        cls.result = screen.run(Path(__file__).resolve().parents[1])

    def test_strictly_lagged_confirmation_and_dust(self):
        self.assertFalse(self.screen.confirmed({}, 28800, 5))
        self.assertFalse(self.screen.confirmed({0: 4.99, 14400: 100, 28800: 100}, 28800, 5))
        self.assertTrue(self.screen.confirmed({0: 5, 14400: 0}, 28800, 5))

    def test_removing_future_observations_preserves_prior_decisions(self):
        root = Path(__file__).resolve().parents[1] / "reports/backtests"

        def read(stem):
            with (root / f"full_exploratory_{stem}.csv").open(newline="") as stream:
                return list(csv.DictReader(stream))

        rows, trend, fills = map(read, ("mean_reversion_equity", "trend_equity", "mean_reversion_fills"))
        cutoff = next(int(f["ts"]) for f in fills if f["side"] == "sell" and int(f["ts"]) > int(rows[499]["ts"]))
        prefix = [r for r in rows if int(r["ts"]) <= cutoff]
        marks = self.screen.checked_marks(prefix, trend[:len(prefix)])
        old = [f for f in fills if int(f["ts"]) <= cutoff]
        self.assertLess(len(old), len(fills))
        for path in self.result["paths"]:
            if path["window"] != "full_exploratory" or not path["filtered"]:
                continue
            short = self.screen.replay(path["window"], prefix, marks, old, self.screen.Config(),
                                       path["multiplier"], True, 0, False)
            self.assertEqual(short["curve"], path["curve"][:len(prefix)])
            for key in ("attempts", "trades"):
                self.assertEqual(short[key], [row for row in path[key] if row[0] <= cutoff])

    def test_independent_growth_and_cash_reconciliation(self):
        self.assertEqual(len(self.result["paths"]), 8)
        for p in self.result["paths"]:
            values = list(map(lambda x: Decimal(str(x)), p["curve"]))
            midnights = [v for i, v in enumerate(values, 1)
                         if (p["start"]+i*14400) % 86400 == 0]
            growth = (midnights[-1]/midnights[0]) ** (Decimal(1)/(len(midnights)-1))-1
            self.assertAlmostEqual(float(growth)*100, p["daily_pct"], places=10)
            self.assertAlmostEqual(float(values[-1]), p["cash"]+p["position"], places=9)
            self.assertEqual(len(p["trades"]), p["closed_cycles"])
            self.assertEqual(len(p["attempts"]), p["closed_cycles"]+p["vetoes"])
            self.assertFalse(p["passes"])
            self.assertEqual(len(p["splits"]), 4 if p["window"] == "full_exploratory" else 1)
            self.assertAlmostEqual(math.prod(1+x/100 for x in p["splits"])*100, float(values[-1]))
        self.assertEqual(self.result["live_trading"], "DISABLED")
        self.assertEqual(self.result["authorized_usd"], 0)

    def test_ledger_time_gaps_rejected(self):
        rows = [{"ts": str(t), "cash": "100", "equity": "100", "position_value": "0",
                 "units": "0", "observed_at": "", "halted": "False"} for t in (0, 14400)]
        for t in (0, 28800):
            bad = copy.deepcopy(rows)
            bad[1]["ts"] = str(t)
            with self.assertRaises(ValueError):
                self.screen.checked_marks(bad, rows)

    def test_original_and_stressed_holdout_match(self):
        paths = {p["multiplier"]: p for p in self.result["paths"]
                 if p["window"] == "final_holdout" and not p["filtered"]}
        self.assertAlmostEqual(paths[1]["net_account_return_pct"], .14273, places=5)
        self.assertAlmostEqual(paths[2]["net_account_return_pct"], -.17770, places=5)
        self.assertEqual(paths[1]["closed_cycles"], 4)
        self.assertIsNone(paths[2]["bounds_pct"]["30"])

    def test_independent_decimal_round_trips_and_frozen_shadow(self):
        root = Path(__file__).resolve().parents[1] / "reports/backtests"
        for window in ("full_exploratory", "final_holdout"):
            with (root / f"{window}_trend_equity.csv").open(newline="") as stream:
                # Index by observation time, independently of the replay's bar-start key.
                known = {int(row["ts"]) + 14400: Decimal(row["position_value"])
                         for row in csv.DictReader(stream)}
            with (root / f"{window}_mean_reversion_fills.csv").open(newline="") as stream:
                fills = list(csv.DictReader(stream))
            for path in self.result["paths"]:
                if path["window"] != window or not path["filtered"]:
                    continue
                cash = Decimal(100)
                k = Decimal(path["multiplier"])
                fee, slip, gas = k/2000, k/1000, k/100
                closed = 0
                for buy, sell in zip(fills[::2], fills[1::2]):
                    if known.get(int(buy["ts"])-14400, 0) < 5:
                        continue
                    relative = Decimal(sell["reference_price"]) / Decimal(buy["reference_price"])
                    cash += 20 * (relative*(1-slip)*(1-fee)/(1+slip) - (1+fee)) - 2*gas
                    closed += 1
                self.assertEqual(closed, path["closed_cycles"])
                self.assertAlmostEqual(float(cash), path["cash"], places=9)
                self.assertEqual(closed, 7 if window == "full_exploratory" else 3)
                if window == "full_exploratory":
                    self.assertLess(max(list(known.values())[-200:]), 5)
                    self.assertEqual(path["splits"][-1], 0)
                    self.assertLess(path["bounds_pct"]["7"], 0)
                else:
                    self.assertLess(path["net_account_return_pct"], 0)
