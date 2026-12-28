"""Offline retained evidence reconciliation and adversarial mutations; not market events."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts import strat01_venue_readiness_matrix as m


class ReadinessMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code_root = Path(__file__).resolve().parents[1]
        # Allow immutable historical report roots; every byte must still match
        # the same PR108 pins and no replacement source is silently accepted.
        cls.root = Path(os.environ.get("ARZ_READINESS_SOURCE_ROOT", cls.code_root)).resolve(strict=True)
        cls.docs = {kind: m.pinned_read(cls.root, kind)[0] for kind in m.PINS}
        cls.result = m.evaluate(cls.root)

    def test_exact_pinned_source_blobs_and_scope(self):
        r = self.result
        self.assertEqual(len(r["artifact_checks"]), 16)
        self.assertFalse(r["artifact_errors"])
        self.assertEqual(r["matrix_state"], "PINNED_NEGATIVE_EVIDENCE_RECONCILED")
        self.assertEqual(r["reviewed_main"], m.REVIEWED_MAIN)
        self.assertTrue(all(x["saved_bytes_match_pin"] for x in r["artifact_checks"]))
        self.assertFalse(r["current_remote_head_checked_by_script"])
        self.assertFalse(r["current_live_source_health_proven"])

    def test_no_authorization_even_when_all_pins_match(self):
        r = self.result
        self.assertEqual(r["financial_decision"], "NO-GO")
        self.assertEqual(r["live_trading"], "DISABLED")
        self.assertFalse(r["profitability_proved"])
        self.assertFalse(r["capital_authorization"])
        self.assertEqual(r["real_capital_authorized_usd"], 0)
        self.assertFalse(r["positive_stage_adapter_implemented"])
        self.assertFalse(r["current_account_eligibility_proven"])

    def test_candidate_rows_recomputed_not_treated_as_trades(self):
        x = self.result["saved_intraday_diagnostics"]
        self.assertEqual(x["all_rows"], 126)
        self.assertEqual(x["counts"]["candidate"], 72)
        self.assertEqual(x["counts"]["benchmark"], 54)
        self.assertEqual(x["counts"]["positive"], 8)
        self.assertEqual(x["counts"]["negative"], 64)
        self.assertEqual(x["counts"]["stress_negative"], 24)
        self.assertEqual(x["counts"]["modeled_at_least_100"], 5)
        self.assertEqual(x["counts"]["all_numeric_diagnostic_pass"], 0)
        self.assertEqual(x["counts"]["evaluated_bounds"], 132)
        self.assertEqual(x["resampling_draws"], 2_640_000)
        self.assertFalse(x["cross_venue_qualification"])
        self.assertFalse(x["raw_inputs_or_independent_trades_recomputed"])
        self.assertEqual({k:v["positive"] for k, v in x["source_groups"].items()},
                         {"NATIVE_BASE_4H": 3, "COINBASE_PRIMARY_SPOT_USD_1H": 0,
                          "BINANCE_LABELLED_MIRROR_4H": 5})
        for v in x["source_groups"].values():
            self.assertEqual(v["candidate"], 24)
            self.assertEqual(v["benchmark"], 18)
            self.assertEqual(v["stress_negative"], 8)

    def gate(self, venue, code):
        return next(x for x in self.result["venue_bound_blockers"][venue] if x["id"] == code)

    def test_historical_native_pairs_do_not_replace_first_seen(self):
        a = self.gate("BASE_DEX_WETH_USDC_CBBTC_USDC", "CONTIGUOUS_PROSPECTIVE_DATA")
        self.assertEqual(a["state"], "KNOWN_BELOW_REQUIREMENT")
        self.assertEqual(a["observation"]["longest_timely"], 5)
        self.assertEqual(a["observation"]["required_timely"], 194)
        self.assertEqual(a["observation"]["historical_indexed_pairs_not_forward"], 1998)

    def test_base_causal_costs_unknown_not_zero(self):
        a = self.gate("BASE_DEX_WETH_USDC_CBBTC_USDC", "NATIVE_EXECUTABLE_ALL_IN_COSTS")
        self.assertEqual(a["observation"]["qualified_causal_roundtrips"], 0)
        self.assertIsNone(a["observation"]["actual_total_execution_cost_usdc"])
        self.assertEqual(a["state"], "KNOWN_MISSING_MEASUREMENT")

    def test_toobit_needs_external_approval_without_personal_region_claim(self):
        a = self.gate("TOOBIT_SPOT_UNAPPROVED", "ACCOUNT_AND_REGION_ELIGIBILITY")
        self.assertEqual(a["state"], "UNVERIFIED_EXTERNAL_REQUIRED")
        self.assertFalse(a["observation"]["account_region_eligibility_verified"])
        self.assertIsNone(a["observation"]["personal_region_claim"])
        self.assertEqual(self.gate("TOOBIT_SPOT_UNAPPROVED", "SPOT_API_APPROVAL")["state"],
                         "UNVERIFIED_EXTERNAL_REQUIRED")

    def test_toobit_documents_and_synthetic_fees_not_execution(self):
        a = self.gate("TOOBIT_SPOT_UNAPPROVED", "VENUE_EXECUTABLE_ALL_IN_COSTS")["observation"]
        self.assertIsNone(a["actual_execution_cost"])
        self.assertIsNone(a["actual_taker_fee"])
        self.assertEqual(a["published_approved_spot_api_taker_rate_fraction"], "1/1000")
        self.assertFalse(a["api_zero_fee_promotion_applies"])
        self.assertTrue(a["synthetic_book_test_only"])
        self.assertEqual(self.gate("TOOBIT_SPOT_UNAPPROVED",
                                  "VENUE_NATIVE_MARKET_OBSERVATIONS")["observation"]["actual_toobit_api_market_records"], 0)

    def test_source_only_shadow_not_paper_and_no_cross_venue_paper_transfer(self):
        a = self.gate("BASE_DEX_WETH_USDC_CBBTC_USDC", "QUALIFIED_PAPER")["observation"]
        self.assertEqual(a["qualified_days_at_snapshot"], 0)
        self.assertEqual(a["required_days"], 90)
        self.assertTrue(a["registered_shadow_is_source_only"])
        b = self.gate("TOOBIT_SPOT_UNAPPROVED", "QUALIFIED_PAPER")["observation"]
        self.assertIsNone(b["qualified_toobit_days_at_snapshot"])
        self.assertFalse(b["source_only_base_shadow_days_transfer"])

    def test_coinbase_single_snapshot_is_diagnostic(self):
        a = self.gate("COINBASE_SPOT_RESEARCH_PROXY_ONLY", "SINGLE_SNAPSHOT_MARKET_HEALTH")
        self.assertEqual(a["state"], "DIAGNOSTIC_ONLY")
        self.assertEqual(a["observation"]["http_200_count"], 4)
        self.assertFalse(a["observation"]["continuous_uptime_verified"])
        self.assertFalse(a["observation"]["actual_fill_verified"])

    def test_missing_all_artifacts_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = m.evaluate(Path(tmp))
        self.assertEqual(len(r["artifact_errors"]), 16)
        self.assertEqual(r["matrix_state"], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(r["venue_bound_blockers"])
        self.assertIsNone(r["saved_intraday_diagnostics"])
        self.assertFalse(r["capital_authorization"])

    def test_equal_length_tamper_rejected_by_sha(self):
        kind = "shadow_status"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / m.PINS[kind][0]
            path.parent.mkdir(parents=True)
            data = (self.root / m.PINS[kind][0]).read_bytes()
            path.write_bytes(data.replace(b'"actual_fills": 0', b'"actual_fills": 1'))
            with self.assertRaisesRegex(ValueError, "SHA256_MISMATCH"):
                m.pinned_read(Path(tmp), kind)

    def test_symlink_final_file_rejected_even_when_bytes_match(self):
        kind = "coinbase"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / m.PINS[kind][0]
            path.parent.mkdir(parents=True)
            path.symlink_to(self.root / m.PINS[kind][0])
            with self.assertRaisesRegex(ValueError, "SYMLINK"):
                m.pinned_read(Path(tmp), kind)

    def test_symlink_parent_rejected_even_when_bytes_match(self):
        kind = "coinbase"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / m.PINS[kind][0]
            alias = Path(tmp) / "research"
            alias.symlink_to(self.root / "research", target_is_directory=True)
            self.assertTrue(path.is_file())
            with self.assertRaisesRegex(ValueError, "SYMLINK"):
                m.pinned_read(Path(tmp), kind)

    def test_duplicate_json_and_nonfinite_and_nonobject_rejected(self):
        for raw in (b'{"x":0,"x":1}', b'{"x":NaN}', b'{"x":1e400}', b'[]'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    m.parse_json(raw)

    def test_missing_explicit_unknown_is_not_null(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            m.fields({}, {"x": None}, "TEST")
        with self.assertRaises(ValueError):
            m.fields({"x": False}, {"x": 0}, "TEST")

    def test_duplicate_saved_candidate_identity_rejected(self):
        x = deepcopy(self.docs["intraday"])
        x["all_rows"].append(x["all_rows"][0])
        with self.assertRaisesRegex(ValueError, "IDENTITY"):
            m.intraday_diagnostics(x)

    def test_proxy_relabel_to_toobit_rejected(self):
        x = deepcopy(self.docs["intraday"])
        x["all_rows"][0]["source"] = "TOOBIT_ETH_USDT"
        with self.assertRaisesRegex(ValueError, "UNREVIEWED_VENUE"):
            m.intraday_diagnostics(x)

    def test_favorable_boolean_does_not_override_metrics(self):
        x = deepcopy(self.docs["intraday"])
        x["all_rows"][0]["all_numeric_diagnostics_pass"] = True
        with self.assertRaisesRegex(ValueError, "GATE_RECONCILIATION"):
            m.intraday_diagnostics(x)

    def test_nan_boolean_or_impossible_drawdown_rejected(self):
        for malformed in (True, float("nan"), 1.01):
            x = deepcopy(self.docs["intraday"])
            x["all_rows"][0]["max_observed_open_close_drawdown"] = malformed
            with self.subTest(drawdown=malformed), self.assertRaises(ValueError):
                m.intraday_diagnostics(x)

    def test_force_promote_shadow_to_90_days_refused(self):
        x = deepcopy(self.docs)
        x["shadow_status"]["paper_qualified_days"] = 90
        with self.assertRaisesRegex(ValueError, "SHADOW_STATUS"):
            m.snapshot_matrix(x)

    def test_synthetic_toobit_approval_false_cannot_be_overridden(self):
        for key in ("account_or_region_eligibility_verified", "actual_api_trading_approval_verified", "network_access_performed"):
            x = deepcopy(self.docs)
            x["toobit_synthetic"][key] = True
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "TOOBIT_SYNTHETIC_SCOPE"):
                m.snapshot_matrix(x)

    def test_live_trading_canonical_override_refused(self):
        x = deepcopy(self.docs)
        x["control"]["safety"]["live_trading"] = "ENABLED"
        with self.assertRaisesRegex(ValueError, "CANONICAL_CONTROL"):
            m.snapshot_matrix(x)

    def test_mismatch_from_other_cost_cohort_refused(self):
        x = deepcopy(self.docs)
        x["retained_cost"]["manifest_sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "DEX_COST_MANIFEST_BINDING"):
            m.snapshot_matrix(x)

    def test_cli_reproducibility_and_existing_output_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.json"
            b = Path(tmp) / "b.json"
            for path in (a, b):
                p = subprocess.run([sys.executable, str(self.code_root / "scripts/strat01_venue_readiness_matrix.py"),
                                    "--root", str(self.root), "--output", str(path)],
                                   capture_output=True, check=False)
                self.assertEqual(p.returncode, 0, p.stderr)
            before = a.read_bytes()
            self.assertEqual(before, b.read_bytes())
            p = subprocess.run([sys.executable, str(self.code_root / "scripts/strat01_venue_readiness_matrix.py"),
                                "--root", str(self.root), "--output", str(a)],
                               capture_output=True, check=False)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(a.read_bytes(), before)

    def test_cli_missing_artifact_exit2_never_approves(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "failure.json"
            p = subprocess.run([sys.executable, str(self.code_root / "scripts/strat01_venue_readiness_matrix.py"),
                                "--root", tmp, "--output", str(out)], capture_output=True, check=False)
            self.assertEqual(p.returncode, 2)
            result = json.loads(out.read_text())
            self.assertEqual(result["financial_decision"], "NO-GO")
            self.assertFalse(result["capital_authorization"])
            self.assertEqual(result["live_trading"], "DISABLED")
            self.assertIsNone(result["venue_bound_blockers"])


if __name__ == "__main__":
    unittest.main()
