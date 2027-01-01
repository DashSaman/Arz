"""Receipt integrity checks run on local synthetic examples only."""
from decimal import Decimal as D
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch
import json

from scripts import strat01_forward_four_hours as f
from scripts import strat01_spot_scalp as s


class ReceiptTests(unittest.TestCase):
    def test_terminal_writer_preserves_the_original_and_never_promotes_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ("rotation", "endpoint"):
                target = Path(tmp) / (mode + ".json")
                args = ["--mode", mode, "--private-inputs", tmp, "--terminal-sha256", "a"*64,
                        "--out", str(target)]
                with patch.object(f, mode, return_value={"id":mode, "actual_pnl":12}):
                    f.main(args)
                    result = json.loads(target.read_bytes())
                    self.assertIsNone(result["actual_pnl"])
                    self.assertEqual(result["live_trading"], "DISABLED")
                    self.assertEqual(result["id"], mode)
                    with self.assertRaises(FileExistsError):
                        f.main(args)

    def test_command_refuses_outputs_in_git_before_reading_private_data(self):
        for mode in ("endpoint", "rotation"):
            result = subprocess.run(
                [sys.executable, "-m", "scripts.strat01_forward_four_hours", "--mode", mode,
                 "--private-inputs", "unused", "--terminal-sha256", "0"*64,
                 "--out", str(f.spot.ROOT / "refused-private-result.json")],
                capture_output=True, text=True, cwd=f.spot.ROOT,
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("outside Git", result.stderr)

    def test_partial_desk_never_resolves_a_terminal_outcome(self):
        root = Path("unused")
        for last, end in ((240, None), (-1, None), (True, None), (8, "0"*64), (None, None)):
            with self.subTest(last=last), self.assertRaisesRegex(ValueError, "terminal or prefix"):
                f.rotation(root, end, through=last)

    def test_gap_uses_previous_receipt_even_if_decision_was_slow(self):
        # A previous receipt at 86 and its decision at 99 are different clocks.
        with self.assertRaisesRegex(ValueError, "Gap"):
            f.grid_timing(2, 167, 168, 86, 46)

    def test_pins_are_available_and_frozen_kernel_matches(self):
        for path,sha in ((f.ENTRY,f.ENTRY_SHA),(f.SCALP_ENTRY,f.SCALP_SHA)):
            ref = json.loads(f.spot.pinned(path,sha))
            self.assertTrue(ref["id"].startswith("ARZ-"))
        self.assertEqual(ref["selection"]["kernel"],f.digest(Path(s.__file__)))

    def test_grid_cannot_credit_missing_or_overlapping_quote(self):
        f.grid_timing(0,98,100,97,100)
        f.grid_timing(1,159,161,101,100)
        for args in [(1,99,160,100,100),(2,180,220,110,100),(1,159,180,100,100),
                     (241,14559,14560,14500,100)]:
            with self.subTest(case=args), self.assertRaises(ValueError):
                f.grid_timing(*args)

    def test_fee_inside_cash_ask_to_bid_and_minimum(self):
        rule=f.hourly.Rule(D(".01"),D("100"),D(".01"),D("5"),D("10000"),D("1e-8"))
        a=s.Book(D("9.99"),D(10),D(10),D(10))
        for k in (1,2):
            marker=f.endpoint_case(a,a,rule,k)
            self.assertEqual(marker["units"],"0.89")
            self.assertGreaterEqual(D(marker["cash_after_entry"]),1)
            expected=D("10")-D(".89")*D("10")*(1+D(k)/2000)*(1+D(k)/1000)
            expected+=D(".89")*D("9.99")*(1-D(k)/2000)*(1-D(k)/1000)
            self.assertLessEqual(D(marker["end"]),expected)
            self.assertLess(expected-D(marker["end"]),D("2e-8"))
        thin=s.Book(D("9.99"),D("10"),D(".01"),D(".01"))
        self.assertIsNone(f.endpoint_case(a,thin,rule,1)["end"])
        with self.assertRaises(ValueError):
            f.endpoint_case(thin,a,rule,1)

    def test_receipt_rejects_future_time_wrong_endpoint_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            data=d/"a.json"
            data.write_bytes(b"[]")
            meta={"start":"2026-01-01T00:00:00+00:00","received":"2026-01-01T00:00:01+00:00",
                  "server_date":"Thu, 01 Jan 2026 00:00:01 GMT","size":2,
                  "source":f.PUBLIC+"ticker/24hr","sha256":f.digest(data)}
            def put(obj):
                (d/"a.meta.json").write_text(json.dumps(obj))
            put(meta)
            self.assertEqual(f.receipt(d,"a","ticker/24hr")[0],[])
            for bad in [{"received":"2026-01-01T00:00:21+00:00"},
                        {"server_date":"Thu, 01 Jan 2026 00:02:01 GMT"},
                        {"start":"2026-01-01T00:00:05+00:00"},{"size":1},{"source":"unrelated"}]:
                put({**meta,**bad})
                with self.assertRaises(ValueError):
                    f.receipt(d,"a","ticker/24hr")
            put(meta)
            data.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                f.receipt(d,"a","ticker/24hr")

    def test_missing_evidence_cannot_be_a_return(self):
        with tempfile.TemporaryDirectory() as root:
            for fn in (f.rotation,f.endpoint):
                with self.assertRaises(ValueError):
                    fn(Path(root),"0"*64)

    def test_selection_excludes_low_volume_and_wide_spread(self):
        x={"openTime":0,"closeTime":86400000,"count":5000,"quoteVolume":"6000000",
           "highPrice":"11","lowPrice":"9","bidPrice":"10","askPrice":"10.01",
           "bidQty":"100","askQty":"100"}
        names=s.candidates([dict(x,symbol="BBBUSDT"),dict(x,symbol="AAAUSDT"),
                            dict(x,symbol="UPUSDT"),dict(x,symbol="THINUSDT",bidQty="0.1"),
                            dict(x,symbol="WIDEUSDT",bidPrice="9.8"),dict(x,symbol="USDCUSDT"),
                            dict(x,symbol="LOWUSDT",quoteVolume="4999999")])
        self.assertEqual(names,["AAAUSDT","BBBUSDT"])
