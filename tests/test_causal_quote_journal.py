"""Synthetic unit tests only; fake transports; no RPC or wallet access."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arz import causal_quote_journal as j
from scripts import strat01_causal_quote_journal as cli

BAR=14_400*150_000
HASH="a"*64
H2="b"*64
H3="c"*64
AUTH="d"*64


def intent(asset="WETH",side="BUY",bar=BAR,strategy=HASH):
    return j.encode({"schema":"ARZ_CAUSAL_QUOTE_INTENT_V1","asset":asset,"side":side,"bar_closed_unix":bar,
                     "strategy_sha256":strategy,"bar_source_sha256":H2,"decision_source_sha256":H3})


def response(x): return json.dumps({"jsonrpc":"2.0","id":1,"result":x}).encode()


class Clock:
    def __init__(self,now=BAR): self.now=now
    def __call__(self): return self.now


class FakeProbe:
    def __init__(self,clock,items): self.clock=clock;self.items=list(items);self.requests=[]
    def fetch(self,url,body):
        self.requests.append((url,json.loads(body)))
        x=self.items.pop(0)
        if isinstance(x,Exception): raise x
        self.clock.now+=1
        return x,self.clock.now,j.digest(x)


def quote_result(a): return "0x"+"".join(f"{w:064x}" for w in (a,2**96,0,50000))


def reader(clock,block=123,block_hash="0x"+HASH,amount_out=10**16):
    head={"number":hex(block),"timestamp":hex(clock.now),"hash":block_hash,"baseFeePerGas":hex(5000000)}
    fake=FakeProbe(clock,[response(hex(8453)),response(head),response(quote_result(amount_out))])
    return cli.QuoterReader(fake),fake


class Cases(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"j.jsonl";self.j=j.Journal(self.path);self.clock=Clock()
    def tearDown(self): self.tmp.cleanup()
    def start(self,asset="WETH",side="BUY",bar=BAR,strategy=HASH): return self.j.record(intent(asset,side,bar,strategy),self.clock)
    def capture(self,r,asset="WETH"): return self.j.capture(asset,AUTH,r,self.clock)
    def buy(self,asset="WETH"):
        self.start(asset);self.clock.now=BAR+60;r,f=reader(self.clock);s=self.capture(r,asset);return s,f

    def test_exact_delayed_pair_and_cost_unknown(self):
        b,fb=self.buy();self.assertEqual(b["events"],3);self.assertEqual(len(fb.requests),3)
        self.clock.now=BAR+14400;self.start(side="SELL",bar=self.clock.now);self.clock.now+=60
        r,f=reader(self.clock,124,"0x"+H2,20_010_000);s=self.capture(r)
        self.assertEqual(len(s["quote_only_pairs"]),1);p=s["quote_only_pairs"][0]
        self.assertEqual(p["token_atomic_quoted_buy_and_sell"],10**16);self.assertEqual(p["quoted_output_minus_input_usdc_atomic_before_additional_costs"],10_000)
        self.assertIsNone(p["net_after_all_costs_usdc_atomic"]);self.assertFalse(p["qualified_follower_pair"])
        self.assertEqual(s["financial_decision"],"NO-GO");self.assertFalse(s["complete_executable_costs_verified"])
        self.assertEqual(s,self.j.snapshot())
        self.assertEqual(f.requests[2][1]["params"][0]["data"],cli.calldata("WETH","SELL",10**16))

    def test_exact_buy_calldata_and_hash_selector(self):
        _,f=self.buy("cbBTC");self.assertEqual([x[1]["method"] for x in f.requests],["eth_chainId","eth_getBlockByNumber","eth_call"])
        self.assertTrue(all(x[0]==j.BASE_RPC for x in f.requests));v=f.requests[-1][1]["params"]
        self.assertEqual(v[0],{"to":j.QUOTER,"data":cli.calldata("cbBTC","BUY",20_000_000)})
        self.assertEqual(v[1],{"blockHash":"0x"+HASH,"requireCanonical":True})

    def test_early_zero_requests_then_delayed(self):
        self.start();self.clock.now=BAR+59;r,f=reader(self.clock)
        with self.assertRaises(ValueError): self.capture(r)
        self.assertEqual(f.requests,[]);self.assertEqual(self.j.snapshot()["events"],1)

    def test_missed_terminal_zero_requests(self):
        self.start();self.clock.now=BAR+91;r,f=reader(self.clock);s=self.capture(r)
        self.assertTrue(s["terminal_stop"]);self.assertFalse(f.requests)
        with self.assertRaises(ValueError): self.capture(r)

    def test_response_after_deadline_terminal(self):
        self.start();self.clock.now=BAR+88;r,f=reader(self.clock);s=self.capture(r)
        self.assertTrue(s["terminal_stop"]);self.assertEqual(len(f.requests),3);self.assertEqual(s["quote_only_pairs"],[])

    def test_stale_block_no_quote(self):
        self.start();self.clock.now=BAR+60;r,f=reader(self.clock);head=json.loads(f.items[1]);head["result"]["timestamp"]=hex(BAR+59);f.items[1]=json.dumps(head).encode()
        s=self.capture(r);self.assertTrue(s["terminal_stop"]);self.assertEqual(len(f.requests),2)

    def test_refused_provider_no_retry(self):
        self.start();self.clock.now=BAR+60;r,f=reader(self.clock);f.items[0]=RuntimeError("HTTP429")
        s=self.capture(r);self.assertTrue(s["terminal_stop"]);self.assertEqual(len(f.requests),1)
        r2,f2=reader(self.clock)
        with self.assertRaises(ValueError): self.capture(r2)
        self.assertFalse(f2.requests)

    def test_rpc_error_no_fallback_to_height_or_latest(self):
        self.start();self.clock.now=BAR+60;r,f=reader(self.clock);f.items[-1]=b'{"jsonrpc":"2.0","id":1,"error":{"code":-32602}}'
        self.assertTrue(self.capture(r)["terminal_stop"]);self.assertEqual(len(f.requests),3)

    def test_wrong_chain_no_further_calls(self):
        self.start();self.clock.now=BAR+60;r,f=reader(self.clock);f.items[0]=response("0x1")
        self.assertTrue(self.capture(r)["terminal_stop"]);self.assertEqual(len(f.requests),1)

    def test_duplicate_signal(self):
        self.start()
        with self.assertRaises(ValueError): self.start()

    def test_unaligned_future_late_signal(self):
        for bar,now in ((BAR+1,BAR+2),(BAR+14400,BAR),(BAR,BAR+3601)):
            self.clock.now=now
            with self.assertRaises(ValueError): self.start(bar=bar)

    def test_sell_before_paired_buy(self):
        with self.assertRaises(ValueError): self.start(side="SELL")

    def test_sell_same_candle(self):
        self.buy()
        with self.assertRaises(ValueError): self.start(side="SELL")

    def test_strategy_digest_change(self):
        self.buy(); self.clock.now=BAR+14400
        with self.assertRaises(ValueError): self.start(side="SELL",bar=self.clock.now,strategy=H2)

    def test_sell_same_block_rejected(self):
        self.buy();self.clock.now=BAR+14400;self.start(side="SELL",bar=self.clock.now);self.clock.now+=60
        r,f=reader(self.clock,123,"0x"+HASH,20_000_000)
        self.assertTrue(self.capture(r)["terminal_stop"])

    def test_tamper_previous_hash(self):
        self.buy();lines=self.path.read_bytes().splitlines();e=json.loads(lines[1]);e["previous_sha256"]="f"*64;lines[1]=j.encode(e).rstrip(b"\n");self.path.write_bytes(b"\n".join(lines)+b"\n")
        with self.assertRaises(ValueError): self.j.snapshot()

    def test_partial_tail_rejected(self):
        self.start();self.path.write_bytes(self.path.read_bytes()+b'{')
        with self.assertRaises(ValueError): self.j.snapshot()

    def test_interrupted_attempt_blocks_restart(self):
        self.start();self.clock.now=BAR+60
        class Crash:
            calls=1
            def capture(self,*args): raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt): self.capture(Crash())
        self.assertTrue(self.j.snapshot()["unresolved_attempt_blocks_all_requests"])
        r,f=reader(self.clock)
        with self.assertRaises(ValueError): self.capture(r)
        self.assertFalse(f.requests)

    def test_synthetic_response_hash_mismatch(self):
        self.start();self.clock.now=BAR+60;r,f=reader(self.clock)
        with patch.object(f,"fetch",return_value=(response("0x2105"),BAR+60,HASH)):
            self.assertTrue(self.capture(r)["terminal_stop"])

    def test_nonfinite_or_extra_signal_field(self):
        r=json.loads(intent());r["first_seen_unix"]=BAR
        with self.assertRaises(ValueError): self.j.record(j.encode(r),self.clock)
        with self.assertRaises(ValueError): self.j.record(b'{"schema":NaN}',self.clock)

    def test_authority_review_explicit_methods(self):
        d={"schema":"ARZ_LOCAL_RPC_AUTHORITY_REVIEW_V1","provider":j.BASE_RPC,"status":"EXPLICITLY_AUTHORIZED_READ_ONLY_CURRENT_PROVIDER_ACCESS","authorized_methods":["eth_chainId","eth_getBlockByNumber","eth_call"],"provider_authority_source_sha256":AUTH}
        self.assertEqual(cli.authority_review(j.encode(d)),j.digest(j.encode(d)));d["authorized_methods"].append("eth_sendRawTransaction")
        with self.assertRaises(ValueError): cli.authority_review(j.encode(d))

    def test_two_assets_then_independent_pair(self):
        self.start();self.start("cbBTC");self.clock.now=BAR+60;r,_=reader(self.clock);self.capture(r)
        r,_=reader(self.clock);s=self.capture(r,"cbBTC");self.assertEqual(s["events"],6);self.assertIsNotNone(s["books"]["WETH"]["open_buy"]);self.assertIsNotNone(s["books"]["cbBTC"]["open_buy"])

    def test_reject_bad_buy_atomic(self):
        with self.assertRaises(ValueError): cli.calldata("WETH","BUY",20_000_001)

if __name__=="__main__": unittest.main()
