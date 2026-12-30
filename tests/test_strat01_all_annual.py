import unittest
from pathlib import Path

from scripts import strat01_all_annual as annual


class PersistenceTest(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.data = annual.rows(root / "reports/strat01/2026-10-31-all-strategies/other/clock_common.csv.gz")

    def test_follow_up_is_separate_and_incomplete_is_unknown(self):
        results = annual.persistence(self.data)
        self.assertEqual(len(results), 44)
        self.assertEqual(sum(r["positive"] for r in results), 24)
        self.assertEqual(sum(r["2026-01-01"]["positive"] for r in results), 0)
        survivors = [r for r in results if r["positive_without_top3"]]
        self.assertEqual(len(survivors), 1)
        row = survivors[0]
        self.assertEqual((row["market"], row["minutes"], row["variant"]), ("cbBTC", "360", "ATR_vol_bar_clock"))
        self.assertFalse(row["2026-01-01"]["positive"])
        self.assertIsNone(row["2026-07-01"])

    def test_ambiguous_cost_record_rejected(self):
        row = next(r for r in self.data if r["start"] == "2025-01-01" and r["end"] == "2026-01-01"
                   and r["status"] == "RUN_VERIFIED" and r["cost"] == "stress")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            annual.persistence(self.data + [row])

    def test_missing_cost_cannot_be_replaced_by_a_shorter_period(self):
        data = [r for r in self.data if not (r["start"] == "2026-04-01" and r["end"] == "2026-06-01"
                                            and r["cost"] == "double_mid")]
        self.assertTrue(all(r["2026-04-01"] is None for r in annual.persistence(data)))

    def test_invalid_or_mismatched_cases_fail_closed(self):
        row = next(r for r in self.data if r["start"] == "2025-01-01" and r["end"] == "2026-01-01"
                   and r["status"] == "RUN_VERIFIED" and r["cost"] == "stress")
        for field, value in (("relative", "0"), ("source_sha256", "different"), ("net_usd", "nan")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                annual.persistence([dict(r, **{field: value}) if r is row else r for r in self.data])
