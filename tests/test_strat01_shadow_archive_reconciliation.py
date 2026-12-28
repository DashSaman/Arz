"""Synthetic archive restore cases; no provider, account or real paper data."""
import hashlib
import json
from pathlib import Path
import unittest

from scripts import strat01_prospective_shadow_ledger as shadow
from scripts import strat01_shadow_archive_reconciliation as restore
import test_strat01_prospective_shadow_ledger as original

# Reuse exact original frozen fixture methods without inheriting its test suite.
class ArchiveTests(unittest.TestCase):
    setUp=original.ShadowTests.setUp
    make=original.ShadowTests.make
    add=original.ShadowTests.add
    COMMIT="b"*40

    def snapshot(self):
        rows=[]
        def add(f,p):
            b=f.read_bytes();rows.append({"path":p,"size":len(b),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()})
        add(self.ledger/"registration.json",restore.REG)
        for path,prefix in ((self.src,restore.SOURCE),(self.aud,restore.AUDIT),(self.ledger/"events",restore.EVENTS)):
            if path.exists():
                for f in sorted(path.iterdir()):add(f,prefix+f.name)
        self.manifest=self.root/"inventory.json"
        self.manifest.write_text(json.dumps({"schema_version":1,"classification":"RETAINED_COMPLETE_GITHUB_TREE_ARCHIVE_PATHS_METADATA_ONLY","commit_sha":self.COMMIT,"tree_complete":True,"entries":rows},sort_keys=True)+"\n")
        self.digest=shadow.sha(self.manifest.read_bytes())

    def run_audit(self,now,rebuild=True):
        if rebuild:self.snapshot()
        x=restore.audit(self.ledger,self.src,self.aud,self.manifest,self.COMMIT,self.digest,now)
        self.assertEqual(x["financial_decision"],"NO-GO");self.assertEqual(x["live_trading"],"DISABLED")
        self.assertEqual(x["paper_qualified_days"],0);self.assertEqual(x["real_capital_authorized_usd"],0)
        self.assertEqual(x["hypothetical_fills"],0);self.assertEqual(x["actual_fills"],0)
        self.assertFalse(x["backfill_or_repair_performed"]);self.assertFalse(x["provider_publication_independently_verified"])
        return x

    def test_empty_and_historical_only_archive_no_credit(self):
        n,t=self.make(self.first-shadow.BAR,delay=1)
        self.snapshot();(self.src/n).unlink();(self.aud/n).unlink()
        x=self.run_audit(self.first+3601,rebuild=False)
        self.assertEqual(x["pre_registration_source_excluded_count"],1)
        self.assertEqual(x["post_registration_sources"],0)
        self.assertEqual(x["coverage"]["grace_elapsed_unobserved_slots"],1)
        self.assertEqual(x["archive_integrity_outcome"],"RETAINED_ARCHIVE_HAS_NO_ELIGIBLE_SCHEDULED_SOURCE")

    def test_exact_earliest_failure_preserved_later_complete(self):
        n,t,r=self.add(self.first,run=1234)
        n2,t2=self.make(self.first,delay=60,complete=True,run=1235)
        shadow.append(self.ledger,self.src,self.aud,n2,t2+1)
        x=self.run_audit(t2+1)
        self.assertEqual(x["verified_journal_events"],1);self.assertEqual(x["later_same_slot_receipts_preserved_count"],1)
        self.assertFalse(x["slot_reconciliation"][0]["earliest_complete_pair"]);self.assertEqual(x["problems"],[])
        self.assertEqual(x,self.run_audit(t2+1,rebuild=False))  # deterministic

    def test_later_journal_cannot_hide_earliest_receipt(self):
        n,t=self.make(self.first,run=1234)
        n2,t2,r=self.add(self.first,delay=60,complete=True,run=1235)
        x=self.run_audit(t2+1)
        self.assertEqual(x["problems"][0]["kind"],"EARLIER_RETAINED_SCHEDULED_SOURCE_OMITTED")
        self.assertEqual(x["problems"][0]["earliest_source_filename"],n)
        self.assertEqual(x["problems"][0]["journal_source_filename"],n2)
        self.assertEqual(x["archive_integrity_outcome"],"ARCHIVE_REVIEW_REQUIRED_NO_BACKFILL")

    def test_unjournaled_stale_and_exact_window_boundary(self):
        n,t=self.make(self.first)
        x=self.run_audit(t+900)
        self.assertEqual(x["problems"][0]["kind"],"EARLIEST_RETAINED_SOURCE_UNJOURNALED_WITHIN_WINDOW")
        self.assertEqual(x["stale_unjournaled_eligible_slots"],0)
        y=self.run_audit(t+901)
        self.assertEqual(y["problems"][0]["kind"],"STALE_EARLIEST_RETAINED_SOURCE_UNJOURNALED")
        self.assertEqual(y["stale_unjournaled_eligible_slots"],1);self.assertFalse((self.ledger/"events").exists())

    def test_orphan_sources_and_audits(self):
        n,t=self.make(self.first,run=1234);(self.aud/n).unlink()
        n2,t2=self.make(self.first+shadow.BAR,run=1235);(self.src/n2).unlink()
        x=self.run_audit(t2+1)
        self.assertEqual({p["kind"] for p in x["problems"]},{"RETAINED_SOURCE_WITHOUT_AUDIT","RETAINED_AUDIT_WITHOUT_SOURCE"})
        self.assertEqual(x["eligible_retained_scheduled_slots"],0)

    def test_duplicate_run_id_in_distinct_slots(self):
        self.add(self.first,run=1234)
        _,t,_=self.add(self.first+shadow.BAR,run=1234)
        x=self.run_audit(t+1)
        self.assertEqual(x["problems"][0]["kind"],"REPEATED_SCHEDULE_RUN_ID_RETAINED_RECEIPTS")

    def test_future_cutoff_and_stale_saved_append_refused(self):
        n,t,_=self.add(self.first)
        with self.assertRaises(ValueError):self.run_audit(t)
        e=self.ledger/"events"/(str(self.first-shadow.BAR)+".json")
        d=json.loads(e.read_text());d["appended_unix"]=t+901;d["appended_utc"]=shadow.iso(t+901);d.pop("event_sha256");d["event_sha256"]=shadow.sha(shadow.canonical(d));e.write_text(json.dumps(d)+"\n")
        with self.assertRaisesRegex(ValueError,"stale or future"):self.run_audit(t+902)

    def test_inventory_mismatch_missing_and_tamper(self):
        n,t=self.make(self.first);self.snapshot()
        p=self.src/n;b=p.read_bytes();p.write_bytes(b+b" ")
        with self.assertRaisesRegex(ValueError,"blob size"):self.run_audit(t,rebuild=False)
        p.write_bytes(b);p.unlink()
        with self.assertRaisesRegex(ValueError,"inventory mismatch"):self.run_audit(t,rebuild=False)
        p.write_bytes(b);self.manifest.write_bytes(self.manifest.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"inventory digest"):self.run_audit(t,rebuild=False)

    def test_event_missing_against_pinned_tree(self):
        n,t,_=self.add(self.first);self.snapshot()
        (self.ledger/"events"/(str(self.first-shadow.BAR)+".json")).unlink()
        with self.assertRaisesRegex(ValueError,"event inventory mismatch"):self.run_audit(t+1,rebuild=False)

    def test_uncommitted_source_and_interrupted_lock(self):
        self.snapshot();n,t=self.make(self.first)
        with self.assertRaisesRegex(ValueError,"local post-registration"):self.run_audit(t,rebuild=False)
        (self.ledger/".shadow.lock").touch()
        with self.assertRaisesRegex(ValueError,"append requires human review"):self.run_audit(t)

    def test_partial_or_wrong_commit_inventory(self):
        self.snapshot();d=json.loads(self.manifest.read_text());d["tree_complete"]=False
        self.manifest.write_text(json.dumps(d));self.digest=shadow.sha(self.manifest.read_bytes())
        with self.assertRaisesRegex(ValueError,"scope, commit or completeness"):self.run_audit(self.first,rebuild=False)
        d["tree_complete"]=True;d["commit_sha"]="c"*40
        self.manifest.write_text(json.dumps(d));self.digest=shadow.sha(self.manifest.read_bytes())
        with self.assertRaises(ValueError):self.run_audit(self.first,rebuild=False)

    def test_preeligible_and_non_scheduled_excluded(self):
        # Clock after registration but before first eligible close, for old bar.
        n,t=self.make(self.first-shadow.BAR,delay=7200,run=1234)
        n2,t2=self.make(self.first,run=1235)
        p=self.src/n2;data=json.loads(p.read_bytes());data['runner_provenance']['runner_reported_event_name']='workflow_dispatch';p.write_text(json.dumps(data,sort_keys=True)+"\n")
        q=self.aud/n2;ad=json.loads(q.read_bytes());ad['source_capture_audit']['source_manifest'][0]['sha256']=shadow.sha(p.read_bytes());ad['source_capture_audit']['source_manifest'][0]['runner_reported_event_name']='workflow_dispatch';q.write_text(json.dumps(ad,sort_keys=True)+"\n")
        x=self.run_audit(t2)
        self.assertEqual(x['paired_pre_eligible_close_source_filenames'],[n]);self.assertEqual(x['paired_unscheduled_or_unattested_runner_source_filenames'],[n2]);self.assertEqual(x['eligible_retained_scheduled_slots'],0)
        self.assertEqual(x['problems'],[])

if __name__=="__main__":unittest.main()
