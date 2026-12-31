"""Synthetic offline tests only; no Toobit API/account/network requests."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import unittest
from arz import toobit_spot_evidence as m
from arz import spot_book_model as g

T=1_798_423_200_000//m.BAR_MS*m.BAR_MS
H="a"*64

def encoded(o):return json.dumps(o,sort_keys=True,separators=(",",":"))

def art(o,url,at):
    s=encoded(o);return {"body_utf8":s,"sha256":hashlib.sha256(s.encode()).hexdigest(),"source_url":url,"request_sent_at_ms":at,"response_received_at_ms":at+100,"http_status":200}


def filters():return [{"filterType":"PRICE_FILTER","minPrice":"0.01","maxPrice":"999999","tickSize":"0.01"},
 {"filterType":"LOT_SIZE","minQty":"0.001","maxQty":"2000","stepSize":"0.001"},{"filterType":"MIN_NOTIONAL","minNotional":"10"},
 {"filterType":"TRADE_AMOUNT","minAmount":"10","maxAmount":"1000000","minBuyPrice":"0.01"},
 {"filterType":"MARKET_TRADING","buyPriceUpRate":"0.1","sellPriceDownRate":"0.1"},
 {"filterType":"OPEN_QUOTE","noAllowMarketStartTime":"0","noAllowMarketEndTime":"0","limitOrderStartTime":"0","limitOrderEndTime":"0","limitMinPrice":"0","limitMaxPrice":"0"}]


def info(at):return {"timezone":"UTC","serverTime":str(at+50),"symbols":[{"symbol":"ETHUSDT","symbolName":"ETHUSDT","baseAsset":"ETH","quoteAsset":"USDT","status":"TRADING","baseAssetPrecision":"0.000001","quotePrecision":"0.01","isAggregate":False,"allowMargin":True,"filters":filters()}],"contracts":[]}


def book(at):return {"t":at+20,"b":[["1998.00","0.1"],["1999.00","0.005"]],"a":[["2001.00","0.1"],["2000.00","0.004"]]}


def leg(at=T+60_000):return {"rules":art(info(at-1000),m.EXCHANGE,at-1000),"book":art(book(at),m.depth_url("ETHUSDT"),at),"signal":None}


def evidence():return {"schema":"ARZ_TOOBIT_SPOT_BOOK_DIAGNOSTIC_V1","profile":"SYNTHETIC_TEST_ONLY","mode":"STATIC_SNAPSHOT_DIAGNOSTIC","symbol":"ETHUSDT","base_asset":"ETH","quote_asset":"USDT","budget_quote":"20","buy":leg(),"sell":None}


def update(e,which,fn,side="buy"):
    a=e[side][which];v=json.loads(a["body_utf8"]);fn(v);a["body_utf8"]=encoded(v);a["sha256"]=hashlib.sha256(a["body_utf8"].encode()).hexdigest()


def fs(key):return lambda x:x["symbols"][0]["filters"][key]


def causal():
    d=evidence();d["mode"]="CAUSAL_TWO_BOOK_DIAGNOSTIC";d["sell"]=leg(T+m.BAR_MS+60_000)
    for side,at in (("buy",T),("sell",T+m.BAR_MS)):
        d[side]["signal"]={"schema":"ARZ_TOOBIT_SPOT_SIGNAL_DIAGNOSTIC_V1","symbol":"ETHUSDT","side":side.upper(),"bar_closed_ms":at,"first_seen_ms":at,"strategy_sha256":H,"bar_source_sha256":H,"decision_source_sha256":H}
    return d


class Cases(unittest.TestCase):
    def test_static_hypothetical_spread_fee_depth(self):
        o=m.assess(evidence());self.assertEqual(o["financial_decision"],"NO-GO");self.assertEqual(o["venue_activation"],"DISABLED")
        self.assertIsNone(o["actual_total_cost_quote"]);self.assertIsNone(o["actual_taker_fee_rate"]);self.assertIsNone(o["actual_net_pnl_quote"])
        self.assertEqual(o["buy_evidence"]["spread"]["absolute_spread_quote_per_base"]["fraction"],"1")
        f=o["scenarios"][0];self.assertEqual(f["buy"]["filled_base_quantity_assumed"]["fraction"],"9/1000")
        self.assertEqual(f["buy"]["depth_levels_consumed"],2);self.assertEqual(f["sell"]["depth_levels_consumed"],2)
        self.assertEqual(Fraction(f["hypothetical_quote_cash_delta_after_modeled_commissions_not_all_costs"]["fraction"]),Fraction(-7,100))
        self.assertIsNone(f["net_after_all_costs"]);self.assertTrue(f["spread_and_depth_embedded_in_gross_not_readded"])
        self.assertFalse(o["api_zero_fee_promotion_applies"]);self.assertEqual(f["rate_buy_fraction"],"1/1000")
        self.assertIn("MANUAL_PROMOTIONAL",o["scenarios"][-1]["name"])

    def test_base_buy_fee_and_dust_not_valued(self):
        f=m.assess(evidence())["scenarios"][1]
        self.assertEqual(f["buy_fee_asset_assumption"],"BASE")
        self.assertGreater(Fraction(f["remaining_base_dust_unvalued"]["fraction"]),0)
        self.assertLess(Fraction(f["sell"]["filled_base_quantity_assumed"]["fraction"]),Fraction(f["buy"]["filled_base_quantity_assumed"]["fraction"]))

    def test_double_fee_is_not_all_cost_stress(self):
        out=m.assess(evidence()); self.assertTrue(out["double_fee_only_not_double_all_in_cost"])
        self.assertEqual(out["scenarios"][2]["rate_buy_fraction"],"1/500");self.assertFalse(out["compound_profit_verified"])

    def test_sell_base_fee_reserved_before_walking_bids(self):
        result=m.assess(causal())
        alternatives=[s for s in result["scenarios"] if s.get("sell_fee_asset_assumption")=="BASE"]
        self.assertEqual(len(alternatives),4)
        for s in alternatives:
            bought=Fraction(s["buy"]["quoted_shadow_base_after_assumed_buy_fee"]["fraction"])
            sold=Fraction(s["sell"]["filled_base_quantity_assumed"]["fraction"])
            paid=Fraction(s["sell"]["modeled_base_commission"]["fraction"])
            residual=Fraction(s["remaining_base_dust_unvalued"]["fraction"])
            self.assertEqual(bought,sold+paid+residual)
            self.assertEqual(sold,Fraction(8,1000))
            self.assertEqual(paid,sold*Fraction(s["rate_sell_fraction"]))
            self.assertEqual(s["sell"]["modeled_quote_commission"]["fraction"],"0")
            self.assertIsNone(s["net_after_all_costs"])

    def test_sell_fee_reserve_rejects_below_minimum(self):
        e=causal()
        update(e,"rules",lambda x:fs(2)(x).update(minNotional="16"),side="sell")
        out=m.assess(e)
        self.assertEqual(out["scenarios"][0]["status"],"CONDITIONAL_ONLY")
        rows=[s for s in out["scenarios"] if "SELL_BASE" in s["name"]]
        self.assertEqual(len(rows),4)
        self.assertTrue(all(s["reason"]=="ORDER_NOTIONAL_FILTER_FAIL" for s in rows))

    def test_base_commission_rounds_up_at_sell_precision(self):
        e=causal()
        update(e,"rules",lambda doc:doc["symbols"][0].update(baseAssetPrecision="0.0001"),side="sell")
        scenario=next(row for row in m.assess(e)["scenarios"]
                      if row["name"]=="HYPOTHETICAL_SELL_BASE_BUY_BASE_10BPS")
        self.assertEqual(scenario["sell"]["modeled_base_commission"]["fraction"],"1/10000")
        self.assertEqual(scenario["remaining_base_dust_unvalued"]["fraction"],"891/1000000")

    def test_later_book_must_not_predate_its_rules(self):
        e=causal()
        update(e,"book",lambda x:x.update(t=T+60_000))
        e["buy"]["book"]["request_sent_at_ms"]=T+61000
        e["buy"]["book"]["response_received_at_ms"]=T+61100
        e["buy"]["rules"]=art(info(T+60600),m.EXCHANGE,T+60600)
        with self.assertRaisesRegex(g.ModelError,"BOOK_PREDATES_OBSERVED_RULES"):
            m.assess(e)

    def test_basic_min_notional_filter(self):
        e=evidence();update(e,"rules",lambda x:fs(2)(x).update(minNotional="20"));o=m.assess(e)
        self.assertTrue(all(s["status"].startswith("UNMODELABLE") for s in o["scenarios"]))

    def test_trade_amount_min_filter(self):
        e=evidence();update(e,"rules",lambda x:fs(3)(x).update(minAmount="19"));o=m.assess(e)
        self.assertTrue(all(s["reason"]=="ORDER_NOTIONAL_FILTER_FAIL" for s in o["scenarios"]))

    def test_trade_amount_max_filter(self):
        e=evidence();update(e,"rules",lambda x:fs(3)(x).update(maxAmount="10"));o=m.assess(e)
        self.assertTrue(all(s["status"].startswith("UNMODELABLE") for s in o["scenarios"]))

    def test_no_buy_depth_not_partial(self):
        e=evidence();update(e,"book",lambda b:b.update(a=[["2000.00","0.004"]]));o=m.assess(e)
        self.assertTrue(all(s["status"].startswith("UNMODELABLE") for s in o["scenarios"]))

    def test_no_sell_depth_not_partial(self):
        e=evidence();update(e,"book",lambda b:b.update(b=[["1999.00","0.004"]]));o=m.assess(e)
        self.assertTrue(all(s["reason"]=="INSUFFICIENT_DISPLAYED_DEPTH" for s in o["scenarios"]))

    def test_duplicate_book_prices(self):
        e=evidence();update(e,"book",lambda b:b["b"].append(b["b"][0]))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_locked_or_crossed_book(self):
        for p in ("2000.00","2002.00"):
            e=evidence();update(e,"book",lambda b:b.update(b=[[p,"0.1"]]))
            with self.assertRaises(g.ModelError):m.assess(e)

    def test_off_tick_price(self):
        e=evidence();update(e,"book",lambda b:b["b"][0].__setitem__(0,"1998.005"))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_off_lot_quantity(self):
        e=evidence();update(e,"book",lambda b:b["b"][0].__setitem__(1,"0.0005"))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_zero_and_nonfinite_book_quantities(self):
        for v in ("0","NaN","1e3","-1",1.0):
            e=evidence();update(e,"book",lambda b:b["b"][0].__setitem__(1,v))
            with self.assertRaises(g.ModelError):m.assess(e)

    def test_wrong_market_or_status(self):
        for k,v in (("status","HALT"),("baseAsset","WETH"),("quoteAsset","USDC"),("isAggregate",True),("contractMultiplier","1")):
            e=evidence();update(e,"rules",lambda x:x["symbols"][0].update({k:v}))
            with self.assertRaises(g.ModelError):m.assess(e)

    def test_derivative_rejected_in_envelope(self):
        e=evidence();e["symbol"]="BTC-SWAP-USDTUSDT";e["base_asset"]="BTC-SWAP-USDT"
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_missing_and_unknown_filters_rejected(self):
        e=evidence();update(e,"rules",lambda x:x["symbols"][0]["filters"].pop(2))
        with self.assertRaises(g.ModelError):m.assess(e)
        e=evidence();update(e,"rules",lambda x:x["symbols"][0]["filters"].append({"filterType":"UNKNOWN"}))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_disabled_market_window(self):
        e=evidence();update(e,"rules",lambda x:fs(5)(x).update(noAllowMarketStartTime=str(T+50_000),noAllowMarketEndTime=str(T+90_000)))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_stale_depth(self):
        e=evidence();update(e,"book",lambda b:b.update(t=T+55_000))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_future_depth(self):
        e=evidence();update(e,"book",lambda b:b.update(t=T+61_000))
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_stale_or_future_rules(self):
        for t in (T-300_000,T+60_100):
            e=evidence();e["buy"]["rules"]=art(info(t),m.EXCHANGE,t)
            with self.assertRaises(g.ModelError):m.assess(e)

    def test_wrong_digest_url_status(self):
        for k,v in (("sha256","a"*64),("source_url","https://unrelated.invalid"),("http_status",429),("response_received_at_ms",T+63_000)):
            e=evidence();e["buy"]["book"][k]=v
            with self.assertRaises(g.ModelError):m.assess(e)

    def test_duplicate_json_rejected(self):
        with self.assertRaises(g.ModelError):m.strict_json('{"a":1,"a":2}')

    def test_no_access_flag_override(self):
        e=evidence();e["venue_activation"]=True
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_signal_claim_causal_pair_stays_unverified(self):
        o=m.assess(causal());self.assertFalse(o["causal_signal_claim_proven"]);self.assertFalse(o["provider_provenance_or_clock_independently_authenticated"])
        self.assertIsNone(o["actual_net_pnl_quote"]);self.assertEqual(o["venue_activation"],"DISABLED")

    def test_early_follower_book_rejected(self):
        e=causal();e["buy"]=leg(T+59_000)|{"signal":e["buy"]["signal"]}
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_late_follower_book_rejected(self):
        e=causal();e["buy"]=leg(T+90_000)|{"signal":e["buy"]["signal"]}
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_same_signal_or_changed_strategy_rejected(self):
        e=causal();e["sell"]["signal"]["strategy_sha256"]="b"*64
        with self.assertRaises(g.ModelError):m.assess(e)
        e=causal();e["sell"]["signal"]["bar_closed_ms"]=T
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_static_requires_single_snapshot_no_signal(self):
        e=evidence();e["sell"]=leg()
        with self.assertRaises(g.ModelError):m.assess(e)

    def test_manual_fee_never_api(self):
        o=m.assess(evidence());self.assertFalse(o["actual_api_trading_approval_verified"]);self.assertFalse(o["api_zero_fee_promotion_applies"])
        self.assertEqual(o["public_approved_api_fixed_maker_rate_fraction"],"3/4000")
        self.assertEqual(o["public_approved_api_fixed_taker_rate_fraction"],"1/1000")
        self.assertEqual(o["scenarios"][-1]["rate_buy_fraction"],"0")
        self.assertTrue(o["zero_fee_sensitivity_is_manual_only_not_bot_baseline"])

    def test_invalid_budget_rejected_before_scenarios(self):
        for b in ("0","100.01","20.001"):
            e=evidence();e["budget_quote"]=b
            with self.assertRaises(g.ModelError):m.assess(e)

    def test_existing_tradebook_data_untrusted_even_profile(self):
        e=evidence();e["profile"]="LOCAL_RETAINED_PUBLIC_UNAUTHENTICATED";o=m.assess(e)
        self.assertFalse(o["provider_provenance_or_clock_independently_authenticated"]);self.assertFalse(o["account_or_region_eligibility_verified"])

if __name__=="__main__":unittest.main()
