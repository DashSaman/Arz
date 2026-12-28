"""Synthetic logic tests only: engineered price fixtures are not profitability evidence."""
import csv
import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path

from scripts import strat01_historical_compounding as h


class FrozenHistoricalCompoundingTests(unittest.TestCase):
    def setUp(self):
        self.first = h.midnight("2021-01-01")
        self.end = self.first + 4 * h.DAY
        self.cost = h.Cost(0.0015, 0.01)

    def series(self, mode="flat"):
        """Warmup and scoring history engineered solely to test invariants."""
        begin = self.first - h.WARMUP * h.STEP
        data = {a: {} for a in h.ASSETS}
        for i, t in enumerate(range(begin, self.end, h.STEP)):
            for a in h.ASSETS:
                p = (100.0 if mode == "flat" else 100.0 * 1.005 ** i) if a == "WETH" else 200.0
                data[a][t] = h.Bar(t, p, p, p, p)
        return data

    def execute(self, data, strategy="trend_12_48", cost=None):
        return h.replay(data, self.first, self.end, strategy, cost or self.cost, bootstrap_reps=100, ledger=True)

    def test_exact_frozen_family_cardinality(self):
        self.assertEqual(h.WINDOW_COUNT, 15)
        self.assertEqual(h.MULTIPLICITY, 180)

    def test_flat_cash_mark_calendar_geometric_and_pf_null(self):
        r = self.execute(self.series())
        self.assertEqual(r["daily_exit_cost_adjusted_account_marks_usd"], [100.] * 5)
        self.assertEqual(r["geometric_daily_net_return"], 0.)
        self.assertEqual(r["max_observed_open_close_drawdown"], 0.)
        self.assertIsNone(r["closed_cycle_profit_factor"])
        self.assertEqual(r["closed_position_cycles"], 0)

    def test_open_holding_no_fictitious_close_at_terminal(self):
        r = self.execute(self.series("rising"))
        self.assertEqual(r["buy_count"], 1)
        self.assertEqual(r["sell_count"], 0)
        self.assertEqual(r["closed_position_cycles"], 0)
        self.assertEqual(r["ending_open_asset"], "WETH")
        self.assertIsNone(r["closed_cycle_profit_factor"])
        self.assertLessEqual(r["fill_ledger"][0]["debit_usd"], 25.)
        self.assertGreaterEqual(r["ending_cash_usd"], 10.)
        self.assertTrue(math.isclose((1+r["geometric_daily_net_return"]) ** r["days"],
                                     r["final_exit_cost_adjusted_account_usd"]/100))

    def test_no_lookahead_next_open_and_prior_close(self):
        data = self.series("rising")
        original = self.execute(data)
        t = self.first + 2 * h.DAY
        for a in h.ASSETS:
            for later in range(t, self.end, h.STEP):
                # Dramatically perturb both assets strictly later than inspected fill.
                data[a][later] = h.Bar(later, 5., 5., 5., 5.)
        modified = self.execute(data)
        before = h.utc(t)
        self.assertEqual([x for x in original["fill_ledger"] if x["ts"] < before],
                         [x for x in modified["fill_ledger"] if x["ts"] < before])
        fill = original["fill_ledger"][0]
        self.assertEqual(fill["ts"], h.utc(self.first))
        self.assertEqual(fill["signal_closed_at"], fill["ts"])
        self.assertEqual(fill["price_proxy"], data["WETH"][self.first].open)

    def test_gap_stop_no_same_open_instant_exit_and_no_reentry(self):
        data = self.series("rising")
        crash = self.first + h.STEP
        for t in range(crash, self.end, h.STEP):
            p = 1. if t == crash else 1000.
            data["WETH"][t] = h.Bar(t, p, p, p, p)
        r = self.execute(data)
        self.assertTrue(r["drawdown_stop_triggered"])
        self.assertGreater(r["max_observed_open_close_drawdown"], 0.1)
        self.assertEqual(r["buy_count"], 1)
        self.assertEqual(r["sell_count"], 1)
        self.assertEqual(r["fill_ledger"][1]["ts"], h.utc(crash+h.STEP))
        self.assertIsNone(r["ending_open_asset"])

    def test_no_synthetic_same_open_two_fills_rotation(self):
        data = self.series("rising")
        t0 = self.first + h.STEP
        for t in range(t0, self.end, h.STEP):
            data["cbBTC"][t] = h.Bar(t, 1000., 1000., 1000., 1000.)
        r = self.execute(data, "rotation_12_positive")
        ts = [x["ts"] for x in r["fill_ledger"]]
        self.assertEqual(len(ts), len(set(ts)))
        self.assertGreaterEqual(r["sell_count"], 1)

    def test_cost_applied_on_buy_and_terminal_mark_stress_worse_for_same_fixture(self):
        data = self.series("rising")
        mid = self.execute(data)
        stress = self.execute(data, cost=h.Cost(0.003, 0.05))
        self.assertGreater(stress["modeled_paid_costs_usd"], mid["modeled_paid_costs_usd"])
        self.assertLess(stress["final_exit_cost_adjusted_account_usd"],
                        mid["final_exit_cost_adjusted_account_usd"])

    def test_gaps_and_warmup_refuse_replay(self):
        data = self.series()
        del data["WETH"][self.first - h.WARMUP*h.STEP]
        self.assertFalse(h.eligible(data, self.first, self.end))
        with self.assertRaises(ValueError):
            self.execute(data)

    def test_timestamp_longest_segment_not_price_selected(self):
        data = self.series()
        chosen = h.windows(data)[-1]
        altered = self.series("rising")
        self.assertEqual(chosen, h.windows(altered)[-1])
        self.assertEqual(chosen["start"], self.first)
        self.assertEqual(chosen["end"], self.end)

    def test_daily_bootstrap_zero_paths_and_short_guard(self):
        self.assertEqual(h.block_lower([0.0]*28, 100), (0.0, 0.0))
        self.assertEqual(h.block_lower([0.0]*27, 100), (None, None))
        lower, adjusted = h.block_lower([0.01]*28, 100)
        self.assertTrue(math.isclose(lower, math.expm1(0.01)))
        self.assertLessEqual(adjusted, lower)

    def test_manifest_hash_duplicate_nonfinite_bad_ohlc_and_order_rejected(self):
        data = self.series()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"input.csv"
            m = Path(d)/"manifest.json"
            def write(data):
                with p.open("w", newline="") as file:
                    w=csv.writer(file)
                    w.writerow(["asset","ts","open","high","low","close"])
                    for a in h.ASSETS:
                        for t, b in data[a].items():
                            w.writerow([a,t,b.open,b.high,b.low,b.close])
                manifest = {
                    "schema_version": 1,
                    "dataset_class": "SYNTHETIC_TEST",
                    "csv_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    "source": "synthetic fixture only",
                    "provenance_note": "not market evidence",
                    "markets": {"WETH": "fixtureA", "cbBTC": "fixtureB"},
                    "last_complete_end_utc": h.utc(self.end),
                }
                m.write_text(json.dumps(manifest))
                return manifest
            valid = write(data)
            parsed, _, _ = h.load_dataset(p,m)
            self.assertEqual(parsed, data)
            p.write_text(p.read_text()+"\n")
            with self.assertRaises(ValueError):
                h.load_dataset(p,m)
            write(data)
            txt = m.read_text()
            m.write_text(txt.replace('"schema_version": 1','"schema_version": 1, "schema_version": 1'))
            with self.assertRaises(ValueError):
                h.load_dataset(p,m)
            t = self.first
            for b in (h.Bar(t, math.nan, 100.,100.,100.), h.Bar(t,100.,90.,80.,100.)):
                data["WETH"][t] = b
                write(data)
                with self.assertRaises(ValueError):
                    h.load_dataset(p,m)
            data = self.series()
            t = min(data["WETH"])
            b = data["WETH"].pop(t)
            data["WETH"][t]=b  # late repeated ordering position
            write(data)
            with self.assertRaises(ValueError):
                h.load_dataset(p,m)

    def test_geometric_not_arithmetic_mean(self):
        # +100%, -50% exactly gives zero whole-account geometric growth.
        self.assertEqual(h.geometric(100.,100.,2),0.)
        self.assertNotEqual((1.0-0.5)/2, h.geometric(100.,100.,2))


if __name__ == "__main__":
    unittest.main()
