"""Synthetic fixture-only regressions; no market observations or portfolio fills."""
import json,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from scripts import strat01_prospective_shadow_ledger as h

BASE=1798419600 # 2026-12-28T01:00Z synthetic test clock
def manifest(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,allow_nan=False)+"\n")
    return h.sha(path.read_bytes())

class ShadowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.ledger=self.root/"ledger";self.src=self.root/"forward";self.aud=self.root/"audits"
        for p in (self.ledger,self.src,self.aud):p.mkdir()
        self.reg=h.register(self.ledger,"a"*40,BASE)
        self.first=self.reg["first_eligible_close_unix"]
    def make(self,close,delay=30,complete=False,run=1234):
        seen=close+delay;slot=close-h.BAR;name=datetime.fromtimestamp(seen,timezone.utc).strftime("%Y%m%dT%H%M%SZ")+".json"
        d={"schema_version":1,"chain":"Base","chain_id":8453,"mode":"forward","any_order_broadcast":False,"real_trading_enabled":False,"positive_compounding_verified":False,"genuine_prospective_paper_days_qualified":0,"financial_decision":"NO-GO","live_trading":"DISABLED","calls_made":8,"collected_utc":h.iso(seen),
           "data":{"mode":"FORWARD_OBSERVATION","fixed_new_OOS_start":1793059200,"prospective_day_count":0,"net_wallet_pnl_usdc":None,"realized_profit_verified":False,"observed_at_utc":h.iso(seen),"requested_last_closed_bar":slot,"provider_candles":[],"quotes":[]},
           "runner_provenance":{"status":"GITHUB_RUNNER_REPORTED_PENDING_INDEPENDENT_RUN_VERIFICATION","runner_reported_event_name":"schedule","actions_run_id":run,"actions_run_url":f"https://github.com/DashSaman/Arz/actions/runs/{run}","schedule_event_independently_attested":False,"nominal_cron_time_is_first_seen":False}}
        for a,pair in (("WETH",4564367),("cbBTC",4705508)):
            c={"asset":a,"status":"MISSING_CANDLE_AMBIGUOUS"}
            if complete:
                c.update({"status":"SINGLE_BAR_FIRST_SEEN_POTENTIALLY_DELAYED","internal_pair_id_unverified":pair,"requested_bar_start":slot,"bar_closed_at":close,"first_observed_at":seen,"source_sha256":"a"*64,"bar_count":1,"bars":[{"ts":slot,"source_line_sha256":"b"*64,"ohlcv":{"o":2.,"h":3.,"l":1.,"c":2.,"v":1.}}],"source_publication_at_original_bar_close_proven":False,"approved_as_execution_price":False})
            d["data"]["provider_candles"].append(c)
            d["data"]["quotes"].append({"asset":a,"status":"UNAVAILABLE"})
        sh=manifest(self.src/name,d)
        s=h.source.snapshot_summary(d,filename=name)
        row={"filename":name,"sha256":sh,"first_seen":s["first_seen"],"closed_bar_start":slot,"two_asset_bar_received":s["two_asset_bar_received"],"observed_bar_close_lag_seconds":s["observed_bar_close_lag_seconds"],"operational_timeliness_1h_both_assets":s["operational_timeliness_1h_both_assets"],"runner_reported_event_name":"schedule","runner_reported_run_id":run}
        manifest(self.aud/name,{"investment_recommendation":"NO-GO","capital_activation_authorized":False,"live_trading":"DISABLED","market_trade_execution_profit_evidence_verified":False,"source_capture_audit":{"errors":[],"conflicts":[],"file_count":1,"valid_source_files":1,"source_manifest":[row],"qualified_trading_days":0,"source_exact_20USDC_execution_fee_paid_verified":False}})
        return name,seen
    def add(self,close,**kw):
        n,t=self.make(close,**kw);return n,t,h.append(self.ledger,self.src,self.aud,n,t+1)
    def test_registration_fresh_no_backdate(self):
        self.assertGreater(self.first,BASE)
        with self.assertRaises(ValueError):h.register(self.ledger,"a"*40,BASE)
        n,t=self.make(self.first-h.BAR)
        with self.assertRaises(ValueError):h.append(self.ledger,self.src,self.aud,n,t+1)
    def test_failed_first_and_healthy_next_are_both_no_fill(self):
        n,t,r=self.add(self.first)
        self.assertEqual(r["observed_diagnostic_slots"],1)
        self.assertEqual(r["hypothetical_fills"],0)
        self.assertEqual(r["paper_qualified_days"],0)
        _,_,r=self.add(self.first+h.BAR,complete=True,run=1235)
        self.assertEqual(r["observed_diagnostic_slots"],2)
        self.assertEqual(r["timely_pair_slots"],1)
        self.assertEqual(r["paper_qualified_days"],0)
        reg,hh,e=h.replay(self.ledger,self.src,self.aud)
        self.assertEqual([x["reason"] for x in e],["NO_FILL_NO_COMPLETE_PAIRED_SOURCE","NO_FILL_COST_SIGNAL_PROOF_ADAPTER_UNIMPLEMENTED"])
        self.assertEqual(e[1]["previous_event_sha256"],e[0]["event_sha256"])
    def test_exact_duplicate_idempotent_after_append_window(self):
        n,t,r=self.add(self.first)
        x=h.append(self.ledger,self.src,self.aud,n,t+2000)
        self.assertEqual(x["chain_tip_sha256"],r["chain_tip_sha256"])
        self.assertEqual(x["result"],"DUPLICATE_EXACT_RECEIPT_NO_ACTION")
    def test_later_attempt_never_replaces_first_failure(self):
        n,t,r=self.add(self.first)
        n2,t2=self.make(self.first,delay=60,complete=True,run=34)
        x=h.append(self.ledger,self.src,self.aud,n2,t2+1)
        self.assertEqual(x["chain_tip_sha256"],r["chain_tip_sha256"])
        self.assertEqual(x["complete_pair_slots"],0)
    def test_gap_preserved_and_out_of_order_refused(self):
        _,_,r=self.add(self.first+2*h.BAR)
        self.assertEqual(r["unobserved_gap_slots"],2)
        n,t=self.make(self.first+h.BAR)
        with self.assertRaises(ValueError):h.append(self.ledger,self.src,self.aud,n,t+1)
    def test_stale_and_future_clocks_fail_closed(self):
        n,t=self.make(self.first)
        for now in (t-1,t+901):
            with self.assertRaises(ValueError):h.append(self.ledger,self.src,self.aud,n,now)
    def test_source_and_journal_tamper_refused(self):
        n,t,r=self.add(self.first)
        p=self.src/n;b=p.read_bytes()
        p.write_bytes(b+b" ")
        with self.assertRaises(ValueError):h.replay(self.ledger,self.src,self.aud)
        p.write_bytes(b)
        slot=str(self.first-h.BAR)+".json"
        q=self.ledger/"events"/slot
        d=json.loads(q.read_text());d["hypothetical_fills"]=1
        manifest(q,d)
        with self.assertRaises(ValueError):h.replay(self.ledger,self.src,self.aud)
    def test_audit_unknown_cost_cannot_be_promoted(self):
        n,t=self.make(self.first);p=self.aud/n
        d=json.loads(p.read_bytes());d["source_capture_audit"]["source_exact_20USDC_execution_fee_paid_verified"]=True
        manifest(p,d)
        with self.assertRaises(ValueError):h.append(self.ledger,self.src,self.aud,n,t+1)
    def test_registration_tamper_refused(self):
        p=self.ledger/"registration.json";d=json.loads(p.read_bytes());d["runtime_sha256"]="b"*64;manifest(p,d)
        with self.assertRaises(ValueError):h.replay(self.ledger,self.src,self.aud)
    def test_late_pair_is_no_fill(self):
        _,_,r=self.add(self.first,delay=3601,complete=True)
        self.assertEqual(r["complete_pair_slots"],1);self.assertEqual(r["timely_pair_slots"],0)
        self.assertEqual(h.replay(self.ledger,self.src,self.aud)[2][0]["reason"],"NO_FILL_SOURCE_LATE_DIAGNOSTIC")
