"""Replay the preserved monitor and research ledgers, with no collector or broker."""
import copy
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import plot_reports as plots

ROOT = Path(__file__).resolve().parents[1]


class VirtualSessionDeskTests(unittest.TestCase):
    def test_requires_matching_frame_count_and_partial_label(self):
        from scripts import strat01_forward_four_hours as audit
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private.html"
            for count, partial in [(2, True), (1, False)]:
                def invalid(*args, frames, **kwargs):
                    frames.append({})
                    return {"observations": count, "incomplete": partial}
                with patch.object(audit, "rotation", invalid), self.assertRaises(ValueError):
                    plots.write_session_desk(Path(tmp), path, through=0)
                self.assertFalse(path.exists())

    def test_session_is_private_inert_and_exclusive(self):
        from scripts import strat01_forward_four_hours as audit
        def prefix(*args, frames, **kwargs):
            frames.append({"test": "</script><img src=x>"})
            return {"observations": 1, "incomplete": True}
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit, "rotation", prefix):
            with self.assertRaises(ValueError):
                plots.write_session_desk(Path(tmp), ROOT / "session.html", through=0)
            path = Path(tmp) / "session.html"
            plots.write_session_desk(Path(tmp), path, "en", through=0)
            page = path.read_text(encoding="utf-8")
            self.assertIn("connect-src 'none'", page)
            self.assertNotIn("</script><img", page)
            self.assertIn("Partial record", page)
            self.assertNotIn("{{DATA}}", page)
            with self.assertRaises(FileExistsError):
                plots.write_session_desk(Path(tmp), path, through=0)


@unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "Existing shadow journal replay requires POSIX")
class DeskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = plots.desk_snapshot(ROOT)

    def test_existing_monitor_is_reused_and_preserved(self):
        old = ROOT / "reports/strat01/2026-11-05-final-blockers/dashboard.html"
        self.assertEqual(self.snapshot["previous"], old.read_text(encoding="utf-8"))
        self.assertEqual(self.snapshot["journal"]["financial_decision"], "NO-GO")
        self.assertEqual(self.snapshot["journal"]["real_capital_authorized_usd"], 0)
        self.assertEqual(self.snapshot["journal"]["live_trading"], "DISABLED")
        self.assertIsNone(self.snapshot["journal"]["pnl_usdc"])

    def test_no_interpolated_bars_and_no_repurposed_backtest(self):
        s = self.snapshot
        starts = [bar[0] for bar in s["bars"]]
        self.assertEqual(len(starts), len(set(starts)))
        self.assertEqual(len(starts), s["coverage"]["distinct_paired_complete_4h_bars"])
        self.assertEqual(starts, sorted(starts))
        self.assertTrue(any(b-a > 14400 for a, b in zip(starts, starts[1:])))
        self.assertGreater(s["coverage"]["expected_4h_slots"], len(starts))
        for t, eth, btc, timely in s["bars"]:
            self.assertEqual(t % 14400, 0)
            for o, h, low, c, volume, lag in (eth, btc):
                self.assertTrue(0 < low <= min(o, c) <= max(o, c) <= h)
                self.assertTrue(volume >= 0 and lag >= 0)
        self.assertLess(max(x["end"] for x in s["accounts"]), min(starts))

    def test_four_hour_envelope_is_not_a_tradable_return(self):
        from decimal import Decimal
        s = self.snapshot
        e, coverage = s["fourHour"], s["coverage"]
        gross = max(Decimal(str(eth[1])) / Decimal(str(eth[2])) for _, eth, _, _ in s["bars"])
        self.assertAlmostEqual(e["gross_multiple"], float(gross))
        for k, modeled in enumerate(e["oracle_account_pct"], 1):
            slip, fee = Decimal(k)/1000, Decimal(k)/2000
            delta = 20 * (gross*(1-slip)*(1-fee)/(1+slip) - 1-fee) - Decimal(k)/50
            self.assertAlmostEqual(modeled, float(delta), places=11)
        self.assertEqual(e["no_capture"] + e["unpaired"], coverage["missing_expected_slots"])
        self.assertEqual(len(s["bars"]) - e["late"], coverage["both_assets_operationally_timely_1h_bars"])
        self.assertEqual(e["reserve"], 10)
        if e["matches_frozen_sample"]:
            self.assertEqual(e["best_start"], 1796472000)
            self.assertAlmostEqual(e["gross_multiple"], 1.150956079516922)
        later = dict(coverage, source_manifest_canonical_filename_and_sha256_list_sha256="0"*64)
        self.assertFalse(plots.four_hour_evidence(ROOT, s["bars"], s["requested"], later)["matches_frozen_sample"])

    def test_every_saved_scenario_reconciles(self):
        accounts = self.snapshot["accounts"]
        self.assertEqual(len(accounts), 24)
        self.assertEqual(len({(r["strategy"],r["case"]) for r in accounts}), 24)
        for r in accounts:
            self.assertEqual(len(r["trades"]), r["closed_cycles"])
            self.assertAlmostEqual(r["curve"][-1] - 100, r["net_account_return_pct"], places=8)
            self.assertEqual(r["end"] - r["start"], 14400 * len(r["curve"]))
            self.assertAlmostEqual(r["cash"] + r["position"], r["curve"][-1])
        by_cost = {x["case"]:x for x in accounts if x["strategy"]=="mean_reversion"}
        self.assertGreater(by_cost["final_holdout"]["net_account_return_pct"], 0)
        self.assertLess(by_cost["holdout_double_cost"]["net_account_return_pct"], 0)
        self.assertEqual(by_cost["holdout_gas_100_rejected"]["trades"], [])
        self.assertIsNone(by_cost["holdout_gas_100_rejected"]["profit_factor"])

    def test_pinned_input_change_fails_closed(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "invalid.csv"
            p.write_bytes(b"ts,equity\n0,100\n")
            with self.assertRaises(ValueError):
                plots.desk_rows(p, hashlib.sha256(b"another snapshot").hexdigest())

    def test_snapshot_cannot_close_embedded_json(self):
        malicious = dict(self.snapshot, previous="</script><script>unexpected()</script>")
        page = plots.desk_html(malicious)
        self.assertNotIn("<script>unexpected()", page)
        self.assertIn(r"\u003c/script>", page)

    def test_no_external_content_or_overwrite(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "desk.html"
            plots.write_desk(self.snapshot, p)
            content = p.read_text(encoding="utf-8")
            self.assertIn("connect-src 'none'", content)
            self.assertNotIn("<script src=", content)
            self.assertNotIn("https://", content)
            self.assertNotIn("{{DATA}}", content)
            with self.assertRaises(FileExistsError):
                plots.write_desk(self.snapshot, p)
            self.assertEqual(content, p.read_text(encoding="utf-8"))

    def test_never_present_promoted_records(self):
        data = copy.deepcopy(self.snapshot)
        data["screen"]["untouched_oos"] = True
        with self.assertRaises(ValueError):
            plots.desk_html(data)
        for key, value in (("live_trading", "ENABLED"), ("pnl_usdc", 0), ("actual_fills", 1),
                           ("hypothetical_fills", 1), ("execution_costs_verified", True),
                           ("real_capital_authorized_usd", 100), ("financial_decision", "GO")):
            data = copy.deepcopy(self.snapshot)
            data["journal"][key] = value
            with self.assertRaises(ValueError):
                plots.desk_html(data)
