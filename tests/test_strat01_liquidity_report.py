"""The offline report must preserve cohort receipts and count sales separately."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import strat01_liquidity_report as report
from tests.test_strat01_liquidity_rotation import fixture, setup_cash


class LiquidityReportTests(unittest.TestCase):
    def test_reject_unsealed_inputs_before_creating_outputs(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "legacy.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Unrecognized ledger"):
                report.export(root, root / "review")
            self.assertFalse((root / "review").exists())

    def test_existing_directory_is_preserved(self):
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "fresh private directory"):
                report.export(Path(folder), Path(folder))

    def test_staged_sale_and_final_exit_count_as_one_cycle(self):
        account = setup_cash(fixture())
        account["corrected_lower"] = {"7": -0.1, "30": -0.2}
        row = report.summary(account)
        self.assertEqual(len(account["fills"]), 3)
        self.assertEqual((row["closed"], row["partial_sales"], row["stages"]), (1, 1, 1))
        self.assertEqual(row["skipped_stages"], 0)
        self.assertEqual((row["lower_7"], row["lower_30"]), (-0.1, -0.2))
        self.assertEqual(row["end"], float(account["cash"]))
