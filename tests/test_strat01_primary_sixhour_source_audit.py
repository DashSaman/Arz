"""Synthetic source audit tests; no external API or financial data."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlencode

from scripts import strat01_primary_sixhour_source_audit as m

START = 1514764800
END = START + 7*m.STEP


def raw(times, zero=()):
    return "".join(f"{t},100,101,99,100,{0 if t in zero else 1}\n" for t in times).encode()


def receipt(pair, data, count=8):
    return {"provider":m.SOURCE,"data_scope":m.SCOPE,"product_id":pair,"granularity":m.STEP,
      "page":1,"requested_start":m.utc(START),"provider_reported_start":m.utc(START),
      "requested_end_inclusive":m.utc(END),"provider_reported_end":m.utc(END),
      "expected_buckets":count,"emitted_rows":len(data.splitlines()),"provider_reported_next_start":None,
      "provider_reported_observed_at_ms":(END+m.STEP)*1000,
      "upstream_request_count":1,"connector_request_id":"synthetic-only","connector_reported_http_status":None,
      "source_url":f"https://api.exchange.coinbase.com/products/{pair}/candles?"+urlencode(
       {"granularity":m.STEP,"start":m.utc(START),"end":m.utc(END)}),
      "normalized_csv_sha256":m.sha(data),"warnings":[]}


def synthetic_dir(p):
    (p/"pages").mkdir()
    for pair in m.ASSETS:
        times=list(range(START,END+1,m.STEP))
        if pair=="BTC-USD":times.remove(START+m.STEP)
        data=raw(times)
        pm=receipt(pair,data)
        if len(times)<8:pm["warnings"]=[{"code":"sparse_buckets"}]
        path=p/"pages"/f"{pair}.1.csv";path.write_bytes(data)
        Path(str(path)+".meta.json").write_text(json.dumps(pm))
        f=p/f"{pair}.csv";f.write_bytes(m.HEADER+data)
        combined={"product_id":pair,"granularity":m.STEP,"expected_buckets":8,"emitted_rows":len(times),
        "csv_sha256":m.sha(f.read_bytes()),"requested_start":m.utc(START),"requested_end":m.utc(END),
        "missing_bucket_opens_utc":[m.utc(START+m.STEP)] if len(times)<8 else [],
        "zero_volume_bucket_opens_utc":[],"pages":[pm]}
        (p/f"{pair}.meta.json").write_text(json.dumps(combined))


class Cases(unittest.TestCase):
    def setUp(self):
        self.rows=raw(range(START,END+1,m.STEP))
        self.meta=receipt("BTC-USD",self.rows)

    def verify(self, rows=None, meta=None):
        return m.validate_page(self.rows if rows is None else rows,self.meta if meta is None else meta,
                               "BTC-USD",1,START,END,8)

    def test_exact_page(self):
        self.assertEqual(len(self.verify()),8)

    def test_unclosed_period(self):
        self.meta["provider_reported_observed_at_ms"]-=1
        with self.assertRaises(ValueError):self.verify()

    def test_wrong_venue(self):
        self.meta["source_url"]=self.meta["source_url"].replace("coinbase.com","example.invalid")
        with self.assertRaises(ValueError):self.verify()

    def test_wrong_market(self):
        self.meta["product_id"]="ETH-USD"
        with self.assertRaises(ValueError):self.verify()

    def test_tampered_page(self):
        with self.assertRaises(ValueError):self.verify(self.rows.replace(b",100,",b",99,",1))

    def test_duplicate_and_out_of_order(self):
        for ts in ([START,START],[START+m.STEP,START]):
            data=raw(ts); r=receipt("BTC-USD",data);r["warnings"]=[{"code":"sparse_buckets"}]
            with self.assertRaises(ValueError):self.verify(data,r)

    def test_invalid_nonfinite(self):
        data=self.rows.replace(b",100,",b",NaN,",1)
        with self.assertRaises(ValueError):self.verify(data,receipt("BTC-USD",data))

    def test_bad_ohlc(self):
        data=self.rows.replace(b",101,",b",90,",1)
        with self.assertRaises(ValueError):self.verify(data,receipt("BTC-USD",data))

    def test_zero_volume_is_not_valid_trading_bar(self):
        data=raw(range(START,END+1,m.STEP),[START])
        r=self.verify(data,receipt("BTC-USD",data))
        self.assertFalse(r[START]);self.assertEqual(sum(r.values()),7)

    def test_sparse_requires_warning(self):
        data=raw(range(START+m.STEP,END+1,m.STEP))
        r=receipt("BTC-USD",data)
        with self.assertRaises(ValueError):self.verify(data,r)
        r["warnings"]=[{"code":"sparse_buckets"}]
        self.assertEqual(len(self.verify(data,r)),7)

    def test_unfinished_cursor(self):
        self.meta["provider_reported_next_start"]=m.utc(END+m.STEP)
        with self.assertRaises(ValueError):self.verify()

    def test_nonfinite_or_duplicate_json(self):
        for x in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(ValueError):m.strict_json(x)

    def test_two_asset_pair_and_full_day_segments(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);synthetic_dir(p)
            a=m.audit(p,m.utc(START),m.utc(END))
            self.assertEqual(a["paired_positive_volume_valid"],7)
            self.assertEqual(a["paired_missing_or_invalid"],1)
            self.assertEqual(a["full_utc_day_segments"],[{"start_utc":m.utc(START+86400),"end_exclusive_utc":m.utc(START+172800),"days":1}])
            self.assertEqual(a["paper_credit"],0);self.assertFalse(a["toobit_data_verified"])

    def test_combined_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);synthetic_dir(p)
            f=p/"BTC-USD.csv";f.write_bytes(f.read_bytes()+b"\n")
            with self.assertRaises(ValueError):m.audit(p,m.utc(START),m.utc(END))

    def test_3000_slot_pagination_has_no_overlap(self):
        pages=list(m.split_pages(START,START+3000*m.STEP))
        self.assertEqual(pages,[(START,START+2999*m.STEP,3000),(START+3000*m.STEP,START+3000*m.STEP,1)])


if __name__=="__main__":unittest.main()
