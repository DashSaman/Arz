"""Offline bootstrap equivalence and cost attribution on previously seen data."""
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

from scripts import strat01_geometric_robustness as g

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "reports/strat01/2026-12-28-independent-geometry/diagnostic.json"


class Attribution(unittest.TestCase):
    def inputs(self):
        prefix = ROOT / "reports/backtests/final_holdout_mean_reversion"
        read = lambda suffix: g.read_csv(Path(str(prefix) + suffix + ".csv").read_bytes())
        return read("_equity"), read("_fills")

    def test_reference_cash_excludes_each_cost_once_at_its_own_time(self):
        rows, fills = self.inputs()
        marks, costs = g.reference_marks(rows, fills, b"no_records\n", "mean_reversion")
        self.assertEqual(marks[0][1], 100)
        self.assertTrue(all(costs[k] > 0 for k in ("commission", "gas", "slippage")))
        # Independent check from the stored next-open references, with no synthetic exit.
        cash = 100
        remaining = list(fills)
        for row, (end, equity) in zip(rows, marks, strict=True):
            self.assertEqual(end, int(row["ts"]) + 14400)
            if remaining and remaining[0]["ts"] == row["ts"]:
                f = remaining.pop(0)
                cash += (1 if f["side"] == "sell" else -1) * float(f["units"]) * float(f["reference_price"])
            self.assertAlmostEqual(equity, cash + float(row["position_value"]), places=10)
        self.assertFalse(remaining)
        self.assertAlmostEqual(sum(costs.values()), marks[-1][1] - float(rows[-1]["equity"]), places=10)

    def test_no_event_retiming_or_invented_costs(self):
        rows, fills = self.inputs()
        for key, value in (("signal_ts", "0"), ("bar_ts", "0"), ("ts", "0"), ("observed_at", "1"),
                           ("side", "sell"), ("units", "0"), ("price", "nan"), ("notional", "9"),
                           ("commission", "-1"), ("gas", "0"), ("slippage_cost", "0"),
                           ("order_id", "wrong"), ("reference_price", "3000")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                g.reference_marks(rows, [dict(fills[0], **{key: value}), *fills[1:]], b"no_records\n", "mean_reversion")
        for bad in (fills[::-1], fills + [fills[-1]], fills[1:], fills[:-1]):
            with self.assertRaises(ValueError):
                g.reference_marks(rows, bad, b"no_records\n", "mean_reversion")
        with self.assertRaises(ValueError):
            g.reference_marks(rows, fills, b"event\nfailed_attempt\n", "mean_reversion")

    def test_reject_account_components_changed_even_when_equity_still_sums(self):
        rows, fills = self.inputs()
        for key in ("units", "cash"):
            bad = copy.deepcopy(rows)
            bad[2][key] = str(float(bad[2][key]) + .01)
            bad[2]["equity"] = str(float(bad[2]["cash"]) + float(bad[2]["position_value"]))
            with self.assertRaises(ValueError):
                g.reference_marks(bad, fills, b"no_records\n", "mean_reversion")

    def test_requesting_go_cannot_silently_run_python(self):
        with patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Go"):
                g.run(ROOT, backend="go")

    def test_protocol_and_fill_pins_are_mandatory(self):
        with self.assertRaisesRegex(ValueError, "IDENTITY"):
            g._pinned(ROOT, "reports/backtests/final_holdout_mean_reversion_fills.csv", "0" * 40)
        with patch.object(g, "PROTOCOL_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "PROTOCOL"):
                g.run(ROOT, cost_removal=True)


@unittest.skipUnless(shutil.which("go"), "optional Go compiler unavailable")
class GoParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = g.bootstrap_helper("go")
        cls.exe = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__, None, None, None)

    def test_raw_diagnostic_matches_same_host_and_archived_results(self):
        baseline = SAVED.read_bytes()
        self.assertEqual(hashlib.sha256(baseline).hexdigest(),
                         "530fcb888e1b344a39ce7e537a95a0884ad0161ecea14026e81e6f642f89789c")
        result = g.run(ROOT, backend="go")
        self.assertEqual(json.dumps(result, allow_nan=False), json.dumps(g.run(ROOT), allow_nan=False))
        # Windows and Linux libm can differ in the last bit of log/expm1.
        # Require exact parity for every other field, including all decisions.
        archived = json.loads(baseline)
        for row, expected in zip(result["results"], archived["results"], strict=True):
            for key in ("full_utc_day_geometric_return_pct", "block_bootstrap_familywise_lower_pct"):
                value = expected.pop(key)
                self.assertAlmostEqual(row.pop(key), value, delta=2 * math.ulp(value))
        self.assertEqual(result, archived)

    def test_remainders_cancellation_exact_blocks_extreme_range_and_short_series(self):
        for n in (27, 28, 32, 33, 35, 63, 64, 91, 257):
            for seed in (0, 77):
                values = ([1., 1e-35, -1., 0., -.005, .006, -.0023] * n)[:n]
                kwargs = dict(block=7, reps=1001, seed=seed, alpha=.05 / 18)
                with self.subTest(n=n, seed=seed):
                    self.assertEqual(g.lower_block_geometric(values, **kwargs),
                                     g.lower_block_geometric(values, helper=self.exe, **kwargs))
        for val in (math.inf, math.nan):
            with self.assertRaises(ValueError):
                g.lower_block_geometric([val] * 40, helper=self.exe)

    def test_explicit_reuse_checks_protocol_and_does_not_invoke_compiler(self):
        with patch("shutil.which", return_value=None):
            with g.bootstrap_helper("go", binary=self.exe) as exe:
                self.assertEqual(self.exe, exe)
            with self.assertRaises(ValueError):
                g.run(ROOT, backend="python", binary=self.exe)
        with patch("subprocess.run") as child:
            child.return_value.stdout = b'{"version":1,"totals":[1]}'
            with self.assertRaisesRegex(ValueError, "INVALID_GO"):
                g.lower_block_geometric([.01] * 33, reps=1000, helper=self.exe)

    def test_full_attribution_matches_python_without_promotion(self):
        result = g.run(ROOT, cost_removal=True, backend="go")
        self.assertEqual(result, g.run(ROOT, cost_removal=True))
        self.assertEqual(result["investment_decision"], "NO-GO")
        self.assertEqual(result["qualified_candidates"], 0)
        self.assertEqual(result["genuine_prospective_days"], 0)
        self.assertEqual(result["cost_removal"]["comparisons"], 18)
        rows = result["cost_removal"]["paths"]
        self.assertEqual(len(rows), 9)
        for r, original in zip(rows, result["results"], strict=True):
            self.assertGreater(r["reference_total_pct"], original["saved_full_window_marked_return_pct"])
            self.assertLessEqual(r["net_lower_pct"], original["block_bootstrap_familywise_lower_pct"])
            self.assertFalse(r["executable_costs_verified"])
