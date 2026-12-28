"""Regression tests for the pinned, diagnostic-only publication evidence replay."""
import copy
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "strat01_registration_publication_proof.py"
spec = importlib.util.spec_from_file_location("registration_publication_proof", SCRIPT)
proof = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof)


class RegistrationPublicationProofTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = proof.strict_json((ROOT / proof.RECEIPT).read_bytes())
        cls.raw = {p: (ROOT / p).read_bytes() for p in proof.PROTECTED}

    def reject(self, mutate):
        packet = copy.deepcopy(self.packet)
        mutate(packet)
        with self.assertRaises((ValueError, KeyError, TypeError)):
            proof._structural_checks(packet, self.raw)

    def clone_inputs(self, root):
        for p in (proof.RECEIPT, *proof.PROTECTED):
            destination = root / p
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / p, destination)

    def test_pinned_actual_review(self):
        result = proof.verify(ROOT)
        self.assertTrue(result["repository_registration_publication_before_target_verified"])
        self.assertEqual(result["details"]["seconds_publication_before_first_target"], 9079)
        self.assertEqual(result["details"]["exact_chain_commits_with_identical_protected_blobs"], 8)
        self.assertEqual(result["details"]["exact_protected_blob_checks"], 40)
        self.assertEqual(result["details"]["first_post_merge_ci_checkout"]["workflow_run_id"], 52202495717)
        self.assertEqual(result["details"]["first_post_merge_ci_checkout"]["job_id"], 161427313821)

    def test_all_financial_denials_preserved(self):
        r = proof.verify(ROOT)
        for k in ("market_source_authenticity_verified", "independent_market_clock_verified",
                  "source_original_publication_proven", "execution_quote_or_fill_verified",
                  "actual_execution_costs_verified", "positive_stage_adapter_implemented",
                  "capital_authorization"):
            self.assertIs(r[k], False)
        for k in ("qualified_prospective_days_credit", "hypothetical_fills", "actual_fills", "real_capital_authorized_usd"):
            self.assertEqual(r[k], 0)
        self.assertIsNone(r["pnl_usdc"])
        self.assertEqual((r["financial_decision"], r["live_trading"]), ("NO-GO", "DISABLED"))

    def test_late_publication_rejected(self):
        self.reject(lambda x: x["pr_metadata"][0].update(merged_at="2026-12-28T04:00:00Z"))

    def test_wrong_ancestry_rejected(self):
        self.reject(lambda x: x["adjacent_comparisons"][3].update(merge_base_commit_sha="0" * 40))

    def test_unavailable_base_lookup_rejected(self):
        self.reject(lambda x: x["pre_registration_content_lookup"].update(status="403"))

    def test_patch_alteration_rejected(self):
        self.reject(lambda x: x["first_pr_registration_patch"].update(patch=x["first_pr_registration_patch"]["patch"].replace("NO-GO", "GO")))

    def test_capped_adjacent_comparison_rejected(self):
        self.reject(lambda x: x["adjacent_comparisons"][2].update(returned_changed_files_count=1))

    def test_missing_blob_check_rejected(self):
        self.reject(lambda x: x["file_blob_matrix"][7]["files"].pop())

    def test_changed_protected_blob_rejected(self):
        self.reject(lambda x: x["file_blob_matrix"][4]["files"][2].update(git_blob_sha1="0" * 40))

    def test_wrong_checkout_sha_rejected(self):
        self.reject(lambda x: x["post_merge_ci"]["selected_log_lines"].__setitem__(4,
                    "2026-12-28T01:28:52.5030034Z " + "0" * 40))

    def test_late_ci_checkout_rejected(self):
        self.reject(lambda x: x["post_merge_ci"]["selected_log_lines"].__setitem__(4,
                    x["post_merge_ci"]["selected_log_lines"][4].replace("T01:28:52", "T04:28:52")))

    def test_capture_claim_rejected(self):
        self.reject(lambda x: x["first_pr_ci"]["strat01_future_capture_job"].update(conclusion="success"))

    def test_tampered_receipt_refused_even_when_same_json(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            self.clone_inputs(root)
            path = root / proof.RECEIPT
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "unreviewed or modified"):
                proof.verify(root)

    def test_tampered_local_runtime_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            self.clone_inputs(root)
            path = root / proof.RUNTIME[0]
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "protected file drift"):
                proof.verify(root)

    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            self.clone_inputs(root)
            path = root / proof.REGISTRATION
            path.unlink()
            path.symlink_to(ROOT / proof.REGISTRATION)
            with self.assertRaisesRegex(ValueError, "symlink refused"):
                proof.verify(root)

    def test_duplicate_json_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            proof.strict_json(b'{"a":1,"a":1}')

    def test_output_is_exclusive_and_repeatable(self):
        with tempfile.TemporaryDirectory() as d:
            a = pathlib.Path(d) / "a.json"
            b = pathlib.Path(d) / "b.json"
            base = [sys.executable, str(SCRIPT), "--repository-root", str(ROOT), "--output"]
            for output in (a, b):
                subprocess.run(base + [str(output)], capture_output=True, check=True)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with self.assertRaises(subprocess.CalledProcessError):
                subprocess.run(base + [str(a)], capture_output=True, check=True)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_cli_rejected_input_produces_no_report(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            self.clone_inputs(root)
            (root / proof.RECEIPT).write_text("{}")
            output = root / "no-report.json"
            call = subprocess.run([sys.executable, str(SCRIPT), "--repository-root", str(root),
                                   "--output", str(output)], capture_output=True)
            self.assertEqual(call.returncode, 2)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
