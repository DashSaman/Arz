"""The arena must preserve the frozen ledger, including unavailable windows."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import hashlib
from unittest.mock import patch

from scripts import plot_reports as plots


def filled(side, block, step, gross):
    return dict(side=side, symbol="ADAUSDT", block=block, step=step,
                units="8", gross=gross, fee_if_filled="0.01", filled=True)


def trial():
    return dict(start="2026-09-01T00:01:00Z", closed=1, stopped=False,
                events=[filled("buy", 0, 239, "8"),
                        dict(filled("sell", 0, 240, "8"), filled=False),
                        filled("sell", 1, 1, "8.2")],
                pnl=["0.18"], end_if_flat="10.18", cash="10.18", drawdown="0.01")


class ArenaTests(unittest.TestCase):
    def test_gap_remains_unavailable(self):
        row = dict(start="2026-09-01T00:01:00Z", untraded_minute=["XLMUSDT"], end_if_flat=None)
        self.assertEqual(plots.arena_window(row, 240), dict(start=row["start"], missing=["XLM"]))

    def test_utc_boundary_rejection_and_net_cash(self):
        row = plots.arena_window(trial(), 1440)
        self.assertEqual(row["events"], [
            [239, "ADA", "buy", "8", "8", "0.01", None, "1.99"],
            [240, "ADA", "sell", None, None, None, None, "1.99"],
            [241, "ADA", "sell", "8", "8.2", "0.01", "0.18", "10.18"]])
        self.assertEqual(row["fees"], "0.02")

    def test_inconsistent_close_time_or_cash_fails(self):
        for change in ({"step": 0}, {"symbol": "DOGEUSDT"}, {"units": "7"}, {"gross": "8.21"}):
            row = trial()
            row["events"][-1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                plots.arena_window(row, 1440)
        with self.assertRaises(ValueError):
            plots.arena_window(trial(), 240)
        with self.assertRaises(ValueError):
            plots.arena_window(dict(trial(), end_if_flat=None), 1440)

    def test_untrusted_report_never_creates_output(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "study.json").write_bytes(b"{}")
            out = folder / "arena.html"
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                plots.write_arena(folder, out)
            self.assertFalse(out.exists())

    def test_private_inert_exclusive_export(self):
        with TemporaryDirectory() as tmp, patch.object(plots, "arena_snapshot", return_value={"x": "</script><img>"}):
            folder = Path(tmp)
            out = folder / "arena.html"
            for bad, lang in ((Path(__file__), "fa"), (out, "de")):
                with self.assertRaises(ValueError):
                    plots.write_arena(folder, bad, lang)
            plots.write_arena(folder, out, "en")
            page = out.read_text(encoding="utf-8")
            self.assertIn("connect-src 'none'", page)
            self.assertNotIn("</script><img>", page)
            self.assertNotIn("{{", page)
            with self.assertRaises(FileExistsError):
                plots.write_arena(folder, out)

    def test_auxiliary_bounds_are_optional_but_cannot_be_partial_or_changed(self):
        sample = b'{"id":"fixture","results":[]}'
        with TemporaryDirectory() as tmp, patch.object(plots, "ARENA_SHA", hashlib.sha256(sample).hexdigest()):
            folder = Path(tmp)
            (folder / "study.json").write_bytes(sample)
            self.assertNotIn("bounds", plots.arena_snapshot(folder))
            (folder / "single-2026.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Invalid source"):
                plots.arena_snapshot(folder)
            (folder / "single-2023.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                plots.arena_snapshot(folder)
