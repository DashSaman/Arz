"""Synthetic fixture-only regressions covering the native page comparator."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import unittest
from decimal import Decimal
from scripts import strat01_native_provider_crosscheck as c

CUTOFF=c.dt_epoch("2026-07-14T12:00:00Z")

class TestNativeProviderCrosscheck(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
    def write_json(self,p,d):
        p.write_text(json.dumps(d,sort_keys=True)+"\n",encoding="utf-8")
        return hashlib.sha256(p.read_bytes()).hexdigest()
    def source_pages(self,conflict=False):
        entries=[]
        for a,m in c.MARKETS.items():
            for name,bound in (("first",CUTOFF),("second",CUTOFF-999*c.BAR)):
                fn=self.root/f"{a}_{name}.jsonl"
                rows=[{"timestamp":bound-j*c.BAR,"open":100,"high":101,"low":99,"close":100,"volume":0}
                      for j in range(1000)]
                if conflict and a=="cbBTC" and name=="second":
                    rows[0]["close"]=99
                fn.write_text("".join(json.dumps(x)+"\n" for x in rows))
                source=f"https://api.geckoterminal.com/api/v2/networks/base/pools/{m['pool']}/ohlcv/hour?aggregate=4&limit=1000&currency=token&before_timestamp={bound}&token={m['token']}"
                h={"aggregate":4,"base":{"address":m["token"]},"before_timestamp":bound,"count":1000,
                   "currency":"token","limit":1000,"network":"base","newest_timestamp":bound,
                   "observed_at_ms":(CUTOFF+10)*1000,"oldest_timestamp":bound-999*c.BAR,
                   "pool_address":m["pool"],"quote":{"address":c.QUOTE},
                   "source_url":source,"timeframe":"hour","token":m["token"]}
                d={"source":"GeckoTerminal through Firecrawl Alexandria purpose-built provider connector","head":h}
                ms=self.write_json(self.root/f"{a}_{name}.meta.json",d)
                entries.append({"asset":a,"page":name,"metadata_sha256":ms,
                                "normalized_page_sha256":hashlib.sha256(fn.read_bytes()).hexdigest(),
                                "source_url":source,"observed_at_ms":h["observed_at_ms"],"record_count":1000,
                                "request_before_utc":c.iso(bound),"newest_utc":c.iso(bound),
                                "oldest_utc":c.iso(bound-999*c.BAR)})
        return {"source_pages":entries,"classification":"NATIVE_BASE_DEX_INDEXED_HISTORICAL_CANDLES_NOT_EXECUTION_PROOF",
                "markets":{a:{k:m[k] for k in ("pool","token")} for a,m in c.MARKETS.items()},
                "quote_token":c.QUOTE,"onchain_log_reconstruction_verified":False,"cost_verified":False,
                "profitability_proved":False,"cutoff_utc":c.iso(CUTOFF)}
    def test_exact_pagination_and_incomplete_drop(self):
        out,pages=c.reassemble(self.source_pages(),self.root)
        self.assertEqual(len(out),3996)
        self.assertNotIn(("WETH",CUTOFF),out)
        self.assertIn(("WETH",CUTOFF-1998*c.BAR),out)
        self.assertEqual(pages["WETH"]["exact_pagination_overlap_records"],1)
        self.assertEqual(pages["cbBTC"]["incomplete_or_after_cutoff_excluded"],1)
    def test_conflicting_pagination_rejected(self):
        with self.assertRaisesRegex(ValueError,"conflicting duplicate"):
            c.reassemble(self.source_pages(conflict=True),self.root)
    def test_changed_page_bytes_rejected(self):
        a=self.source_pages()
        f=self.root/"WETH_first.jsonl"
        f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"byte hash mismatch"):
            c.reassemble(a,self.root)
    def test_wrong_candle_quote_metadata(self):
        a=self.source_pages()
        p=self.root/"WETH_first.meta.json";d=json.loads(p.read_bytes());d["head"]["quote"]["address"]=c.MARKETS["cbBTC"]["token"]
        a["source_pages"][0]["metadata_sha256"]=self.write_json(p,d)
        with self.assertRaisesRegex(ValueError,"identity mismatch"):
            c.reassemble(a,self.root)
    def test_ohlc_rejects_bad_envelope_nonfinite(self):
        for v in [(1,0.5,0.1,1.1),(Decimal("NaN"),2,1,1),(-1,2,-1,1)]:
            with self.assertRaises(ValueError):
                c.ohlc(v)
    def test_native_duplicate_grid_rejected(self):
        h="asset,ts,open,high,low,close\n"
        line=f"WETH,{CUTOFF-4*c.BAR},10,12,9,11\n"
        with self.assertRaisesRegex(ValueError,"duplicate"):
            c.read_native((h+line+line).encode())
        with self.assertRaisesRegex(ValueError,"off-grid"):
            c.read_native((h+line.replace(str(CUTOFF-4*c.BAR),str(CUTOFF-4*c.BAR+1))).encode())
    def test_unmatched_asset_grid_rejected(self):
        with self.assertRaisesRegex(ValueError,"asset grids"):
            c.paired_starts({("WETH",CUTOFF):0})
    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError,"duplicate JSON key"):
            c.json_obj(b'{"timestamp":1,"timestamp":2}')
    def test_absolute_vs_signed_statistics(self):
        s=c.stats([-2.0,1.0,0.0,3.0])
        self.assertEqual(s["median_abs_relative_diff_pct"],1.5)
        self.assertEqual(s["median_signed_relative_diff_pct"],0.5)
        self.assertEqual(s["abs_diff_over_1pct_count"],2)
        self.assertEqual(s["max_abs_relative_diff_pct"],3.0)

if __name__=="__main__":
    unittest.main()
