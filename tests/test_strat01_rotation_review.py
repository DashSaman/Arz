"""Check that diagnostic sales respect capacity, minimum lots and the original horizon."""
from decimal import Decimal as D
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import strat01_rotation_review as review
from scripts.strat01_four_hour_spot import Bar, SCALE


RULE = review.h.Rule(D(".01"), D(1000), D(".01"), D(5), D(100000), D("1e-8"))


def bars(capacities):
    return [Bar(i*3600, 10*SCALE, 11*SCALE, 9*SCALE, 10*SCALE, 500*SCALE,
                20, c*1000000*SCALE, 0) for i,c in enumerate(capacities)]


class PartialExitTests(unittest.TestCase):
    def test_sale_capacity_is_based_on_previous_completed_hour(self):
        seq = bars([7, 20, 1])
        whole = review.exit_path(seq, RULE, D("1.20"), 3600, 10800, False)
        split = review.exit_path(seq, RULE, D("1.20"), 3600, 10800, True)
        self.assertEqual([x["ts"] for x in whole["sales"]], [7200])
        self.assertEqual([x["ts"] for x in split["sales"]], [3600, 7200])
        self.assertEqual([D(x["units"]) for x in split["sales"]], [D(".69"), D(".51")])
        self.assertEqual(D(split["remaining"]), 0)
        self.assertEqual(D(split["proceeds"]), D("11.976012"))

    def test_dust_and_insufficient_turnover_do_not_release_assets(self):
        for qty, cap in (("1.00", 8), ("1.20", 4)):
            case = review.exit_path(bars([cap, 20]), RULE, D(qty), 3600, 7200, True)
            self.assertEqual(case["sales"], [])
            self.assertEqual(D(case["remaining"]), D(qty))
            self.assertEqual(D(case["proceeds"]), 0)

    def test_terminal_boundary_does_not_force_fill_or_read_later_prices(self):
        seq = bars([7, 20, 30])
        case = review.exit_path(seq, RULE, D("1.20"), 3600, 7200, True)
        self.assertEqual(D(case["remaining"]), D(".51"))
        self.assertEqual(case, review.exit_path(seq[:2], RULE, D("1.20"), 3600, 7200, True))

    def test_invalid_start_or_gap_stops_diagnostic(self):
        for start in [0, 3601, -3600]:
            with self.assertRaises(ValueError):
                review.exit_path(bars([7, 20]), RULE, D("1.20"), start, 7200, True)
        seq = bars([8, 20])
        seq[1] = seq[1]._replace(t=0)
        with self.assertRaises(ValueError):
            review.exit_path(seq, RULE, D("1.20"), 3600, 7200, True)

    def test_open_purchase_never_due_by_cutoff_keeps_all_units(self):
        account = {"thin": True, "factor": 1, "buy_fee": "quote", "held": "AAVEUSDT",
                   "halt": None, "units": "1.2", "end_exclusive": "1970-01-01T05:00:00Z",
                   "fills": [{"ts": 3600, "symbol": "AAVEUSDT", "side": "buy",
                              "remaining": "1.2", "gross": "12", "fee": ".012"}],
                   "rejections": []}
        item, = review.compare(account, {}, {})
        self.assertIsNone(item["first_attempt"])
        self.assertEqual(item["original"], item["split"])
        self.assertEqual(item["split"]["remaining"], "1.2")
        self.assertFalse(item["split"]["sales"])
        account["end_exclusive"] = "1970-01-02T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "Missing original sale attempt"):
            review.compare(account, {}, {})

    def test_reject_modified_receipt(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"result.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest mismatch result.json"):
                review.receipt(root)
