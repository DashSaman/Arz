"""Synthetic regressions. None of these fixtures establish market profit."""
import math
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_geometric_robustness as q

BASE = {"ts": "0", "observed_at": "", "equity": "100", "cash": "100",
        "units": "0", "position_value": "0", "halted": "False"}

class GeometryTests(unittest.TestCase):
    def marks(self, n=13):
        return [dict(BASE, ts=str(i*q.BAR_SECONDS)) for i in range(n)]

    def test_calendar_boundaries_exclude_partial_edge(self):
        marks=q.equity_marks(self.marks())
        logs,start,end=q.full_calendar_log_returns(marks)
        self.assertEqual((start,end),(86400,172800))
        self.assertEqual(logs,[0.0])

    def test_mark_gap_rejected(self):
        rows=self.marks(); del rows[4]
        with self.assertRaisesRegex(ValueError,"NONCONTIGUOUS"):
            q.equity_marks(rows)

    def test_duplicate_mark_rejected(self):
        rows=self.marks(); rows.insert(3,rows[2])
        with self.assertRaisesRegex(ValueError,"NONCONTIGUOUS"):
            q.equity_marks(rows)

    def test_no_flat_imputation(self):
        with self.assertRaisesRegex(ValueError,"MISSING_CALENDAR"):
            q.full_calendar_log_returns([(86400,100),(259200,101)])

    def test_halt_or_observed_clock_refused(self):
        for changes in ({"halted":"True"},{"observed_at":"1"}):
            rows=self.marks(); rows[1].update(changes)
            with self.assertRaisesRegex(ValueError,"UNSUPPORTED"):
                q.equity_marks(rows)

    def test_malformed_mark_domains(self):
        for changes in ({"equity":"NaN"},{"equity":"-1"},{"equity":"99"},
                        {"cash":"-1"},{"ts":"2.5"}):
            rows=self.marks(); rows[1].update(changes)
            with self.assertRaises(ValueError):
                q.equity_marks(rows)

    def test_duplicate_csv_header_refused(self):
        with self.assertRaisesRegex(ValueError,"AMBIGUOUS"):
            q.read_csv(b"a,a\n1,2\n")

    def test_bootstrap_short_sample_unknown(self):
        self.assertIsNone(q.lower_block_geometric([0.01]*27))

    def test_constant_returns_bootstrap(self):
        for value in (0.01,-0.01,0.0):
            lower=q.lower_block_geometric([value]*28,reps=1000)
            self.assertAlmostEqual(lower,math.expm1(value),places=12)

    def test_block_bootstrap_determinism(self):
        returns=[-.01,.02,.005,-.02]*8
        self.assertEqual(q.lower_block_geometric(returns,reps=1000,seed=10),
                         q.lower_block_geometric(returns,reps=1000,seed=10))

    def test_duplicate_trade_rejected(self):
        rows=[{"entry_ts":"1","exit_ts":"2","net_pnl":"1"}]*2
        with self.assertRaisesRegex(ValueError,"DUPLICATED"):
            q.closed_trade_pnls(rows)

    def test_mutated_pin_is_rejected(self):
        key=next(iter(q.PINS))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/key;path.parent.mkdir(parents=True)
            path.write_text("changed")
            with self.assertRaisesRegex(ValueError,"IDENTITY_MISMATCH"):
                q._pinned(root,key)

    def test_all_saved_scenarios_stay_no_go(self):
        root=Path(__file__).resolve().parents[1]
        result=q.run(root)
        self.assertEqual(result["calculated_scenarios"],9)
        self.assertEqual(result["numeric_diagnostic_passes"],0)
        self.assertEqual(result["qualified_candidates"],0)
        self.assertEqual(result["capital_authorized_usd"],0)
        self.assertEqual(result["live_trading"],"DISABLED")
        self.assertTrue(all(not r["qualified_for_paper"] for r in result["results"]))

if __name__=="__main__":
    unittest.main()
