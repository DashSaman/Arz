"""Synthetic negative controls for the fixed, offline Spot flow experiment."""
import math
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_four_hour_spot as s
from scripts import strat01_spot_flow as flow


def paired(n=360, start=0):
    def bar(i):
        price = 100 * s.SCALE
        return s.Bar(start+i*60, price, price, price, price, 1000*s.SCALE, 200,
                     100000*s.SCALE, 45000*s.SCALE)
    return {symbol: [bar(i) for i in range(n)] for symbol in flow.SYMBOLS}


class FlowTests(unittest.TestCase):
    def test_pinned_plan_and_private_receipt(self):
        self.assertTrue(s.pinned(flow.PLAN, flow.PLAN_SHA))
        with tempfile.TemporaryDirectory() as work, self.assertRaises(ValueError):
            flow.study(Path(work))

    def test_source_never_defaults_missing_flow_to_zero(self):
        row = [0,"100","100","100","100","1",59999,"100",1,"0.4","40","0"]
        self.assertEqual(s.normalize([row],1000,60,with_flow=True)[0].taker_quote, 40*s.SCALE)
        for k, value in [(7,"0"),(7,"NaN"),(7,"20"),(9,"2"),(10,"101"),(10,None),(10,"0")]:
            with self.subTest(k=k, value=value), self.assertRaises(ValueError):
                s.normalize([row[:k]+[value]+row[k+1:]],1000,60,with_flow=True)

    def test_signal_uses_aggregate_quote_share_and_btc_tie(self):
        m = paired()
        self.assertEqual(flow.signal(m,60), "BTCUSDT")
        btc = m["BTCUSDT"]
        btc[0] = btc[0]._replace(quote=10*btc[0].quote, taker_quote=5*btc[0].quote)
        self.assertEqual(flow.signal(m,60), "ETHUSDT")
        m["ETHUSDT"][59] = m["ETHUSDT"][59]._replace(close=99*s.SCALE)
        self.assertIsNone(flow.signal(m,60))

    def test_causality_and_delayed_entry(self):
        m = paired()
        for key in m:
            for i in range(60, len(m[key])):
                m[key][i] = m[key][i]._replace(taker_quote=m[key][i].quote)
        self.assertEqual(flow.signal(m,60), "BTCUSDT")
        r = flow.account(m, 1)
        self.assertEqual([(x["side"],x["ts"]) for x in r["fills"]], [("buy",3660),("sell",18060)])
        self.assertEqual(r["closed"],1)
        self.assertIsNone(r["daily_geometric"])
        self.assertIsNone(r["sharpe"])
        self.assertEqual(r["days"],0)
        self.assertAlmostEqual(r["end"],80+2*s.net(1,1,1))
        self.assertEqual(r["profit_factor"],0)
        self.assertAlmostEqual(r["post_hoc_fixed_debits"]["frictionless_end"],100)
        self.assertAlmostEqual(r["post_hoc_fixed_debits"]["recomputed_end"],r["end"])

    def test_gaps_duplicates_bad_flow_and_costs_fail(self):
        for edit in ("missing","duplicate","none","excess"):
            m = paired()
            a = m["ETHUSDT"]
            if edit == "missing":
                del a[20]
            elif edit == "duplicate":
                a[20] = a[19]
            else:
                a[20] = a[20]._replace(taker_quote=None if edit=="none" else a[20].quote+1)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                flow.account(m,1)
        for x in (0,True,3):
            with self.assertRaises(ValueError):
                flow.account(paired(),x)

    def test_rejected_buy_uses_previous_completed_volume(self):
        m = paired(120)
        b = m["BTCUSDT"][60]
        m["BTCUSDT"][60] = b._replace(quote=100*s.SCALE,taker_quote=0)
        r = flow.account(m,1)
        self.assertEqual(r["rejections"][0]["reason"], "liquidity_cap")
        self.assertEqual(r["fills"],[])
        self.assertEqual(r["end"],100)

    def test_exit_retry_and_open_inventory(self):
        m = paired(303)
        b = m["BTCUSDT"][300]
        m["BTCUSDT"][300] = b._replace(quote=100*s.SCALE,taker_quote=0)
        r = flow.account(m,2)
        self.assertEqual(r["fills"][-1]["ts"],302*60)
        m = {k:v[:302] for k,v in m.items()}
        r = flow.account(m,2)
        self.assertEqual(r["closed"],0)
        self.assertGreater(r["units"],0)
        self.assertIsNone(r["post_hoc_fixed_debits"])
        self.assertAlmostEqual(r["end"],80+2*s.net(1,1,2))
        self.assertIsNone(r["profit_factor"])

    def test_stop_after_completed_minute_persists_across_midnight(self):
        m = paired(1440*2)
        m["BTCUSDT"][63] = m["BTCUSDT"][63]._replace(low=75*s.SCALE)
        r = flow.account(m,1)
        self.assertEqual(r["halt"], "daily_loss")
        self.assertEqual([x["ts"] for x in r["fills"]],[61*60,65*60])
        self.assertGreater(r["drawdown"],.03)
        self.assertEqual(r["days"],2)
        self.assertAlmostEqual(r["daily_geometric"],math.sqrt(r["end"]/100)-1)

    def test_never_double_deploy_or_reset_at_fold_boundary(self):
        r = flow.account(paired(1440*11),2)
        self.assertEqual(r["closed"],22)
        self.assertEqual(r["folds"][1]["initial"],r["folds"][0]["end"])
        self.assertEqual(r["days"],11)
        self.assertEqual(r["corrected_lower"],{"7":None,"30":None})
        self.assertTrue(all(f["asset"]=="BTCUSDT" for f in r["fills"]))
        self.assertTrue(all(f["debit"]<=20.000001 for f in r["fills"] if f["side"]=="buy"))
        self.assertEqual(r["paper_days"],0)

    def test_idle_days_have_no_artificial_trades(self):
        m = paired(1440)
        for seq in m.values():
            seq[:] = [b._replace(taker_quote=b.quote) for b in seq]
        r = flow.account(m,1)
        self.assertEqual((r["days"],r["closed"],r["end"],r["daily_geometric"]),(1,0,100,0))
        self.assertIsNone(r["profit_factor"])
        self.assertFalse(r["qualified"])

    def test_partial_sale_preserves_basis_and_disables_single_fill_check(self):
        m = paired(303)
        for i in (301,302):
            bar = m["BTCUSDT"][i]
            price = 140*s.SCALE
            m["BTCUSDT"][i] = bar._replace(open=price,low=price,close=price,high=price)
        r = flow.account(m,1)
        self.assertEqual([x["side"] for x in r["fills"]],["buy","sell","sell"])
        self.assertTrue(all(5-1e-9 <= x["notional"] <= 25+1e-9 for x in r["fills"]))
        self.assertEqual(r["closed"],1)
        self.assertAlmostEqual(r["end"],80+2*s.net(1.4,1,1))
        self.assertIsNone(r["post_hoc_fixed_debits"])

    def test_missing_day_cannot_be_credited_or_bootstrapped(self):
        with self.assertRaises(ValueError):
            flow.time_metrics(0,2*86400,[101])
        m = flow.time_metrics(60,86460,[101])
        self.assertIsNone(m["daily_geometric"])
        self.assertEqual(m["days"],0)
        self.assertIsNone(m["corrected_lower"]["7"])

    def test_out_of_hours_and_censored_signals(self):
        self.assertIsNone(flow.signal(paired(60,start=19*3600),60))
        r = flow.account(paired(61),1)
        self.assertEqual(r["signals"][-1]["state"],"UNOBSERVED_ENTRY")
        self.assertEqual(r["fills"],[])

    def test_changing_future_flow_and_prices_cannot_change_existing_fills(self):
        original = paired(640)
        changed = paired(640)
        for seq in changed.values():
            seq[302:] = [x._replace(taker_quote=x.quote, high=130*s.SCALE,
                                    close=130*s.SCALE) for x in seq[302:]]
        old = flow.account(original,2)
        new = flow.account(changed,2)
        self.assertEqual(old["fills"][:2],new["fills"][:2])
        self.assertGreater(len(old["fills"]),len(new["fills"]))
