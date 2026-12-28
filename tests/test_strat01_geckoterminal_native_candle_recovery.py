"""Synthetic regressions only, not market or cost proof."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import strat01_geckoterminal_native_candle_recovery as m

class TestNativeCandleRecovery(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.pages=self.root/'pages'
        self.pages.mkdir()
        self.pins={}
        self.meta_pins={}
        self.base=m.CUTOFF

    def row(self,t,price=10):
        return {'timestamp':t,'open':price,'high':price+1,'low':price-1,'close':price,'volume':12}

    def write(self,asset,page,times,before,mutate=None,meta_mutate=None):
        rows=[self.row(t) for t in times]
        if mutate:mutate(rows)
        path=self.pages/f'{asset}_{page}.jsonl'
        path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
        market=m.MARKETS[asset]
        meta={'head':{'network':'base','pool_address':market['pool'],'token':market['token'],'base':{'address':market['token']},'quote':{'address':m.USDC},'aggregate':4,'timeframe':'hour','currency':'token','before_timestamp':before,'limit':1000,'count':len(rows),'newest_timestamp':times[0],'oldest_timestamp':times[-1],'next_before_timestamp':times[-1],'observed_at_ms':self.base*1000+1000,'source_url':'https://api.geckoterminal.com/api/v2/networks/base/pools/'+market['pool']+'/ohlcv/hour?aggregate=4'}}
        if meta_mutate:meta_mutate(meta['head'])
        mp=self.pages/f'{asset}_{page}.meta.json';mp.write_text(json.dumps(meta))
        self.pins[path.name]=m.sha(path);self.meta_pins[mp.name]=m.sha(mp)
        return path,mp

    def all_pages(self,conflict=False,gap=False,unsync=False):
        for a in m.MARKETS:
            self.write(a,'first',[self.base,self.base-m.STEP],self.base)
            old=self.base-(3 if gap or (unsync and a=='WETH') else 2)*m.STEP
            self.write(a,'second',[self.base-m.STEP,old],self.base-m.STEP,
                       (lambda r:r[0].update(close=10.5)) if conflict and a=='WETH' else None)

    def test_exact_overlap_and_incomplete_removed(self):
        self.all_pages()
        with patch.object(m,'PINS',self.pins),patch.object(m,'META_PINS',self.meta_pins):
            out,manifest,audit=(self.root/'out.csv',self.root/'manifest.json',self.root/'audit.json')
            r=m.normalize(self.pages,out,manifest,audit)
        self.assertEqual(r['complete_synchronized_4h_pairs'],2)
        self.assertEqual(r['asset_rows'],4)
        self.assertEqual(r['missing_grid_intervals'],0)
        self.assertEqual(len(out.read_text().splitlines()),5)
        self.assertEqual(json.loads(manifest.read_text())['dataset_class'],'BASE_DEX_CANDLES_UNVERIFIED')
        self.assertFalse(r['cost_verified'])
        self.assertFalse(r['profitability_proved'])
        self.assertEqual(r['prospective_paper_days_qualified'],0)

    def test_exact_source_hash_mismatch(self):
        self.all_pages()
        p=self.pages/'WETH_first.jsonl';p.write_text(p.read_text()+'\n')
        with patch.object(m,'PINS',self.pins),patch.object(m,'META_PINS',self.meta_pins):
            with self.assertRaisesRegex(ValueError,'page SHA256 mismatch'):m.collect(self.pages)

    def test_metadata_hash_mismatch(self):
        self.all_pages()
        p=self.pages/'WETH_first.meta.json';p.write_text(p.read_text()+'\n')
        with patch.object(m,'PINS',self.pins),patch.object(m,'META_PINS',self.meta_pins):
            with self.assertRaisesRegex(ValueError,'metadata SHA256 mismatch'):m.collect(self.pages)

    def test_conflicting_duplicates_rejected(self):
        self.all_pages(conflict=True)
        with patch.object(m,'PINS',self.pins),patch.object(m,'META_PINS',self.meta_pins):
            with self.assertRaisesRegex(ValueError,'conflicting'):m.collect(self.pages)

    def test_missing_grid_rejected(self):
        self.all_pages(gap=True)
        with patch.object(m,'PINS',self.pins),patch.object(m,'META_PINS',self.meta_pins):
            with self.assertRaisesRegex(ValueError,'missing native-pool interval'):m.collect(self.pages)

    def test_unsynchronized_rejected(self):
        self.all_pages(unsync=True)
        with patch.object(m,'PINS',self.pins),patch.object(m,'META_PINS',self.meta_pins):
            with self.assertRaisesRegex(ValueError,'unsynchronized'):m.collect(self.pages)

    def test_wrong_pool_rejected(self):
        a='WETH';p,k=self.write(a,'first',[self.base],self.base,meta_mutate=lambda h:h.update(pool_address=m.MARKETS['cbBTC']['pool']))
        with patch.object(m,'META_PINS',self.meta_pins):
            with self.assertRaisesRegex(ValueError,'wrong chain'):m.validate_page(p,k,a,self.base,self.pins[p.name])

    def test_invalid_nonfinite_bool_ohlc_and_volume(self):
        for patch_row in ({'open':float('nan')},{'volume':True},{'low':15},{'volume':0},{'timestamp':self.base+1}):
            with self.subTest(patch_row=patch_row):
                r=self.row(self.base);r.update(patch_row)
                with self.assertRaises(ValueError):m.validate_record(r)
    
    def test_duplicate_json_keys(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):
            m.strict_json('{"open":1,"open":2}')

    def test_no_overwrite(self):
        self.all_pages()
        existing=self.root/'out.csv';existing.write_text('preserve')
        with self.assertRaisesRegex(ValueError,'distinct new paths'):
            m.normalize(self.pages,existing,self.root/'manifest.json',self.root/'audit.json')
        self.assertEqual(existing.read_text(),'preserve')

if __name__=='__main__':unittest.main()
