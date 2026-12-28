"""Synthetic regressions for missing elapsed source slots; no network or fill."""
import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_prospective_shadow_ledger as h
from scripts import strat01_shadow_elapsed_coverage as coverage

BASE=1798419600  # Synthetic registration clock: 2026-12-28T01:00Z.


def write(path, obj):
    path.write_text(json.dumps(obj,sort_keys=True,allow_nan=False)+"\n")
    return h.sha(path.read_bytes())


class ShadowElapsedCoverageTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        top=Path(tmp.name)
        self.root=top/"shadow";self.src=top/"sources";self.aud=top/"audits"
        for p in (self.root,self.src,self.aud):p.mkdir()
        self.reg=h.register(self.root,"a"*40,BASE)
        self.first=self.reg["first_eligible_close_unix"]

    def add(self,close,delay=30,complete=False,run=1234):
        seen=close+delay;slot=close-h.BAR
        name=datetime.fromtimestamp(seen,timezone.utc).strftime("%Y%m%dT%H%M%SZ")+".json"
        d={"schema_version":1,"chain":"Base","chain_id":8453,"mode":"forward",
           "any_order_broadcast":False,"real_trading_enabled":False,
           "positive_compounding_verified":False,"genuine_prospective_paper_days_qualified":0,
           "financial_decision":"NO-GO","live_trading":"DISABLED","calls_made":8,
           "collected_utc":h.iso(seen),
           "data":{"mode":"FORWARD_OBSERVATION","fixed_new_OOS_start":1793059200,
                   "prospective_day_count":0,"net_wallet_pnl_usdc":None,
                   "realized_profit_verified":False,"observed_at_utc":h.iso(seen),
                   "requested_last_closed_bar":slot,"provider_candles":[],"quotes":[]},
           "runner_provenance":{"status":"GITHUB_RUNNER_REPORTED_PENDING_INDEPENDENT_RUN_VERIFICATION",
                                "runner_reported_event_name":"schedule","actions_run_id":run,
                                "actions_run_url":f"https://github.com/DashSaman/Arz/actions/runs/{run}",
                                "schedule_event_independently_attested":False,
                                "nominal_cron_time_is_first_seen":False}}
        for asset,pair in (("WETH",4564367),("cbBTC",4705508)):
            c={"asset":asset,"status":"MISSING_CANDLE_AMBIGUOUS"}
            if complete:
                c.update({"status":"SINGLE_BAR_FIRST_SEEN_POTENTIALLY_DELAYED",
                          "internal_pair_id_unverified":pair,"requested_bar_start":slot,
                          "bar_closed_at":close,"first_observed_at":seen,"source_sha256":"a"*64,
                          "bar_count":1,"bars":[{"ts":slot,"source_line_sha256":"b"*64,
                                                "ohlcv":{"o":2.,"h":3.,"l":1.,"c":2.,"v":1.}}],
                          "source_publication_at_original_bar_close_proven":False,
                          "approved_as_execution_price":False})
            d["data"]["provider_candles"].append(c)
            d["data"]["quotes"].append({"asset":asset,"status":"UNAVAILABLE"})
        source_hash=write(self.src/name,d)
        s=h.source.snapshot_summary(d,filename=name)
        row={"filename":name,"sha256":source_hash,"first_seen":s["first_seen"],
             "closed_bar_start":slot,"two_asset_bar_received":s["two_asset_bar_received"],
             "observed_bar_close_lag_seconds":s["observed_bar_close_lag_seconds"],
             "operational_timeliness_1h_both_assets":s["operational_timeliness_1h_both_assets"],
             "runner_reported_event_name":"schedule","runner_reported_run_id":run}
        write(self.aud/name,{"investment_recommendation":"NO-GO","capital_activation_authorized":False,
             "live_trading":"DISABLED","market_trade_execution_profit_evidence_verified":False,
             "source_capture_audit":{"errors":[],"conflicts":[],"file_count":1,"valid_source_files":1,
                "source_manifest":[row],"qualified_trading_days":0,"source_exact_20USDC_execution_fee_paid_verified":False}})
        h.append(self.root,self.src,self.aud,name,seen+1)
        return name

    def a(self,now):
        result=coverage.audit(self.root,self.src,self.aud,now)
        self.assertEqual(result["financial_decision"],"NO-GO")
        self.assertEqual(result["live_trading"],"DISABLED")
        self.assertEqual(result["real_capital_authorized_usd"],0)
        self.assertEqual(result["paper_qualified_days"],0)
        self.assertEqual(result["hypothetical_fills"],0)
        self.assertEqual(result["actual_fills"],0)
        self.assertIsNone(result["pnl_usdc"])
        self.assertFalse(result["execution_costs_verified"])
        return result

    def test_before_first_registered_close(self):
        r=self.a(self.first-1)
        self.assertEqual(r["elapsed_registered_closes"],0)
        self.assertEqual(r["unobserved_elapsed_slots"],0)
        self.assertIsNone(r["last_elapsed_close_utc"])

    def test_exact_close_counts_elapsed_but_inside_grace(self):
        r=self.a(self.first)
        self.assertEqual(r["elapsed_registered_closes"],1)
        self.assertEqual(r["unobserved_elapsed_slots"],1)
        self.assertEqual(r["grace_elapsed_unobserved_slots"],0)
        self.assertEqual(r["within_grace_unobserved_slots"],1)

    def test_empty_ledger_counts_all_elapsed_and_mature_gaps(self):
        r=self.a(self.first+h.BAR+3600)
        self.assertEqual(r["elapsed_registered_closes"],2)
        self.assertEqual(r["unobserved_elapsed_slots"],2)
        self.assertEqual(r["grace_elapsed_unobserved_slots"],2)
        self.assertEqual(r["unobserved_before_first_event_or_empty_ledger"],2)
        self.assertEqual(r["unobserved_after_last_event"],0)

    def test_leading_internal_and_trailing_gaps_partition(self):
        self.add(self.first+h.BAR,complete=True)
        self.add(self.first+3*h.BAR,run=1235)
        r=self.a(self.first+5*h.BAR+3600)
        self.assertEqual((r["elapsed_registered_closes"],r["committed_diagnostic_slots"],r["unobserved_elapsed_slots"]),(6,2,4))
        self.assertEqual((r["unobserved_before_first_event_or_empty_ledger"],r["unobserved_between_events"],r["unobserved_after_last_event"]),(1,1,2))
        self.assertEqual(r["complete_pair_slots"],1)
        self.assertEqual(r["timely_pair_slots"],1)
        self.assertEqual(r["grace_elapsed_without_timely_pair_slots"],5)

    def test_recent_missing_is_distinct_from_overdue_missing(self):
        self.add(self.first,complete=True)
        r=self.a(self.first+h.BAR+1800)
        self.assertEqual(r["grace_elapsed_registered_closes"],1)
        self.assertEqual(r["grace_elapsed_unobserved_slots"],0)
        self.assertEqual(r["within_grace_unobserved_slots"],1)

    def test_late_pair_is_observed_but_not_timely(self):
        self.add(self.first,delay=3601,complete=True)
        r=self.a(self.first+4000)
        self.assertEqual((r["committed_diagnostic_slots"],r["complete_pair_slots"],r["timely_pair_slots"]),(1,1,0))
        self.assertEqual(r["grace_elapsed_unobserved_slots"],0)
        self.assertEqual(r["grace_elapsed_without_timely_pair_slots"],1)

    def test_future_append_rejected_even_with_elapsed_close(self):
        self.add(self.first,delay=30,complete=True)
        with self.assertRaises(ValueError):
            self.a(self.first+30)

    def test_pre_registration_clock_rejected(self):
        with self.assertRaises(ValueError):
            self.a(BASE-1)

    def test_tampered_source_refused(self):
        name=self.add(self.first)
        path=self.src/name;path.write_bytes(path.read_bytes()+b" ")
        with self.assertRaises(ValueError):
            self.a(self.first+3600)

    def test_interrupted_append_lock_refused(self):
        (self.root/".shadow.lock").write_text("synthetic")
        with self.assertRaises(ValueError):
            self.a(self.first+3600)

    def test_audit_cannot_append_or_modify_journal(self):
        self.add(self.first,complete=True)
        before={str(p.relative_to(self.root)):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.a(self.first+3*h.BAR+1)
        after={str(p.relative_to(self.root)):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before,after)


if __name__=="__main__":
    unittest.main()
