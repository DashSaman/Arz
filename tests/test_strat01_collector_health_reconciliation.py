"""Synthetic and metadata-only tests; no new provider requests."""
from copy import deepcopy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import strat01_collector_health_reconciliation as h

class CollectorHealth(unittest.TestCase):
    def setUp(self):
        self.p={"classification":"RUNTIME_SLOT_PREFLIGHT_NOT_MARKET_DATA","financial_decision":"NO-GO","live_trading":"DISABLED","real_capital_authorized_usd":0,"qualifying_paper_days":0,
                "capture":False,"actual_wall_clock_utc":"2026-12-28T01:34:19+00:00","target_bar_start_unix":1798401600,"decision":"PAIR_SOURCE_OUTAGE_COOLDOWN"}
    def test_skip_is_control_observation_not_market(self):
        x=h.source_control_observation(self.p)
        self.assertEqual(x["reason"],"NO_NEW_SOURCE_QUERY_CONTROL_ONLY")
        self.assertFalse(x["source_bar_created"])
        self.assertFalse(x["shadow_market_receipt_created"])
        self.assertEqual(x["paper_qualified_days"],0)
    def test_access_review_and_recheck_not_data(self):
        p=deepcopy(self.p);p["decision"]="PROVIDER_ACCESS_REVIEW_REQUIRED"
        self.assertFalse(h.source_control_observation(p)["source_bar_created"])
        p["decision"]="CAPTURE_ONCE_AFTER_SOURCE_OUTAGE_COOLDOWN";p["capture"]=True
        self.assertEqual(h.source_control_observation(p)["reason"],"PREFLIGHT_ALLOWED_ATTEMPT_NOT_A_CAPTURE")
    def test_capture_reason_mismatch_and_missing_target_refused(self):
        p=deepcopy(self.p);p["capture"]=True
        with self.assertRaises(ValueError):h.source_control_observation(p)
        p["decision"]="CAPTURE_ONCE_AT_ACTUAL_CLOCK";p["target_bar_start_unix"]=None
        with self.assertRaises(ValueError):h.source_control_observation(p)
    def test_current_target_not_backfilled(self):
        p=deepcopy(self.p);p["target_bar_start_unix"]-=14400
        with self.assertRaises(ValueError):h.source_control_observation(p)
    def test_bogus_qualification_refused(self):
        p=deepcopy(self.p);p["qualifying_paper_days"]=1
        with self.assertRaises(ValueError):h.source_control_observation(p)

    def recorded_capture(self):
        path = h.source.FORWARD / "20261229T030337Z.json"
        return h.strict(path.read_bytes()), path.name

    def test_recorded_empty_body_not_assumed_provider_rejection(self):
        d, filename = self.recorded_capture()
        d["data"]["provider_candles"][1] = {"asset":"cbBTC","status":"UNAVAILABLE","error":"BoundedError:HTTP_500"}
        summary = h.source.snapshot_summary(d, filename=filename)
        c = h._counter()
        h._update(c, d, summary)
        r=h._public(c)
        self.assertEqual(r["candles"]["WETH|RECORDED_SHA256_EMPTY_BODY"],1)
        self.assertEqual(r["candle_errors"]["cbBTC|BoundedError:HTTP_500"],1)
        self.assertEqual(r["explicit_access_stop_errors"],{})
        d["data"]["provider_candles"][1]["error"]="BoundedError:HTTP_429"
        c = h._counter()
        h._update(c, d, summary)
        self.assertEqual(h._public(c)["explicit_access_stop_errors"],{"candle|BoundedError:HTTP_429":1})
    def test_empty_digest_inconsistency_refused(self):
        d={"data":{"provider_candles":[{"asset":"WETH","status":"SINGLE_BAR_FIRST_SEEN_POTENTIALLY_DELAYED","source_sha256":h.EMPTY_SHA,"bars":[],"bar_count":1}],"quotes":[]}}
        with self.assertRaises(ValueError):h._update(h._counter(),d,{"bar_start":1798401600,"two_asset_bar_received":False,"operational_timeliness_1h_both_assets":False})
    def test_missing_receipt_must_match_requested_pair_and_closed_slot(self):
        doc, filename = self.recorded_capture()
        summary = h.source.snapshot_summary(doc, filename=filename)
        counts = h._counter()
        h._update(counts, doc, summary)
        self.assertEqual(counts["complete_files"], 0)
        for key, value in (("bars", [{"ts": summary["bar_start"]}]),
                           ("internal_pair_id_unverified", 0),
                           ("first_observed_at", summary["bar_start"]),
                           ("requested_bar_start", summary["bar_start"] - h.BAR),
                           ("bar_closed_at", summary["bar_start"]),
                           ("approved_as_execution_price", True),
                           ("source_sha256", None), ("bar_count", False)):
            with self.subTest(key=key):
                changed = deepcopy(doc)
                candle = changed["data"]["provider_candles"][0]
                candle[key] = value
                if key == "bars":
                    candle["source_sha256"] = h.sha(b"nonempty")
                with self.assertRaises(ValueError):
                    h._update(h._counter(), changed, summary)

    def test_nonempty_missing_body_is_distinct_from_empty(self):
        doc, filename = self.recorded_capture()
        doc["data"]["provider_candles"][0]["source_sha256"] = h.sha(b" ")
        counts = h._counter()
        h._update(counts, doc, h.source.snapshot_summary(doc, filename=filename))
        self.assertEqual(counts["candles"]["WETH|NONEMPTY_BODY_NO_BAR"], 1)
        self.assertEqual(counts["candles"]["cbBTC|RECORDED_SHA256_EMPTY_BODY"], 1)

    def test_tree_hash_and_mismatch_before_audit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"20261227T210231Z.json";p.write_bytes(b"{}")
            r=h.archive_tree(Path(d))
            self.assertEqual(r[0]["git_blob_sha1"],h.git_blob(b"{}"))
            pin={"schema":"ARZ_PINNED_RETAINED_FORWARD_GIT_BLOBS_V1","repo":"DashSaman/Arz","commit":"a"*40,"files":r}
            cur={"repo":"DashSaman/Arz","tree_truncated":False,"commit":"b"*40,"source_files":[]}
            with self.assertRaises(ValueError):h.analyze(Path(d),pin,now=1798419600,expected_main=cur)
            p.write_bytes(b"{ }")
            with self.assertRaises(ValueError):h.analyze(Path(d),pin,now=1798419600)
    def test_pinned_alternative_timing_is_not_new_observation(self):
        # Mock only the already independently validated typed-page return,
        # not provider access. This exercises the target and timing gate.
        def page(*args):
            return ([{"timestamp":h.alt.CUTOFF-h.BAR,"open":1,"high":2,"low":0.5,"close":1,"volume":3}],"wrong")
        with patch.object(h.alt,"validate_page",side_effect=lambda *a: (page()[0],{"observed_at_ms":h.alt.CUTOFF*1000+120000})):
            r=h.existing_gecko_first_page_diagnostic(Path("."))
            self.assertTrue(r["both_reported_within_one_hour"])
            self.assertTrue(r["not_registered_post107_shadow_observation"])
            self.assertEqual(r["paper_qualified_days"],0)
        with patch.object(h.alt,"validate_page",return_value=([],{"observed_at_ms":h.alt.CUTOFF*1000+120000})):
            with self.assertRaises(ValueError):h.existing_gecko_first_page_diagnostic(Path("."))
    def test_late_old_alternative_not_timely(self):
        row={"timestamp":h.alt.CUTOFF-h.BAR,"open":1,"high":2,"low":0.5,"close":1,"volume":3}
        with patch.object(h.alt,"validate_page",return_value=([row],{"observed_at_ms":h.alt.CUTOFF*1000+3600001})):
            r=h.existing_gecko_first_page_diagnostic(Path("."))
            self.assertFalse(r["both_reported_within_one_hour"])
            self.assertEqual(r["paper_qualified_days"],0)
