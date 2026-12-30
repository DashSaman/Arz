import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import strat01_paired_breadth as study
from scripts import strat01_primary_daily_disagreement as parent


def receipt(day, btc, eth, overlap=False):
    signal = study.FIRST + day * parent.DAY
    event = dict(signal_utc=parent.source.utc(signal), entry_utc=parent.source.utc(signal + parent.STEP),
                 exit_utc=parent.source.utc(signal + parent.STEP + parent.DAY),
                 disposition="OVERLAP_OR_SAME_BOUNDARY_SKIP" if overlap else "SCORED",
                 selected_loser=parent.BTC, prior_winner=parent.ETH)
    if not overlap:
        event["modeled_trade_returns"] = {}
        for name, (rate, fixed) in parent.COSTS.items():
            def net(ratio):
                return ((20 - fixed) / (1 + rate) * ratio * (1 - rate) - fixed) / 20 - 1
            event["modeled_trade_returns"][name] = {
                "loser_net_return_per_debit": net(btc),
                "same_time_winner_net_return_per_debit": net(eth),
            }
    return event


class PairedBreadthTests(unittest.TestCase):
    def test_decision_is_prior_only_and_overlap_never_updates_memory(self):
        prefix = [receipt(0, 1.02, 1.05), receipt(1, 0, 0, overlap=True)]
        for prices in ((0.8, 1.1), (2, 0.6)):
            decisions = study.decisions(prefix + [receipt(2, *prices)])
            self.assertEqual([row["asset"] for row in decisions], [None, None, parent.ETH])
            self.assertEqual(decisions[1]["reason"], "OVERLAP")

    def test_ties_and_one_nonpositive_asset_abstain(self):
        for prices in ((1.2, 1.2), (1.2, 0.99), (1, 1.1)):
            self.assertIsNone(study.decisions([receipt(0, *prices), receipt(2, 1, 1)])[1]["asset"])

    def test_chronology_and_repricing_fail_closed(self):
        first = receipt(0, 1.1, 1.2)
        for day in (0, 1):
            with self.assertRaises(ValueError):
                study.decisions([first, receipt(day, 1.1, 1.2)])
        first["modeled_trade_returns"]["mid_assumed"]["loser_net_return_per_debit"] = 0.7
        with self.assertRaises(ValueError):
            study.decisions([first])

    def test_lock_survives_later_opportunities_and_cap_is_all_in(self):
        events = [receipt(0, 1.05, 1.03), receipt(2, 0.5, 1.01),
                  receipt(4, 1.05, 1.03), receipt(6, 2, 1)]
        rows = study.decisions(events)
        result, logs = study.settled(rows, (0, 0), "asset")
        self.assertEqual(result["closed"], 1)
        self.assertAlmostEqual(result["ending_usd"], 90)
        self.assertAlmostEqual(result["settlement_dd"], .1)
        self.assertEqual(len(logs), 3059)
        self.assertAlmostEqual(math.exp(sum(logs)), .90)
        self.assertEqual(logs[2], 0)
        self.assertLess(logs[3], 0)
        self.assertAlmostEqual(study.ceiling(rows, (0, 0))["ending_usd"], 122.2)

    def test_reprice_both_legs_at_actual_size(self):
        self.assertAlmostEqual(study.pnl(18, 1.04, (.005, .04)), 17.96 / 1.005 * 1.04 * .995 - .04 - 18)

    def test_exact_eight_percent_loss_locks_before_next_entry(self):
        events = [receipt(0, 1.1, 1.05), receipt(2, .6, 1),
                  receipt(4, 1.1, 1.05), receipt(6, 1.8, 1)]
        result, _ = study.settled(study.decisions(events), (0, 0), "asset")
        self.assertEqual(result["closed"], 1)
        self.assertAlmostEqual(result["ending_usd"], 92.)

    def test_marked_replay_can_observe_an_intraday_loss_hidden_at_settlement(self):
        events = [receipt(0, 1.1, 1.05), receipt(2, 1., 1.)]
        rows = study.decisions(events)
        start = study.FIRST
        end = start + 5 * parent.DAY
        bars = {a: {t: parent.Bar(100, 100, 100, 100, 1) for t in range(start, end, parent.STEP)}
                for a in parent.ASSETS}
        entry = rows[1]["entry"]
        bars[parent.BTC][entry] = parent.Bar(100, 100, 50, 50, 1)
        bars[parent.BTC][entry + 2 * parent.STEP] = parent.Bar(50, 50, 50, 50, 1)
        with patch.object(study, "END", end):
            replay = study.marked_replay(rows, bars, (0, 0))
        self.assertAlmostEqual(study.settled(rows, (0, 0), "asset")[0]["ending_usd"], 100)
        self.assertAlmostEqual(replay["asset"]["ending_cash_usd"], 90)
        self.assertEqual(replay["asset"]["soft_lock_utc"], parent.source.utc(entry + parent.STEP))
        self.assertIsNone(replay["other"]["sharpe_zero_rf_365"])

    def test_archive_is_pinned_and_window_is_not_backfilled(self):
        with TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                study.load_archive(Path(root) / "missing.json")
            modified = Path(root) / "modified.json"
            modified.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Changed input"):
                study.load_archive(modified)
        data = study.load_archive()
        rows = study.decisions(data["events"])
        self.assertEqual(len(rows), 515)
        self.assertEqual(sum(r["reason"] == "OVERLAP" for r in rows), 77)
        self.assertIsNone(rows[0]["asset"])
        self.assertTrue(all(r["signal"] >= study.FIRST for r in rows))

    def test_perfect_selection_cannot_beat_btc_hold_at_any_planned_cost(self):
        data = study.load_archive()
        rows = study.decisions(data["events"])
        ratio = study.passive_ratios(data)[parent.BTC]
        for cost in study.protocol()["costs_per_leg"].values():
            upper = study.ceiling(rows, cost)
            self.assertLess(upper["ending_usd"], 100 + study.pnl(20, ratio, cost))
        self.assertLess(study.ceiling(rows, (0, 0))["geometric_daily"], .01)

    def test_fractional_debit_after_loss(self):
        rows = study.decisions([receipt(0, 1.05, 1.03), receipt(2, .95, .90),
                                receipt(4, 1.05, 1.03), receipt(6, 1.10, 1)])
        result, _ = study.settled(rows, (0, 0), "asset")
        self.assertAlmostEqual(result["ending_usd"], 99 + 19.8 * .1)
        self.assertEqual(result["closed"], 2)
        self.assertAlmostEqual(result["pf"], 1.98)
