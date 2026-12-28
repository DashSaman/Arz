"""Synthetic fixture tests, not market or profit evidence."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import normalize_historical_cex_proxy as norm

HEADER = "timestamp,open,high,low,close,volume\n"
ROW1 = "2021-01-01 00:00:00,10,12,8,11,0\n"
ROW2 = "2021-01-01 08:00:00,11,13,9,10,4\n"

class TestNormalizeHistoricalCexProxy(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def source(self, name, content):
        b = content.encode()
        path = self.root / name
        path.write_bytes(b)
        return path, norm.git_blob_id(b), hashlib.sha256(b).hexdigest()

    def test_hash_known_git_empty_blob(self):
        self.assertEqual(norm.git_blob_id(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")

    def test_immutable_hash_fails_closed(self):
        p, sha, sha256 = self.source("x.csv", HEADER+ROW1)
        p.write_text(HEADER+ROW2)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            norm.validate_rows(p,sha,sha256)

    def test_invalid_nonfinite(self):
        p, sha, sha256 = self.source("x.csv", HEADER+ROW1.replace(",10,",",nan,"))
        with self.assertRaises(ValueError):
            norm.validate_rows(p,sha,sha256)

    def test_invalid_ohlc(self):
        p, sha, sha256 = self.source("x.csv", HEADER+ROW1.replace(",12,",",9,"))
        with self.assertRaises(ValueError):
            norm.validate_rows(p,sha,sha256)

    def test_duplicate_grid(self):
        p, sha, sha256 = self.source("x.csv", HEADER+ROW1+ROW1)
        with self.assertRaisesRegex(ValueError, "timestamp"):
            norm.validate_rows(p,sha,sha256)

    def test_off_grid(self):
        p, sha, sha256 = self.source("x.csv", HEADER+ROW1.replace("00:00:00","00:01:00"))
        with self.assertRaisesRegex(ValueError, "timestamp"):
            norm.validate_rows(p,sha,sha256)

    def test_unmatched_and_no_output(self):
        p, s, h = self.source("eth.csv",HEADER+ROW1)
        q, t, j = self.source("btc.csv",HEADER+ROW2)
        with patch.object(norm,"PINS",{"WETH":(p.name,s,h),"cbBTC":(q.name,t,j)}):
            with self.assertRaisesRegex(ValueError,"not exactly synchronized"):
                norm.normalize(self.root,self.root/"out.csv",self.root/"manifest.json")
        self.assertFalse((self.root/"out.csv").exists())

    def test_existing_destination_rejected_without_overwrite(self):
        p, s, h = self.source("eth.csv",HEADER+ROW1)
        q, t, j = self.source("btc.csv",HEADER+ROW1)
        before=p.read_bytes()
        with patch.object(norm,"PINS",{"WETH":(p.name,s,h),"cbBTC":(q.name,t,j)}):
            with self.assertRaisesRegex(ValueError,"destinations"):
                norm.normalize(self.root,p,self.root/"manifest.json")
        self.assertEqual(p.read_bytes(),before)
        self.assertFalse((self.root/"manifest.json").exists())

    def test_gap_not_filled_and_provenance(self):
        p, s, h = self.source("eth.csv",HEADER+ROW1+ROW2)
        q, t, j = self.source("btc.csv",HEADER+ROW1+ROW2)
        out, man = self.root/"out.csv", self.root/"manifest.json"
        with patch.object(norm,"PINS",{"WETH":(p.name,s,h),"cbBTC":(q.name,t,j)}):
            info = norm.normalize(self.root,out,man)
        self.assertEqual(len(out.read_text().splitlines()),5)
        self.assertEqual(info["synchronized_pairs"],2)
        self.assertEqual(info["missing_grid_bars"],1)
        self.assertEqual(info["last_complete_end_utc"],"2021-01-01T12:00:00Z")
        self.assertEqual(info["csv_sha256"],hashlib.sha256(out.read_bytes()).hexdigest())
        self.assertEqual(json.loads(man.read_text()),info)
        self.assertEqual(info["dataset_class"],"CEX_PROXY")
        self.assertFalse(info["investment_qualified"])
        self.assertTrue(info["not_oos"])

if __name__ == "__main__":
    unittest.main()
