"""The offline reader must keep registered and post hoc outcomes separate."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import strat01_btc_ten_review as review


def fixture():
    key = "gradient/reserved"
    case = dict(days=1, end=99.5, total_return=-.005, daily_geometric=-.005, closed=1,
                wins=0, profit_factor=0, drawdown=.005, sharpe=None, fees="0.4",
                adverse="0.1", halt=None, start="2024-11-01", end_exclusive="2024-11-02",
                delay_hours=1, thin=False, factor=1, buy_fee="quote", panels=[],
                regimes={"down": {"days": 1, "return": -.005}},
                corrected_lower={"7": -.005, "30": -.005}, hold_end={"BTCUSDT": 100.5},
                rejections=[], daily_equity=[99.5])
    study = {"models": review.b.NAMES, "decisions": [{"votes": [True] * 6 + [False] * 4}],
             "paths": {key: [case]}}
    extra = {"paths": {key: [{**case, "delay_hours": 2, "rejections": [{}]}]},
             "gross_residual_marks": {key: ["0.125"]}}
    return {"paths": {}}, study, extra


class ReviewTests(unittest.TestCase):
    def test_labels_and_uncredited_residual(self):
        view = review.snapshot(*fixture())
        self.assertEqual(view["votes"], [6])
        registered, later = view["accounts"]
        self.assertEqual((registered["case"], registered["posthoc"], registered["residual"]),
                         (0, False, .125))
        self.assertEqual((later["case"], later["posthoc"], later["residual"]), (4, True, 0))
        self.assertEqual((registered["end"], later["hold"], later["rejected"]), (99.5, 100.5, 1))

    def test_reject_changed_receipt_before_loading_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "final-result.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest mismatch final-result.json"):
                review.reports(root)

    def test_never_export_to_repository(self):
        with self.assertRaisesRegex(ValueError, "private output"):
            review.export(Path("."), review.b.spot.ROOT / "reports")

    def test_verify_diagnostic_before_creating_files_and_refuse_overwrite(self):
        dev, study, extra = fixture()
        digest = hashlib.sha256(review.b.spot.serialize(extra).encode()).hexdigest()
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(review, "reports", return_value=({}, dev, study)), \
                patch.object(review, "diagnostics", return_value=extra):
            root = Path(folder)
            out = root / "review"
            with self.assertRaisesRegex(ValueError, "Diagnostic output mismatch"):
                review.export(root, out)
            self.assertFalse(out.exists())
            with patch.object(review, "REVIEW_SHA", digest):
                review.export(root, out)
                with self.assertRaises(FileExistsError):
                    review.export(root, out)
            with (out / "accounts.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["posthoc"] for row in rows], ["False", "True"])
            self.assertEqual(rows[0]["lower_30"], "-0.005")
            self.assertEqual(rows[1]["down"], "-0.005")
            html = (out / "Arz-BTC-10.html").read_text(encoding="utf-8")
            payload = json.loads(html.split('id="data">')[1].split("</script>")[0])
            self.assertEqual(payload["accounts"][1]["case"], 4)
            self.assertIn("connect-src 'none'", html)
