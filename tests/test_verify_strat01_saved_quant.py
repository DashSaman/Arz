"""Exercise the audit through its public CLI without a 'python' alias on PATH."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SavedQuantTests(unittest.TestCase):
    def test_reconciles_every_original_case_with_active_interpreter(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "receipt.json"
            command = [sys.executable, "scripts/verify_strat01_saved_quant.py", "--output", str(output)]
            result = subprocess.run(command, cwd=ROOT, env={**os.environ, "PATH": folder},
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            report = json.loads(output.read_bytes())
            self.assertEqual(report["failed_checks"], [])
            self.assertEqual(report["original_pinned_sources"], 75)
            self.assertEqual(len(report["original_backtest_results"]), 24)
            for case in report["original_backtest_results"]:
                if case["case"] == "final_holdout":
                    self.assertEqual(case["complete_utc_days"], 33)
                    self.assertIsNotNone(case["complete_day_sharpe"])
                    self.assertIsNone(case["max_reference_and_close_drawdown_pct"])
            self.assertEqual(len(report["stateful_results"]), 18)
            self.assertEqual(report["offline_control_verifier"]["exit_code"], 0)
            self.assertEqual(report["financial_decision"], "NO-GO")
            self.assertEqual(report["new_market_provider_requests"], 0)
            prior = output.read_bytes()
            retry = subprocess.run(command, cwd=ROOT, capture_output=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(output.read_bytes(), prior)
