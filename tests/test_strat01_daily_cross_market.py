import json
import math
import tempfile
import unittest
from pathlib import Path
from scripts import strat01_daily_cross_market as m

class DailyResearchTests(unittest.TestCase):
    def series(self, f=lambda i:100+i*.2, n=240):
        start=m.epoch("2025-01-01")
        return {start+i*m.DAY:(f(i),f(i)*1.01,f(i)*.99,f(i),100.) for i in range(n)}

    def example(self, f=lambda i:100+i*.2,n=240):
        return {"BTC":self.series(f,n),"ETH":self.series(f,n),"SOL":self.series(f,n)}

    def run_rule(self, data, rule, fee=.005,flat=.1):
        times=sorted(data["BTC"])
        return m.simulate(data,times[200],times[-1]+m.DAY,rule,fee,flat,17,reps=10,diagnostics=True)

    def test_strict_json_duplicates(self):
        with self.assertRaises(ValueError): m.load_json('{"x":1,"x":2}')
    def test_strict_nonfinite(self):
        with self.assertRaises(ValueError):m.load_json('{"x":NaN}')
        for x in [True,0,-1,float("inf"),"1"]:
            with self.assertRaises(ValueError):m.price(x)
    def test_grid_refusal(self):
        data=self.example();del data["ETH"][sorted(data["ETH"])[12]]
        with self.assertRaises(ValueError):self.run_rule(data,"market_guard")
    def test_cash_exact(self):
        r=self.run_rule(self.example(),"cash")
        self.assertEqual(r["ending_equity"],100)
        self.assertEqual(r["closed_cycles"],0)
        self.assertEqual(r["modeled_paid_cost"],0)
        self.assertFalse(r["all_numeric_pass"])
    def test_hold_cap_and_cost_arithmetic(self):
        d=self.example()
        r=self.run_rule(d,"buy_hold_BTC")
        self.assertEqual(len(r["fills"]),1)
        self.assertEqual(r["fills"][0]["debit"],20)
        t=sorted(d["BTC"]);q=(20-.1)/(1+.005)/d["BTC"][t[200]][0]
        self.assertAlmostEqual(r["ending_equity"],80+q*d["BTC"][t[-1]][3]*(1-.005)-.1)
        self.assertAlmostEqual(r["modeled_paid_cost"],20-(20-.1)/(1+.005))
        self.assertEqual(r["end_open_asset"],"BTC")
    def test_positive_trend_target(self):
        h={x:[float(i+100) for i in range(200)] for x in ("BTC","ETH","SOL")}
        self.assertIsNotNone(m.choose("market_guard",None,h))
        self.assertIsNotNone(m.choose("breakout_guard",None,h))
        self.assertIsNotNone(m.choose("breadth_guard",None,h))
    def test_btc_guard_exit(self):
        h={x:[float(i+100) for i in range(200)] for x in ("ETH","SOL")}
        h["BTC"]=[float(300-i) for i in range(200)]
        self.assertIsNone(m.choose("market_guard","ETH",h))
        self.assertIsNone(m.choose("market_guard",None,h))
    def test_two_of_three_breadth(self):
        h={"BTC":[float(100+i) for i in range(200)],"ETH":[float(500-i) for i in range(200)],
           "SOL":[float(500-i) for i in range(200)]}
        self.assertIsNone(m.choose("breadth_guard",None,h))
        h["ETH"]=[float(100+i) for i in range(200)]
        self.assertIsNotNone(m.choose("breadth_guard",None,h))
    def test_breakout_excludes_current(self):
        h={"BTC":[100.]*199+[101.],"ETH":[100.]*200}
        self.assertEqual(m.choose("breakout_guard",None,h),"BTC")
        h["BTC"]=[100.]*199+[99.]
        self.assertIsNone(m.choose("breakout_guard","BTC",h))
    def test_no_future_close_changes_prior_fills(self):
        d=self.example()
        r=self.run_rule(d,"market_guard")
        ts=sorted(d["BTC"])[-2]
        for rows in d.values():
            old=rows[ts];rows[ts]=(old[0],old[1]*3,old[2],old[3]*3,old[4])
        r2=self.run_rule(d,"market_guard")
        self.assertEqual([x for x in r["fills"] if x["date"]<=m.iso(ts)],
                         [x for x in r2["fills"] if x["date"]<=m.iso(ts)])
    def test_open_gap_soft_stop_waits_next_open(self):
        d=self.example(lambda i:100+i*.2 if i<201 else 20.)
        r=self.run_rule(d,"market_guard")
        self.assertTrue(r["soft_lock_triggered"])
        self.assertEqual(r["fills"][0]["date"],m.iso(sorted(d["BTC"])[200]))
        self.assertEqual(r["fills"][1]["date"],m.iso(sorted(d["BTC"])[202]))
        self.assertEqual(r["closed_cycles"],1)
        self.assertLess(r["ending_equity"],100)
        self.assertFalse(r["all_numeric_pass"])
    def test_geometric_identity(self):
        r=self.run_rule(self.example(),"buy_hold_ETH")
        self.assertAlmostEqual((1+r["geometric_daily_net"])**r["days"],1+r["account_net_return"])
    def test_deterministic_bootstrap(self):
        x=[math.log(1.001)]*50
        self.assertAlmostEqual(m.bootstrap_bound(x,7,10,20),.001)
        self.assertAlmostEqual(m.bootstrap_bound(x,30,10,20),.001)
        self.assertIsNone(m.bootstrap_bound(x[:5],7,10,20))
        self.assertEqual(m.bootstrap_bound([.01,-.02]*30,7,8,50),m.bootstrap_bound([.01,-.02]*30,7,8,50))
    def test_incomplete_bar_excluded_and_identity_failure(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);name="BTC-USD"
            meta={"count":2,"observed_at_ms":m.CUTOFF*1000+10,"provider":"api-exchange-coinbase-com","product_id":name,
                "granularity":m.DAY,"next_start":None,"source_url":"https://api.exchange.coinbase.com/products/BTC-USD/candles?x=1",
                "connector_request_id":"test"}
            rows=[{"time":t,"time_iso":m.iso(t)+"T00:00:00Z","open":1,"close":1,"high":2,"low":.5,"volume":1} for t in (m.CUTOFF-m.DAY,m.CUTOFF)]
            (p/(name+".meta.json")).write_text(json.dumps(meta))
            (p/(name+".jsonl")).write_text("\n".join(map(json.dumps,rows)))
            bars,receipt=m.read_asset(p,"BTC",name)
            self.assertEqual(len(bars),1)
            self.assertEqual(receipt["excluded_uncompleted"],1)
            meta["product_id"]="MISMATCH";(p/(name+".meta.json")).write_text(json.dumps(meta))
            with self.assertRaises(ValueError):m.read_asset(p,"BTC",name)
    def test_reject_duplicate_and_bad_ohlc(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);name="BTC-USD"
            meta={"count":2,"observed_at_ms":m.CUTOFF*1000+10,"provider":"api-exchange-coinbase-com","product_id":name,
                "granularity":m.DAY,"next_start":None,"source_url":"https://api.exchange.coinbase.com/products/BTC-USD/candles?x=1",
                "connector_request_id":"test"}
            t=m.CUTOFF-m.DAY;row={"time":t,"time_iso":m.iso(t)+"T00:00:00Z","open":1,"close":1,"high":2,"low":.5,"volume":1}
            (p/(name+".meta.json")).write_text(json.dumps(meta));(p/(name+".jsonl")).write_text(json.dumps(row)+"\n"+json.dumps(row))
            with self.assertRaises(ValueError):m.read_asset(p,"BTC",name)
            meta["count"]=1;(p/(name+".meta.json")).write_text(json.dumps(meta));row["low"]=2;(p/(name+".jsonl")).write_text(json.dumps(row))
            with self.assertRaises(ValueError):m.read_asset(p,"BTC",name)
    def test_protocol_pin_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"p.json";p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"protocol hash"):m.analyze(Path(td),p,reps=1)
if __name__=="__main__":unittest.main()
