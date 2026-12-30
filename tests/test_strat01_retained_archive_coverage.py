"""Offline coverage partitions and immutable historical boundaries."""
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_retained_archive_coverage as coverage


class ArchiveGaps(unittest.TestCase):
    def test_retries_and_history_never_create_first_seen_pairs(self):
        step = 14400
        rows = [step, step, 2 * step, 4 * step]
        out = coverage.gap_inventory(0, rows, [step], [step], (0, 4 * step))
        self.assertEqual(out["repeat_requests"], 1)
        self.assertEqual(out["missing_without_capture"], 2)
        self.assertEqual(out["requested_without_pair"], 2)
        self.assertEqual(out["historical_report_only"], 3)
        self.assertEqual(out["outside_historical_report"], 1)
        self.assertEqual(out["unavailable_for_first_seen"], 4)
        self.assertEqual(out["unavailable_for_one_hour_diagnostic"], 4)
        self.assertEqual([x["slots"] for x in out["gaps"]], [1, 1, 1, 1])

    def test_adjacent_gaps_split_at_exclusive_end_and_change_of_reason(self):
        step = 14400
        r = coverage.gap_inventory(0, [0, step, 2 * step, 3 * step, 5 * step],
                                   [0], [], (0, 2 * step))
        self.assertEqual([x["slots"] for x in r["gaps"]], [1, 2, 1, 1])
        self.assertEqual(r["gaps"][1]["start_utc"], coverage.utc(2 * step))
        self.assertEqual(r["gaps"][-1]["end_exclusive_utc"], coverage.utc(6 * step))
        self.assertEqual(r["unavailable_for_one_hour_diagnostic"], 6)

    def test_only_complete_observed_pairs_can_be_timely(self):
        for requested, complete, timely, window in (
            ([14400], [0], [], (0, 14400)),
            ([14400], [], [14400], (0, 14400)),
            ([1], [], [], (0, 14400)),
            ([0], [], [], (14400, 0)),
            ([0], [], [], (0, 1)),
            ([], [], [], (0, 14400)),
        ):
            with self.subTest(requested=requested, complete=complete, timely=timely, window=window):
                with self.assertRaises(ValueError):
                    coverage.gap_inventory(0, requested, complete, timely, window)

    def test_retained_archive_agrees_with_independent_gap_totals(self):
        old = coverage.summarize(coverage.ROOT)
        result = coverage.summarize(coverage.ROOT, include_gaps=True)
        inventory = result.pop("gap_inventory")
        self.assertEqual(result, old)
        missing = result["missing_expected_slots"]
        self.assertEqual(sum(r["slots"] for r in inventory["gaps"]), missing)
        self.assertEqual(inventory["missing_without_capture"] + inventory["requested_without_pair"], missing)
        self.assertEqual(inventory["historical_report_only"] + inventory["outside_historical_report"], missing)
        self.assertEqual(result["qualified_trading_days"], 0)

    def test_pinned_history_metadata_cannot_be_substituted(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "native_candle_source_audit.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                coverage.history_window(folder)
