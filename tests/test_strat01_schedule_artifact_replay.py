"""Preservation/scheduler safety fixtures; no market, live or financial evidence."""
import hashlib
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

from scripts import strat01_schedule_artifact_replay as ar
from scripts import strat01_shadow_archive_reconciliation as pins_mod

class ArtifactReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=pins_mod.SOURCE+"20261227T210231Z.json"
        self.audit=pins_mod.AUDIT+"20261227T210231Z.json"
        self.blobs={self.source:b'{"archive_fixture":1}',self.audit:b'{"archive_fixture":2}'}
        self.pins={path:{"size":len(data),"git_blob_sha1":ar.git_sha(data)} for path,data in self.blobs.items()}
        self.entries=[(ar.ZIP_PREFIX+path,data) for path,data in self.blobs.items()]+[(ar.DECISION_PATH,b'{"fixture":true}')]
        self.dest=self.root/"dest";self.dest.mkdir()

    def archive(self, entries=None):
        path=self.root/"archive.zip"
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore",message="Duplicate name:")
            with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
                for k,v in (self.entries if entries is None else entries): z.writestr(k,v)
        return path,hashlib.sha256(path.read_bytes()).hexdigest()

    def test_exact_members_materialized_with_verified_blob_identity(self):
        result=ar.materialize_archive(*self.archive(),self.pins,self.dest)
        self.assertEqual(result["source_audit_blob_count"],2)
        self.assertEqual(result["archive_member_count"],3)
        self.assertEqual(result["decision"],{"fixture":True})
        self.assertEqual((self.dest/"forward"/Path(self.source).name).read_bytes(),self.blobs[self.source])
        self.assertEqual((self.dest/"audits"/Path(self.audit).name).read_bytes(),self.blobs[self.audit])

    def test_wrong_expected_archive_digest(self):
        path,_=self.archive()
        with self.assertRaisesRegex(ValueError,"ZIP sha256"):
            ar.materialize_archive(path,"0"*64,self.pins,self.dest)

    def test_extra_member_including_traversal_rejected(self):
        with self.assertRaisesRegex(ValueError,"inventory mismatch"):
            ar.materialize_archive(*self.archive(self.entries+[("../../escape",b"x")]),self.pins,self.dest)
        self.assertFalse((self.root.parent/"escape").exists())

    def test_missing_member_rejected(self):
        with self.assertRaisesRegex(ValueError,"inventory mismatch"):
            ar.materialize_archive(*self.archive(self.entries[1:]),self.pins,self.dest)

    def test_duplicate_member_rejected_even_when_expected_set_unchanged(self):
        with self.assertRaisesRegex(ValueError,"duplicate ZIP"):
            ar.materialize_archive(*self.archive(self.entries+[self.entries[0]]),self.pins,self.dest)

    def test_size_mismatch(self):
        changed=list(self.entries); changed[0]=(changed[0][0],b"short")
        with self.assertRaisesRegex(ValueError,"size mismatch"):
            ar.materialize_archive(*self.archive(changed),self.pins,self.dest)

    def test_same_size_tampering_detected_via_git_blob(self):
        changed=list(self.entries); changed[0]=(changed[0][0],b'{"archive_fixture":3}')
        with self.assertRaisesRegex(ValueError,"Git blob mismatch"):
            ar.materialize_archive(*self.archive(changed),self.pins,self.dest)

    def test_duplicate_or_nonfinite_decision_json(self):
        for raw in (b'{"x":0,"x":1}',b'{"x":NaN}',b'{"x":Infinity}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError): ar.strict_json(raw)

    def test_clock_must_be_exact_utc_seconds(self):
        for raw in (None,"2026-12-28T19:14:45","2026-12-28T19:14:45+01:00","2026-12-28T19:14:45.1Z"):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError): ar.strict_receipt_clock(raw)
        self.assertEqual(ar.utc_iso(ar.strict_receipt_clock("2026-12-28T19:14:45Z")),"2026-12-28T19:14:45Z")

    def test_next_nominal_is_after_both_clocks_and_not_a_guarantee(self):
        epoch=ar.strict_receipt_clock
        r=ar.next_nominal(epoch("2026-12-28T23:08:26Z"),epoch("2026-12-28T21:02:31Z"))
        self.assertEqual(r,{"nominal_run_utc":"2026-12-29T00:23:00Z","nominal_target_close_utc":"2026-12-29T00:00:00Z","nominal_not_guaranteed":True})
        r=ar.next_nominal(epoch("2026-12-28T19:00:00Z"),epoch("2026-12-28T21:02:31Z"))
        self.assertEqual(r["nominal_run_utc"],"2026-12-29T00:23:00Z")
        r=ar.next_nominal(epoch("2026-12-29T00:23:00Z"),epoch("2026-12-28T21:02:31Z"))
        self.assertEqual(r["nominal_run_utc"],"2026-12-29T00:47:00Z")
        r=ar.next_nominal(epoch("2026-12-29T00:00:00Z"),epoch("2026-12-29T00:45:00Z"))
        self.assertEqual(r["nominal_run_utc"],"2026-12-29T00:47:00Z")

if __name__=="__main__": unittest.main()
