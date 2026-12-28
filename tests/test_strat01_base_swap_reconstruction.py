"""Synthetic fixture-only regressions; no observed market performance."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from fractions import Fraction

from scripts import strat01_base_swap_reconstruction as r

START=r.epoch("2026-01-01T00:00:00Z")
def hexword(x):
    return f"{x%(1<<256):064x}"
def hx(x):
    return "0x"+hexword(x)
def block(num,t):
    return {"number":num,"timestamp":t,"hash":hx(num),"parentHash":hx(num-1)}
def log(asset,idx=0,tx=0,amounts=None,sqrt=1<<96,tick=0,liq=123):
    if amounts is None:
        amounts=(-10**18,2000*10**6) if asset=="WETH" else (80000*10**6,-10**8)
    return {"address":r.POOLS[asset].address,"topics":[r.TOPIC,hx(1),hx(2)],
            "data":"0x"+"".join(hexword(n) for n in (*amounts,sqrt,liq,tick)),
            "logIndex":idx,"transactionIndex":tx,"transactionHash":hx(100+tx)}

class TestBaseSwapReconstruction(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.h=self.root/"headers.jsonl";self.s=self.root/"swaps.jsonl";self.m=self.root/"manifest.json"
        self.headers=[block(10,START-2),block(11,START),block(12,START+2),
                      block(13,START+r.BAR-2),block(14,START+r.BAR)]
        self.logs=[{"header":self.headers[0],"logs":[log("WETH")]},
                   {"header":self.headers[1],"logs":[log("WETH"),log("cbBTC",1,1)]},
                   {"header":self.headers[3],"logs":[log("WETH",0,0,(10**18,-1900*10**6),sqrt=1<<95,tick=-13864)]},
                   {"header":self.headers[4],"logs":[log("cbBTC")]}]
    def dump(self,path,items):
        path.write_text("".join(json.dumps(x)+"\n" for x in items),encoding="utf-8")
    def fixture(self,mutator=None):
        self.dump(self.h,[{"header":h} for h in self.headers])
        self.dump(self.s,self.logs)
        d={"schema_version":1,"dataset_class":"SYNTHETIC_TEST","chain_id":8453,
           "fee_ppm":500,"pool_addresses":{a:p.address for a,p in r.POOLS.items()},
           "swap_topic":r.TOPIC,"source":"SYNTHETIC_TEST_ONLY","from_block":10,"to_block":14,
           "start_utc_inclusive":r.iso(START),"end_utc_exclusive":r.iso(START+r.BAR),
           "retrieved_utc":r.iso(START+r.BAR),"headers_sha256":r.sha256_file(self.h),
           "swaps_sha256":r.sha256_file(self.s)}
        if mutator:
            mutator(d)
        self.m.write_text(json.dumps(d),encoding="utf-8")
    def run_fixture(self):
        self.fixture()
        return r.reconstruct(self.m,self.h,self.s)
    def test_exact_signed_and_orientation(self):
        e=r.decode_swap(log("WETH"));b=r.decode_swap(log("cbBTC"))
        self.assertEqual(e.mid,Fraction(10**12));self.assertEqual(b.mid,Fraction(100))
        self.assertEqual(e.executed_ratio,2000);self.assertEqual(b.executed_ratio,80000)
        self.assertEqual((e.base_raw,e.usdc_raw),(10**18,2000*10**6))
        self.assertEqual((b.base_raw,b.usdc_raw),(10**8,80000*10**6))
        self.assertEqual(e.direction,"BASE_BUY")
        self.assertEqual(r.decode_swap(log("WETH",amounts=(10**18,-2000*10**6),tick=-1)).tick,-1)
    def test_scored_boundaries_and_post_swap_ohlc(self):
        d,rows=self.run_fixture()
        self.assertEqual(d["header_blocks_structurally_contiguous"],5)
        self.assertEqual(d["decoded_swap_logs_all_blocks"],5)
        self.assertEqual(d["excluded_outside_scoring_swap_logs"],2)
        self.assertEqual(d["observed_paired_slots"],1)
        self.assertEqual(d["scored_observed_swap_logs"],3)
        w=next(x for x in rows if x["asset"]=="WETH")
        self.assertEqual(w["ts"],START)
        self.assertEqual((w["open"],w["high"],w["low"],w["close"]),("1000000000000","1000000000000","250000000000","250000000000"))
        self.assertEqual((w["trade_ratio_open"],w["trade_ratio_high"],w["trade_ratio_low"],w["trade_ratio_close"]),
                         ("2000","2000","1900","1900"))
        self.assertEqual(w["base_volume_atomic"],str(2*10**18))
        self.assertFalse(d["all_pool_events_cryptographically_verified"])
        self.assertFalse(d["follower_execution_cost_verified"])
        self.assertEqual(d["financial_decision"],"NO-GO")
    def test_zero_side_swap_not_fake_trade_price(self):
        e=r.decode_swap(log("WETH",amounts=(1,0)))
        self.assertIsNone(e.executed_ratio)
        self.assertEqual(e.direction,"ZERO_SIDE_NO_RATIO")
    def test_header_gap_fails(self):
        self.headers.pop(2)
        with self.assertRaisesRegex(ValueError,"header gap"):
            self.run_fixture()
    def test_header_parent_mismatch(self):
        self.headers[2]["parentHash"]=hx(999)
        with self.assertRaisesRegex(ValueError,"header gap"):
            self.run_fixture()
    def test_log_header_mismatch(self):
        self.logs[1]["header"]=dict(self.logs[1]["header"],hash=hx(999))
        with self.assertRaisesRegex(ValueError,"log block header differs"):
            self.run_fixture()
    def test_duplicate_log(self):
        self.logs[1]["logs"].append(self.logs[1]["logs"][-1])
        with self.assertRaisesRegex(ValueError,"duplicate/order"):
            self.run_fixture()
    def test_invalid_noncanonical_topic(self):
        l=log("WETH");l["topics"][1]="0x01"+"00"*31
        with self.assertRaisesRegex(ValueError,"indexed address"):
            r.decode_swap(l)
    def test_wrong_pool(self):
        l=log("WETH");l["address"]="0x"+"01"*20
        with self.assertRaisesRegex(ValueError,"wrong pool"):
            r.decode_swap(l)
    def test_invalid_abi_sign_and_range(self):
        for l in (log("WETH",amounts=(1,1)),log("WETH",sqrt=0),log("WETH",liq=1<<128),log("WETH",tick=1<<24)):
            with self.assertRaises(ValueError):
                r.decode_swap(l)
    def test_input_hash_checked(self):
        self.fixture(lambda m:m.update(headers_sha256="0"*64))
        with self.assertRaisesRegex(ValueError,"hash mismatch"):
            r.reconstruct(self.m,self.h,self.s)
    def test_duplicate_manifest_key_rejected(self):
        self.fixture()
        self.m.write_text(self.m.read_text()[:-1]+',"chain_id":8453}')
        with self.assertRaisesRegex(ValueError,"duplicate JSON key"):
            r.reconstruct(self.m,self.h,self.s)
    def test_no_pair_never_filled(self):
        self.logs[1]["logs"].pop()
        d,rows=self.run_fixture()
        self.assertEqual(d["observed_paired_slots"],0)
        self.assertEqual(d["unpaired_or_missing_slots"],1)
        self.assertEqual(d["longest_observed_paired_slots"],0)
        self.assertEqual(len(rows),1)
    def test_missing_final_bracket_fails(self):
        self.headers[-1]["timestamp"]=START+r.BAR-1
        with self.assertRaisesRegex(ValueError,"bracketing block range missing"):
            self.run_fixture()
    def test_wrong_identity_manifest(self):
        self.fixture(lambda m:m.update(fee_ppm=3000))
        with self.assertRaisesRegex(ValueError,"wrong chain or fee"):
            r.reconstruct(self.m,self.h,self.s)

if __name__=="__main__":
    unittest.main()
