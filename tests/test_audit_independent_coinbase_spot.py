"""Offline diagnostic tests: synthetic only; no provider contact."""
import copy
import unittest
from decimal import Decimal
from scripts import audit_independent_coinbase_spot as m

CUTOFF=1798419600
OBS=CUTOFF*1000+1000


def candles():
    rs=[{"time":t,"time_iso":m.utc(t),"open":100,"high":101,"low":99,
         "close":100.5,"volume":1} for t in range(CUTOFF-24*m.HOUR,CUTOFF+m.HOUR,m.HOUR)]
    return {"observed_at_ms":OBS,"granularity":3600,"count":25,"candles":rs}


def book():
    return {"observed_at_ms":OBS,"time":m.utc(CUTOFF),"sequence":1,"level":2,
            "auction_mode":False,"depth":2,
            "bids":[{"price":"99","size":1},{"price":"98","size":1}],
            "asks":[{"price":"101","size":1},{"price":"102","size":1}]}


class AuditTests(unittest.TestCase):
    def test_completed_window_and_open_exclusion(self):
        c=candles(); r=m.check_candles(c,{c["candles"][0]["time"]:m.candle_values(c["candles"][0])})
        self.assertEqual(r["completed_candles"],24)
        self.assertEqual(r["excluded_unclosed_candles"],1)
        self.assertEqual(r["prior_export_mismatches"],0)
        self.assertTrue(r["candle_window_valid"])

    def test_overlap_conflict_fails_validity(self):
        c=candles(); t=c["candles"][0]["time"]; r=m.check_candles(c,{t:(Decimal(1),)*5})
        self.assertFalse(r["candle_window_valid"])

    def test_missing_completed(self):
        c=candles(); c["candles"].pop(0); c["count"]-=1
        with self.assertRaises(ValueError): m.check_candles(c,{})

    def test_duplicate(self):
        c=candles(); c["candles"][1]=c["candles"][0]
        with self.assertRaises(ValueError): m.check_candles(c,{})

    def test_invalid_ohlc(self):
        c=candles(); c["candles"][0]["high"]=90
        with self.assertRaises(ValueError): m.check_candles(c,{})

    def test_zero_volume(self):
        c=candles(); c["candles"][0]["volume"]=0
        with self.assertRaises(ValueError): m.check_candles(c,{})

    def test_future_candle(self):
        c=candles(); c["candles"][-1]["time"]=CUTOFF+m.HOUR
        c["candles"][-1]["time_iso"]=m.utc(CUTOFF+m.HOUR)
        with self.assertRaises(ValueError): m.check_candles(c,{})

    def test_book(self):
        r=m.check_book(book()); self.assertTrue(r["book_valid"])
        self.assertEqual(r["quoted_spread_bps"],200)
        self.assertTrue(r["hypothetical_20_usd_best_bid_depth_sufficient"])

    def test_inadequate_depth_is_measured_not_fill(self):
        b=book(); b["bids"][0]["size"]="0.001"
        self.assertFalse(m.check_book(b)["hypothetical_20_usd_best_bid_depth_sufficient"])

    def test_stale_book(self):
        b=book(); b["time"]=m.utc(CUTOFF-11)
        with self.assertRaises(ValueError): m.check_book(b)

    def test_future_book(self):
        b=book(); b["time"]=m.utc(CUTOFF+2)
        with self.assertRaises(ValueError): m.check_book(b)

    def test_crossed_book(self):
        b=book(); b["bids"][0]["price"]="102"
        with self.assertRaises(ValueError): m.check_book(b)

    def test_book_unsorted(self):
        b=book(); b["bids"].reverse()
        with self.assertRaises(ValueError): m.check_book(b)

    def test_missing_timestamp(self):
        b=book(); b["time"]=None
        with self.assertRaises((ValueError,TypeError,AttributeError)): m.check_book(b)

    def test_strict_json(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(ValueError): m.strict_json(raw)

    def test_source_url_wrong_host_path_query(self):
        b=book()
        b["source_url"]="https://api.exchange.coinbase.com/products/BTC-USD/book?level=2"
        m.source_url_check(b,m.BOOK,"BTC-USD")
        for u in ("https://other.invalid/products/BTC-USD/book?level=2",
                  "https://api.exchange.coinbase.com/products/ETH-USD/book?level=2",
                  "https://api.exchange.coinbase.com/products/BTC-USD/book?level=3"):
            b["source_url"]=u
            with self.assertRaises(ValueError): m.source_url_check(b,m.BOOK,"BTC-USD")

    def test_candle_source_range(self):
        c=candles(); c.update(start=m.utc(CUTOFF-24*m.HOUR),end=m.utc(CUTOFF))
        c["source_url"]=f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={c['start']}&end={c['end']}"
        m.source_url_check(c,m.CANDLE,"BTC-USD")
        c["start"]=m.utc(CUTOFF-25*m.HOUR)
        with self.assertRaises(ValueError): m.source_url_check(c,m.CANDLE,"BTC-USD")

    def test_wrong_venue_and_http_error(self):
        r={"provider":m.PROVIDER,"capability":m.BOOK,"upstreamStatus":500,"data":{"product_id":"BTC-USD"}}
        with self.assertRaises(ValueError): m.envelope([r],m.BOOK,"BTC-USD")
        r["upstreamStatus"]=200; r["provider"]="another-venue"
        with self.assertRaises(ValueError): m.envelope([r],m.BOOK,"BTC-USD")


if __name__=="__main__":
    unittest.main()
