"""Synthetic coverage/source guards and unchanged family routing, no proof."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import strat01_coinbase_weekly_crosscheck as h

class CoinbaseWeeklyCrosscheckTests(unittest.TestCase):
    def fixture(self, transform=None, market=None, cutoff=None, wronghash=False, extra_manifest=None):
        output=io.StringIO(newline="")
        w=csv.writer(output,lineterminator="\n")
        w.writerow(("asset","ts","open","high","low","close"))
        rows=[[a,str(t),"100","102","99","101"] for a in h.ASSETS for t in sorted(h.GRID)]
        if transform is not None:
            rows=transform(rows)
        w.writerows(rows)
        raw=output.getvalue().encode()
        manifest={"schema_version":1,"dataset_class":"CEX_PROXY",
                  "csv_sha256":"0"*64 if wronghash else h.legacy.sha256(raw),
                  "source":"synthetic fixture only", "provenance_note":"not a market result",
                  "markets":market or h.COINBASE_MARKETS,
                  "last_complete_end_utc":cutoff or h.legacy.utc(h.END)}
        manifest.update(extra_manifest or {})
        return raw,json.dumps(manifest).encode()

    def test_exact_frozen_source_and_code_protocols(self):
        h.verify_freeze()
        self.assertEqual(h.ROW_COUNT,27)
        self.assertEqual(h.weekly.MULTIPLICITY,48)
        self.assertEqual(h.WARMUP,194)

    def test_complete_known_grid_and_honest_usd_market(self):
        b,m=h.parse_coinbase(*self.fixture())
        self.assertEqual(m["markets"],{"WETH":"ETH-USD","cbBTC":"BTC-USD"})
        for a in h.ASSETS:
            self.assertEqual(len(b[a]),1995)
            self.assertTrue(all(t not in b[a] for t in h.GAPS))

    def test_exact_window_refuses_and_longest_timestamp_window(self):
        b,_=h.parse_coinbase(*self.fixture())
        self.assertFalse(h.legacy.eligible(b,h.ORIGINAL_FIRST,h.ORIGINAL_END))
        f,e=h.coverage_window(b)
        self.assertEqual(h.legacy.utc(f),"2026-06-10T00:00:00Z")
        self.assertEqual(h.legacy.utc(e),"2026-12-19T00:00:00Z")
        self.assertEqual((e-f)//h.DAY,192)
        self.assertTrue(h.legacy.eligible(b,f,e))

    def test_longest_window_independent_of_price(self):
        a,_=h.parse_coinbase(*self.fixture())
        def change(rows):
            for i,r in enumerate(rows):
                p=10000 if i%2 else 1
                r[2:]=[str(p)]*4
            return rows
        b,_=h.parse_coinbase(*self.fixture(change))
        self.assertEqual(h.coverage_window(a),h.coverage_window(b))

    def test_missing_additional_bucket_rejects(self):
        with self.assertRaisesRegex(ValueError,"grid"):
            h.parse_coinbase(*self.fixture(lambda rows:rows[:-1]))

    def test_no_fill_of_invalid_bucket(self):
        def fill(rows):
            rows.append(["cbBTC",str(h.GAPS[-1]),"100","102","99","101"])
            return sorted(rows,key=lambda r:(r[0],int(r[1])))
        with self.assertRaisesRegex(ValueError,"forbidden"):
            h.parse_coinbase(*self.fixture(fill))

    def test_duplicate_and_out_of_order_reject(self):
        for transform in (lambda rows:rows[:1]+rows,lambda rows:rows[::-1]):
            with self.subTest(transform=transform):
                with self.assertRaisesRegex(ValueError,"unordered"):
                    h.parse_coinbase(*self.fixture(transform))

    def test_nonfinite_impossible_prices_reject(self):
        for target in ("nan","inf","0","98","10000000000"):
            def invalid(rows):
                rows[0][3]=target
                return rows
            with self.subTest(target=target):
                with self.assertRaisesRegex(ValueError,"OHLC"):
                    h.parse_coinbase(*self.fixture(invalid))

    def test_legacy_usdt_spoof_reject(self):
        with self.assertRaisesRegex(ValueError,"USD proxy"):
            h.parse_coinbase(*self.fixture(market={"WETH":"ETHUSDT","cbBTC":"BTCUSDT"}))

    def test_hash_cutoff_and_keys_reject(self):
        for kwargs in ({"wronghash":True},{"cutoff":"2026-12-28T04:00:00Z"},{"extra_manifest":{"extra":0}},
                       {"extra_manifest":{"schema_version":True}},{"extra_manifest":{"dataset_class":"BASE_DEX_CANDLES_UNVERIFIED"}}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    h.parse_coinbase(*self.fixture(**kwargs))

    def test_source_pins_fail_before_scoring(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"file"
            f.write_bytes(b"synthetic")
            with patch.object(h.weekly,"replay") as replay:
                with self.assertRaisesRegex(ValueError,"Coinbase CSV bytes"):
                    h.run(f,f,f,f,f,f)
                replay.assert_not_called()

    def test_parent_protocol_tamper_fails(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"protocol"
            f.write_text("{}")
            with self.assertRaisesRegex(ValueError,"Original crosscheck protocol"):
                h.verify_freeze(f,h.ADDENDUM)

    def test_skip_enumerates_full_original_family_without_metrics(self):
        rows=h.skipped_exact()
        self.assertEqual(len(rows),27)
        self.assertEqual({(r["model"],r["cost"]) for r in rows},{(m,c) for m in h.MODELS for c in h.COSTS})
        self.assertTrue(all(not r["scored"] and r["status"]=="SKIP_INCOMPLETE_COVERAGE" for r in rows))
        self.assertTrue(all("total_account_net_return" not in r and len(r["missing_invalid_4h_buckets"])==3 for r in rows))

    def test_invalid_calendar_rejected_before_replay(self):
        bars,_=h.parse_coinbase(*self.fixture())
        with patch.object(h.weekly,"replay") as replay:
            with self.assertRaisesRegex(ValueError,"complete pinned calendar"):
                h.matched_rows("COINBASE_SPOT_USD_PROXY",bars,h.ORIGINAL_FIRST,h.ORIGINAL_END)
            replay.assert_not_called()

    def test_all_matched_variants_and_costs_use_unchanged_weekly_function(self):
        bars,_=h.parse_coinbase(*self.fixture())
        with patch.object(h.weekly,"replay",return_value={"total_account_net_return":0.0}) as replay:
            rr=h.matched_rows("COINBASE_SPOT_USD_PROXY",bars,h.MATCHED_FIRST,h.MATCHED_END)
            self.assertEqual(replay.call_count,27)
            expected={(m,r,f) for m in h.MODELS for r,f in h.COSTS.values()}
            calls=set()
            for call in replay.call_args_list:
                b,first,end,m,c,mode=call.args
                self.assertIs(b,bars)
                self.assertEqual((first,end,mode),(h.MATCHED_FIRST,h.MATCHED_END,"quarter"))
                self.assertEqual(call.kwargs,{})
                calls.add((m,c.relative,c.fixed))
            self.assertEqual(calls,expected)
            self.assertTrue(all(r["excess_total_return_over_benchmarks"]=={b:0. for b in h.BENCHMARKS} for r in rr if r["model"] in h.CANDIDATES))

if __name__=="__main__":
    unittest.main()
