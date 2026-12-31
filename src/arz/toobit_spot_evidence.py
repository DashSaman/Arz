"""Offline Toobit documented spot-data schema adapter. No network client.

This component neither establishes current platform access eligibility nor
proves response authenticity, account fee tier, market-order acceptance or
any profit. Activation always disabled, including with consistent evidence.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import re

from arz.spot_book_model import Rules, ModelError, require, number, aligned, MAX_RESEARCH_BUDGET, make_book, paired_taker, exact

ORIGIN="https://api.toobit.com"
EXCHANGE=ORIGIN+"/api/v1/exchangeInfo"
TERMS="https://www.toobit.com/en-US/support/terms-of-service"
PROFILE={"SYNTHETIC_TEST_ONLY","LOCAL_RETAINED_PUBLIC_UNAUTHENTICATED"}
MAX_JSON=8*1024*1024
MAX_RTT_MS=2_000
MAX_DEPTH_AGE_MS=3_000
MAX_RULE_AGE_MS=300_000
BAR_MS=14_400_000
FOLLOWER_MIN_MS=60_000
FOLLOWER_MAX_MS=90_000
FILTERS={"PRICE_FILTER","LOT_SIZE","MIN_NOTIONAL","TRADE_AMOUNT","LIMIT_TRADING","MARKET_TRADING","OPEN_QUOTE"}
ART_FIELDS={"body_utf8","sha256","source_url","request_sent_at_ms","response_received_at_ms","http_status"}
SIG_FIELDS={"schema","symbol","side","bar_closed_ms","first_seen_ms","strategy_sha256","bar_source_sha256","decision_source_sha256"}


def strict_json(raw):
    require(type(raw) is str and len(raw)<=MAX_JSON,"JSON_SIZE_OR_TYPE")
    def pairs(xs):
        d={}
        for k,v in xs:
            require(k not in d,"DUPLICATE_JSON_FIELD");d[k]=v
        return d
    def no_float(_):raise ModelError("UNSUPPORTED_JSON_FLOAT_OR_CONSTANT")
    try:return json.loads(raw,object_pairs_hook=pairs,parse_float=no_float,parse_constant=no_float)
    except (ValueError,TypeError,RecursionError) as e:raise ModelError("INVALID_STRICT_JSON") from e


def fields(x,k,label):require(type(x) is dict and set(x)==set(k),label+"_SCHEMA_MISMATCH")


def sha(x):
    require(type(x) is str and re.fullmatch(r"[0-9a-f]{64}",x) and x!="0"*64,"INVALID_SOURCE_DIGEST");return x


def time_ms(x):
    require(type(x) is int and 1_500_000_000_000<=x<=4_102_444_800_000,"INVALID_UTC_MILLISECONDS");return x


def venue_time(x):
    if type(x) is str:
        require(re.fullmatch(r"[1-9][0-9]{12}",x) is not None,"INVALID_VENUE_TIME");x=int(x)
    return time_ms(x)


def identity(symbol,base,quote):
    require(type(base) is str and re.fullmatch(r"[A-Z0-9]{2,20}",base) and base!="USDT" and quote=="USDT" and symbol==base+quote,
            "SPOT_USDT_IDENTITY_REQUIRED")


def depth_url(symbol):return ORIGIN+"/quote/v1/depth?symbol="+symbol+"&limit=100"


def artifact(a,expected_url):
    fields(a,ART_FIELDS,"ARTIFACT");d=sha(a["sha256"])
    raw=a["body_utf8"];require(type(raw) is str and len(raw)<=MAX_JSON,"ARTIFACT_BODY_SIZE")
    try:actual=hashlib.sha256(raw.encode("utf-8")).hexdigest()
    except UnicodeError as e:raise ModelError("INVALID_UTF8_BODY") from e
    require(d==actual,"RESPONSE_DIGEST_MISMATCH")
    require(a["source_url"]==expected_url and type(a["http_status"]) is int and a["http_status"]==200,"WRONG_PUBLIC_SOURCE_OR_HTTP_STATUS")
    sent,seen=time_ms(a["request_sent_at_ms"]),time_ms(a["response_received_at_ms"])
    require(0<=seen-sent<=MAX_RTT_MS,"REQUEST_TIME_OR_RTT_INVALID")
    return strict_json(raw),sent,seen,d


def market_rules(raw,symbol,base,quote):
    require(type(raw) is dict and raw.get("timezone")=="UTC" and type(raw.get("symbols")) is list,"EXCHANGE_INFO_SCHEMA")
    candidates=[x for x in raw["symbols"] if type(x) is dict and x.get("symbol")==symbol]
    require(len(candidates)==1,"EXACT_SPOT_SYMBOL_NOT_UNIQUE_OR_ABSENT")
    row=candidates[0]
    require(row.get("baseAsset")==base and row.get("quoteAsset")==quote and row.get("status")=="TRADING", "MARKET_NOT_ACTIVE_SPOT_IDENTITY")
    require(row.get("isAggregate") is False and not any(k in row for k in ("contractMultiplier","underlying","settleCoin","marginToken","inverse","riskLimits")),"AGGREGATE_OR_DERIVATIVE_NOT_SUPPORTED")
    # Margin capability of the instrument is irrelevant: only spot public
    # symbol and book math; no borrow, leverage, short, margin or account call.
    rawfilters=row.get("filters");require(type(rawfilters) is list,"MISSING_MARKET_FILTERS")
    fil={}
    for x in rawfilters:
        require(type(x) is dict and x.get("filterType") in FILTERS and x["filterType"] not in fil,"DUPLICATE_OR_UNKNOWN_MARKET_FILTER")
        fil[x["filterType"]]=x
    require({"PRICE_FILTER","LOT_SIZE","MIN_NOTIONAL","TRADE_AMOUNT"}<=set(fil),"MISSING_BASIC_MARKET_FILTER")
    p,l,n,t=(fil[k] for k in ("PRICE_FILTER","LOT_SIZE","MIN_NOTIONAL","TRADE_AMOUNT"))
    fields(p,{"filterType","minPrice","maxPrice","tickSize"},"PRICE_FILTER")
    fields(l,{"filterType","minQty","maxQty","stepSize"},"LOT_SIZE")
    fields(n,{"filterType","minNotional"},"MIN_NOTIONAL")
    fields(t,{"filterType","minAmount","maxAmount","minBuyPrice"},"TRADE_AMOUNT")
    market=fil.get("MARKET_TRADING"); up=down=None
    if market is not None:
        fields(market,{"filterType","buyPriceUpRate","sellPriceDownRate"},"MARKET_TRADING")
        up,down=number(market["buyPriceUpRate"]),number(market["sellPriceDownRate"])
    openq=fil.get("OPEN_QUOTE"); market_disabled=None
    if openq is not None:
        fields(openq,{"filterType","noAllowMarketStartTime","noAllowMarketEndTime","limitOrderStartTime","limitOrderEndTime","limitMinPrice","limitMaxPrice"},"OPEN_QUOTE")
        def possibly_disabled_timestamp(s):
            require(type(s) is str and re.fullmatch(r"0|[1-9][0-9]{12}",s),"INVALID_OPEN_QUOTE_TIME")
            return int(s)
        start=possibly_disabled_timestamp(openq["noAllowMarketStartTime"]);end=possibly_disabled_timestamp(openq["noAllowMarketEndTime"])
        require((start==0 and end==0) or (start>0 and end>=start),"AMBIGUOUS_MARKET_DISABLED_SCHEDULE")
        market_disabled=(start,end)
        # Limit order times/limits exist, but no maker/order simulation here.
        for key in ("limitOrderStartTime","limitOrderEndTime"):possibly_disabled_timestamp(openq[key])
        for key in ("limitMinPrice","limitMaxPrice"):number(openq[key])
    rules=Rules(symbol,base,quote,number(p["minPrice"]),number(p["maxPrice"]),number(p["tickSize"]),number(l["minQty"]),number(l["maxQty"]),number(l["stepSize"]),
              max(number(n["minNotional"]),number(t["minAmount"])),number(t["maxAmount"]),number(t["minBuyPrice"]),number(row["baseAssetPrecision"]),number(row["quotePrecision"]),
              up,down,market_disabled is not None)
    return rules,market_disabled,sorted(fil)


def _signal(x,symbol,side):
    fields(x,SIG_FIELDS,"SIGNAL")
    require(x["schema"]=="ARZ_TOOBIT_SPOT_SIGNAL_DIAGNOSTIC_V1" and x["symbol"]==symbol and x["side"]==side,"WRONG_SIGNAL_ROUTE")
    closed,seen=time_ms(x["bar_closed_ms"]),time_ms(x["first_seen_ms"])
    require(closed%BAR_MS==0 and closed<=seen<=closed+3_600_000,"NONCAUSAL_OR_LATE_COMPLETED_BAR_SIGNAL")
    for k in ("strategy_sha256","bar_source_sha256","decision_source_sha256"):sha(x[k])
    return x


def leg(legdata,symbol,base,quote,side,mode):
    fields(legdata,{"rules","book","signal"},"LEG")
    info,isnt,ise,ih=artifact(legdata["rules"],EXCHANGE);st=venue_time(info.get("serverTime"))
    require(isnt<=st<=ise,"EXCHANGE_INFO_SERVER_TIME_OUTSIDE_REQUEST")
    rules,disabled,filter_types=market_rules(info,symbol,base,quote)
    book,bs,be,bh=artifact(legdata["book"],depth_url(symbol))
    require(ise<=bs<=ise+MAX_RULE_AGE_MS and be-st<=MAX_RULE_AGE_MS,"STALE_OR_FUTURE_MARKET_RULES")
    require(type(book) is dict and (set(book)=={"t","b","a"} or set(book)=={"t","b","a","s"} and book["s"]==symbol),"DEPTH_RESPONSE_SCHEMA_OR_SYMBOL")
    bt=venue_time(book["t"]);require(0<=be-bt<=MAX_DEPTH_AGE_MS,"STALE_OR_FUTURE_BOOK")
    require(bt>=ise,"BOOK_PREDATES_OBSERVED_RULES")
    if disabled is not None and disabled!=(0,0):require(not disabled[0]<=bt<=disabled[1],"MARKET_ORDERS_DISABLED_AT_BOOK_TIME")
    model=make_book(rules,book["b"],book["a"])
    signal=legdata["signal"]
    if mode=="STATIC_SNAPSHOT_DIAGNOSTIC":require(signal is None,"STATIC_DIAGNOSTIC_HAS_UNEXPECTED_SIGNAL")
    else:
        signal=_signal(signal,symbol,side);seen=signal["first_seen_ms"]
        require(seen+FOLLOWER_MIN_MS<=bs<=be<=seen+FOLLOWER_MAX_MS and seen+FOLLOWER_MIN_MS<=bt<=be,
                "NOT_A_CAUSAL_PLUS60_TO90S_BOOK")
    return model,{"rules_body_sha256":ih,"book_body_sha256":bh,"rules_source_url":EXCHANGE,"book_source_url":depth_url(symbol),
                  "rules_server_time_ms":st,"book_matching_time_ms":bt,"book_request_sent_ms":bs,"book_received_ms":be,
                  "book_latency_ms":be-bs,"book_age_at_receipt_ms":be-bt,"filters_present":filter_types,
                  "effective_min_notional_quote":exact(rules.min_notional),"max_notional_quote":exact(rules.max_notional),
                  "min_base_quantity":exact(rules.minimum_qty),"max_base_quantity":exact(rules.maximum_qty),"qty_step":exact(rules.qty_step),"tick_size":exact(rules.tick),
                  "market_price_band_latest_trade_reference_unverified":True,"market_restriction_schedule_if_present":list(disabled) if disabled is not None else None,
                  "spread":model.spread(),"signal_claim_unattested":signal}


def assess(e):
    fields(e,{"schema","profile","mode","symbol","base_asset","quote_asset","budget_quote","buy","sell"},"EVIDENCE")
    require(e["schema"]=="ARZ_TOOBIT_SPOT_BOOK_DIAGNOSTIC_V1" and type(e["profile"]) is str and e["profile"] in PROFILE,"UNAPPROVED_PROFILE")
    mode=e["mode"];require(mode in ("STATIC_SNAPSHOT_DIAGNOSTIC","CAUSAL_TWO_BOOK_DIAGNOSTIC"),"INVALID_MODE")
    sym,base,quote=e["symbol"],e["base_asset"],e["quote_asset"];identity(sym,base,quote)
    budget=number(e["budget_quote"])
    buy,b=leg(e["buy"],sym,base,quote,"BUY",mode)
    require(0<budget<=MAX_RESEARCH_BUDGET and aligned(budget,buy.rules.quote_quantum),"INVALID_OR_UNALIGNED_RESEARCH_BUDGET")
    if mode=="STATIC_SNAPSHOT_DIAGNOSTIC":
        require(e["sell"] is None,"STATIC_MODE_MUST_NOT_HAVE_SECOND_BOOK");sell,s=buy,b
    else:
        sell,s=leg(e["sell"],sym,base,quote,"SELL",mode)
        a,z=b["signal_claim_unattested"],s["signal_claim_unattested"]
        require(a["strategy_sha256"]==z["strategy_sha256"] and a["bar_closed_ms"]<z["bar_closed_ms"] and b["book_received_ms"]<=z["first_seen_ms"]
                and b["book_matching_time_ms"]<s["book_matching_time_ms"] and b["book_body_sha256"]!=s["book_body_sha256"],"NONCAUSAL_OR_STRATEGY_MISMATCHED_SELL")
    scenarios=[]
    modes=[("APPROVED_API_PUBLISHED_TAKER_QUOTE_FEE_HYPOTHESIS",Fraction(1,1000),"QUOTE"),
           ("APPROVED_API_PUBLISHED_TAKER_BUY_BASE_FEE_HYPOTHESIS",Fraction(1,1000),"BASE"),
           ("DOUBLE_MODELED_API_TAKER_FEE_ONLY_QUOTE",Fraction(1,500),"QUOTE"),
           ("DOUBLE_MODELED_API_TAKER_FEE_ONLY_BUY_BASE",Fraction(1,500),"BASE")]
    combinations=[(name,rate,asset,"QUOTE") for name,rate,asset in modes]
    combinations.extend(("HYPOTHETICAL_SELL_BASE_BUY_"+asset+"_"+str(rate*10000)+"BPS",
                         rate,asset,"BASE") for _,rate,asset in modes)
    combinations.append(("MANUAL_PROMOTIONAL_ZERO_FEE_SENSITIVITY_NOT_API",Fraction(0),"QUOTE","QUOTE"))
    for name,rate,fee_asset,sell_asset in combinations:
        try:scenario=paired_taker(buy,sell,budget,rate,rate,fee_asset,sell_asset);scenario["status"]="CONDITIONAL_ONLY"
        except ModelError as exc:scenario={"status":"UNMODELABLE_BASIC_FILTER_DEPTH_OR_BUDGET","reason":str(exc),"net_after_all_costs":None,"fill_verified":False}
        scenarios.append({"name":name,**scenario})
    return {"schema":"ARZ_TOOBIT_SPOT_BOOK_DIAGNOSTIC_RESULT_V1","classification":"OFFLINE_SCHEMA_EVIDENCE_AND_HYPOTHETICAL_BOOK_WALK_NOT_TRADING",
            "profile":e["profile"],"mode":mode,"symbol":sym,"base_asset":base,"quote_asset":quote,"budget_quote":exact(budget),
            "buy_evidence":b,"sell_evidence":None if mode=="STATIC_SNAPSHOT_DIAGNOSTIC" else s,
            "source_bytes_digest_validated":True,"provider_provenance_or_clock_independently_authenticated":False,
            "static_book_not_a_backtest_return":mode=="STATIC_SNAPSHOT_DIAGNOSTIC","causal_signal_claim_proven":False,
            "fee_policy_source":"https://www.toobit.com/support/spot-trading-fees-faqs", "public_standard_vip0_maker_rate_fraction":"3/4000",
            "public_standard_vip0_taker_rate_fraction":"1/1000","public_promotion_eligible_pair_fee_rate_fraction":"0",
            "campaign_source":"https://www.toobit.com/en-US/announcement/enjoy-0-maker-and-taker-fees-on-spot-pairs",
            "campaign_extension_source":"https://www.toobit.com/en-US/blog/zero-fee-spot-trading-stays-on-toobit-into-2027",
            "campaign_end_utc_date":"2027-03-26","public_approved_api_fixed_maker_rate_fraction":"3/4000",
            "public_approved_api_fixed_taker_rate_fraction":"1/1000","api_zero_fee_promotion_applies":False,
            "actual_api_trading_approval_verified":False,"zero_fee_sensitivity_is_manual_only_not_bot_baseline":True,
            "selected_pair_promotion_and_account_eligibility_verified":False,"actual_maker_fee_rate":None,"actual_taker_fee_rate":None,"actual_fee_asset":None,
            "maker_execution_modeled":False,"maker_queue_or_fill_evidence":False,"immediate_book_walk_taker_only":True,
            "scenarios":scenarios,"double_fee_only_not_double_all_in_cost":True,"full_market_order_rules_verified":False,
            "actual_total_cost_quote":None,"actual_net_pnl_quote":None,"compound_profit_verified":False,
            "additional_unknown_costs":["actual_account_commission_tier_asset_precision","post_observation_depth_changes_slippage_rejects","deposits_withdrawals_network_conversion","custody_operational_and_other_charges"],
            "account_or_region_eligibility_verified":False,"terms_source":TERMS,"regional_terms_review_status":"RESTRICTED_REGIONS_INCLUDE_EUROPE_AND_IRAN_CURRENT_ELIGIBILITY_UNKNOWN",
            "network_access_performed":False,"financial_decision":"NO-GO","authorized_capital_quote":0,"live_trading":"DISABLED","venue_activation":"DISABLED"}
