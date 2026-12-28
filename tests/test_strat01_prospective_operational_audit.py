"""Independent synthetic metadata cases; no real paper qualification."""
import unittest
from copy import deepcopy
from scripts import strat01_prospective_operational_audit as h
class Metadata(unittest.TestCase):
    def fixture(self):
        t=h.START;seen=t+h.BAR+60;name="20261027T040100Z.json";path=h.ROOT+name
        files=[{"path":path,"git_blob_sha1":"a"*40,"bytes":100}]
        run={"id":1,"workflow_id":h.WORKFLOW,"head_branch":"main","event":"schedule","head_sha":"b"*40,"created_at":h.iso(seen-1),"run_started_at":h.iso(seen-1),"updated_at":h.iso(seen+2),"status":"completed","conclusion":"success"}
        snap={"schema":"ARZ_GITHUB_SCHEDULE_AND_TREE_SNAPSHOT_V1","repo":"DashSaman/Arz","commit":"c"*40,"tree_truncated":False,"schedule_pages":[{"page":1,"rows":1,"total_count":1}],"runs":[run],"source_files":files,"workflow_states":{}}
        row={"filename":name,"sha256":"d"*64,"closed_bar_start":t,"first_seen":h.iso(seen),"two_asset_bar_received":True,"operational_timeliness_1h_both_assets":True,"observed_bar_close_lag_seconds":{"WETH":60,"cbBTC":60},"runner_reported_run_id":1,"runner_reported_event_name":"schedule"}
        a={"investment_recommendation":"NO-GO","capital_activation_authorized":False,"live_trading":"DISABLED","market_trade_execution_profit_evidence_verified":False,"source_capture_audit":{"source_manifest":[row],"conflicts":[],"errors":[],"file_count":1,"valid_source_files":1,"qualified_trading_days":0,"source_exact_20USDC_execution_fee_paid_verified":False,"full_historical_continuous_warmup_verified":False,"complete_both_asset_bar_starts":[t],"operationally_timely_both_market_bar_starts":[t],"max_consecutive_complete_both_asset_bars":1,"max_consecutive_operationally_timely_bars":1}}
        pin={"schema":"ARZ_PINNED_RETAINED_FORWARD_GIT_BLOBS_V1","repo":"DashSaman/Arz","commit":"e"*40,"files":deepcopy(files)}
        return snap,a,pin
    def test_grace_grid_and_no_paper_promotion(self):
        s,a,p=self.fixture()
        r=h.compute(s,a,p,asof=h.START+h.DAY)
        self.assertEqual(r["all_elapsed_grid"]["elapsed_expected_slots"],5)
        self.assertEqual(r["all_elapsed_grid"]["missed_complete_pair_slots"],4)
        self.assertEqual(r["qualified_prospective_paper_days"],0)
        r=h.compute(s,a,p,asof=h.START+h.DAY+3600)
        self.assertEqual(r["all_elapsed_grid"]["elapsed_expected_slots"],6)
        self.assertEqual(r["all_elapsed_grid"]["missed_complete_pair_slots"],5)
    def test_pagination_mismatch(self):
        s,a,p=self.fixture();s["schedule_pages"][0]["total_count"]=2
        with self.assertRaises(ValueError):h.compute(s,a,p,asof=h.START+h.DAY)
    def test_clock_mismatch(self):
        s,a,p=self.fixture();s["runs"][0]["updated_at"]=s["runs"][0]["created_at"]
        with self.assertRaises(ValueError):h.compute(s,a,p,asof=h.START+h.DAY)
    def test_tree_drift(self):
        s,a,p=self.fixture();s["source_files"][0]["bytes"]=101
        with self.assertRaises(ValueError):h.compute(s,a,p,asof=h.START+h.DAY)
    def test_bad_timeliness(self):
        s,a,p=self.fixture();a["source_capture_audit"]["source_manifest"][0]["observed_bar_close_lag_seconds"]["cbBTC"]=5000
        with self.assertRaises(ValueError):h.compute(s,a,p,asof=h.START+h.DAY)
    def test_canceled_capture_distinct_from_success(self):
        s,a,p=self.fixture();s["runs"][0]["conclusion"]="cancelled"
        r=h.compute(s,a,p,asof=h.START+h.DAY)
        self.assertEqual(r["linked_captures_in_non_success_runs"],1)
        self.assertEqual(r["scheduled_runs_returned"],1)
        self.assertEqual(r["qualified_prospective_paper_days"],0)
