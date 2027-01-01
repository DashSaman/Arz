#!/usr/bin/env python3
"""Offline reconciliation of SANITIZED user-supplied spot fills; never auth or trade.

This is a deliberately narrow local-normalized schema, not a Toobit API schema.
No raw export or personal data is emitted. Local arithmetic is not authentication.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D, localcontext
import hashlib
import json
import os
from pathlib import Path
import re
import stat

REV = 1
MAX_BYTES = 16_000_000
MAX_CYCLES = 1000
MAX_LEG_FILLS = 1000
H = re.compile(r"[a-f0-9]{64}")
N = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12})?")
T = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
SUPPORTED = {"BTC/USDT":("BTC","USDT"), "ETH/USDT":("ETH","USDT")}
ANCILLARY = ("failed_attempt_fee", "conversion", "transfer", "withdrawal", "other_allocated")
ZERO = D(0)

class Invalid(ValueError): pass

def req(cond, code):
    if not cond: raise Invalid(code)

def sha(b): return hashlib.sha256(b).hexdigest()

def hex_digest(x):
    req(type(x) is str and H.fullmatch(x) is not None, "INVALID_DIGEST")
    return x

def obj(x, keys, code):
    req(type(x) is dict and set(x)==set(keys), code)
    return x

def decimal(x, positive=False):
    req(type(x) is str and N.fullmatch(x) is not None, "INVALID_OR_UNKNOWN_DECIMAL")
    v=D(x)
    req(not positive or v>0, "NONPOSITIVE_AMOUNT")
    return v

def utc(x):
    req(type(x) is str and T.fullmatch(x) is not None, "INVALID_UTC")
    return datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)

def fmt(x):
    # All operations are finite decimal arithmetic. Keep exact results, no float rounding.
    if not x: return "0"
    return format(x,"f")

def load_raw(path):
    # A user-provided local file only; no URI, fetching, or copying.
    path=Path(path)
    st=path.lstat()
    req(stat.S_ISREG(st.st_mode) and not path.is_symlink() and 0<st.st_size<=MAX_BYTES,"INVALID_LOCAL_FILE")
    # On platforms with O_NOFOLLOW, refuse symlink replacement atomically.
    fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0))
    with os.fdopen(fd,"rb") as f:
        opened=os.fstat(f.fileno())
        req(stat.S_ISREG(opened.st_mode) and (opened.st_dev,opened.st_ino)==(st.st_dev,st.st_ino),"LOCAL_FILE_CHANGED")
        b=f.read(MAX_BYTES+1)
    req(0<len(b)<=MAX_BYTES and len(b)==opened.st_size,"FILE_SIZE_INVALID")
    return b

def strict(raw):
    def pairs(xs):
        y={}
        for k,v in xs:
            req(k not in y,"DUPLICATE_JSON_KEY")
            y[k]=v
        return y
    def bad(_): raise Invalid("NONFINITE_JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def leg(x, side, base, quote, start, end, seen_orders, seen_fills, seen_references):
    obj(x,("side","order_id_sha256","reference","submitted_utc","fills"),"INVALID_LEG")
    req(x["side"]==side,"WRONG_SIDE")
    oid=hex_digest(x["order_id_sha256"])
    req(oid not in seen_orders,"DUPLICATE_ORDER"); seen_orders.add(oid)
    ref=obj(x["reference"],("signal_utc","observed_utc","bid","ask","receipt_sha256"),"INVALID_REFERENCE")
    rid=hex_digest(ref["receipt_sha256"])
    req(rid not in seen_references,"REUSED_REFERENCE");seen_references.add(rid)
    signal,observed,submitted=utc(ref["signal_utc"]),utc(ref["observed_utc"]),utc(x["submitted_utc"])
    req(start<=signal and observed==signal+timedelta(seconds=60) and observed<=submitted<=observed+timedelta(seconds=30) and submitted<end,"NONCAUSAL_REFERENCE_OR_SUBMIT")
    bid,ask=decimal(ref["bid"],True),decimal(ref["ask"],True)
    req(bid<ask,"CROSSED_OR_LOCKED_REFERENCE")
    mid=(bid+ask)/2
    rows=x["fills"]
    req(type(rows) is list and 1<=len(rows)<=MAX_LEG_FILLS,"MISSING_OR_EXCESS_FILLS")
    q=gross=fee_base=fee_quote=required_quote=ZERO
    prev=submitted
    for row in rows:
        obj(row,("trade_id_sha256","executed_utc","quantity_base","price_quote_per_base","fee_amount","fee_asset"),"INVALID_FILL")
        fid=hex_digest(row["trade_id_sha256"])
        req(fid not in seen_fills,"DUPLICATE_FILL");seen_fills.add(fid)
        t=utc(row["executed_utc"]);req(prev<=t<end,"FILL_TIME_INVALID");prev=t
        qty,p,fee=decimal(row["quantity_base"],True),decimal(row["price_quote_per_base"],True),decimal(row["fee_amount"])
        req(row["fee_asset"] in (base,quote),"UNSUPPORTED_FEE_ASSET_NO_CONVERSION_EVIDENCE")
        q+=qty;gross+=qty*p
        if row["fee_asset"]==base: fee_base+=fee
        else: fee_quote+=fee
        # A cycle starts flat. Later partial fills cannot finance earlier fees.
        if side=="BUY":
            req(q>=fee_base,"NEGATIVE_INTRAFILL_BASE_BALANCE")
        else:
            required_quote=max(required_quote,fee_quote-gross)
    # Quote cash and economically transferred base are different if fees are in base.
    econ_base=q-fee_base if side=="BUY" else q+fee_base
    cash=gross+fee_quote if side=="BUY" else gross-fee_quote
    req(econ_base>0 and cash>0,"NONPOSITIVE_SETTLEMENT")
    spread=q*(ask-mid if side=="BUY" else mid-bid)
    dev=gross-q*ask if side=="BUY" else q*bid-gross
    fee_ref=fee_quote+fee_base*mid
    cost=spread+dev+fee_ref
    req(cost==(cash-econ_base*mid if side=="BUY" else econ_base*mid-cash),"COST_IDENTITY_FAILED")
    return {"quantity_filled":q,"base_fee":fee_base,"quote_fee":fee_quote,
            "gross":gross,"cash":cash,"economic_base":econ_base,"mid":mid,
            "reference_spread_cost":spread,"signed_deviation_vs_reference_touch":dev,
            "fee_valued_at_reference_mid":fee_ref,"signed_cost_vs_reference_mid":cost,
            "first_signal":signal,"last_fill":prev,"fills":len(rows),"required_quote":required_quote}

def ancillary(x, charged_receipts):
    obj(x,ANCILLARY,"MISSING_ANCILLARY_COMPONENT")
    total=ZERO;unknown=[]
    for name in ANCILLARY:
        row=obj(x[name],("status","amount_quote","receipt_sha256"),"INVALID_ANCILLARY")
        v=row["status"]
        if v=="UNKNOWN":
            req(row["amount_quote"] is None and row["receipt_sha256"] is None,"UNKNOWN_MUST_NOT_BE_ZERO")
            unknown.append(name)
        elif v in ("MEASURED","NOT_APPLICABLE_CLAIMED"):
            val=decimal(row["amount_quote"])
            digest=hex_digest(row["receipt_sha256"])
            req(v!="NOT_APPLICABLE_CLAIMED" or val==0,"NONZERO_NOT_APPLICABLE")
            # The export has no receipt line IDs for allocating a shared charge.
            if val > ZERO:
                req(digest not in charged_receipts, "DUPLICATE_CHARGE_RECEIPT")
                charged_receipts.add(digest)
            total+=val
        else: raise Invalid("INVALID_ANCILLARY_STATUS")
    return total,unknown

def deny(reason, **extra):
    return {"schema_version":REV,"classification":"OFFLINE_SETTLEMENT_DIAGNOSTIC_NOT_AUTHENTICATED",
            "state":reason,"financial_decision":"NO-GO","cost_status":"COST_UNVERIFIED",
            "real_capital_authorized_usd":0,"live_trading":"DISABLED",
            "venue_eligibility_verified":False,"actual_fee_verified":False,"actual_all_in_cost_verified":False,
            "actual_execution_authenticated":False,"attempt_population_verified":False,
            "independent_source_clock_verified":False,"qualified_paper_days":0,**extra}

def analyze(bundle, statement_raw):
    # 80 decimal digits: input max 12 integer + 12 fraction, bounded fills and cycles.
    with localcontext() as ctx:
        ctx.prec=80
        obj(bundle,("schema_version","classification","venue","market","statement_sha256","interval_start_utc",
                    "interval_end_utc","opening_quote_cash","closing_quote_cash","opening_base","closing_base","cycles"),"INVALID_BUNDLE_SCHEMA")
        req(type(bundle["schema_version"]) is int and bundle["schema_version"]==REV and
            bundle["classification"]=="UNAUTHENTICATED_SANITIZED_USER_EXPORT","UNSUPPORTED_SCHEMA_OR_CLASSIFICATION")
        req(bundle["venue"]=="TOOBIT_SPOT" and bundle["market"] in SUPPORTED,"WRONG_VENUE_OR_MARKET")
        base,quote=SUPPORTED[bundle["market"]]
        req(type(statement_raw) is bytes and 0<len(statement_raw)<=MAX_BYTES and sha(statement_raw)==hex_digest(bundle["statement_sha256"]),"STATEMENT_HASH_MISMATCH")
        start,end=utc(bundle["interval_start_utc"]),utc(bundle["interval_end_utc"])
        req(start<end,"INVALID_INTERVAL")
        opening,closing=decimal(bundle["opening_quote_cash"]),decimal(bundle["closing_quote_cash"])
        req(decimal(bundle["opening_base"])==0 and decimal(bundle["closing_base"])==0,"ISOLATED_CLOSED_ACCOUNT_REQUIRED")
        cycles=bundle["cycles"];req(type(cycles) is list and 1<=len(cycles)<=MAX_CYCLES,"MISSING_OR_EXCESS_CYCLES")
        cash=opening;prev=start; ids=set();orders=set();fills=set();refs=set(); rows=[]
        charged_receipts = set()
        total_trade_pnl=total_exec_cost=total_commission=total_other=ZERO
        for c in cycles:
            obj(c,("cycle_id_sha256","buy","sell","ancillary"),"INVALID_CYCLE")
            cid=hex_digest(c["cycle_id_sha256"]);req(cid not in ids,"DUPLICATE_CYCLE");ids.add(cid)
            buy=leg(c["buy"],"BUY",base,quote,start,end,orders,fills,refs)
            sell=leg(c["sell"],"SELL",base,quote,start,end,orders,fills,refs)
            req(prev<=buy["first_signal"] and buy["last_fill"]<=sell["first_signal"],"OVERLAPPING_OR_REVERSED_CYCLE")
            prev=sell["last_fill"]
            req(buy["economic_base"]==sell["economic_base"],"BASE_INVENTORY_NOT_CLOSED_OR_DUST")
            req(cash>=buy["cash"],"INSUFFICIENT_RECONCILED_CASH")
            req(cash-buy["cash"]>=sell["required_quote"],"NEGATIVE_INTRAFILL_QUOTE_BALANCE")
            other,unknown=ancillary(c["ancillary"], charged_receipts)
            pnl=sell["cash"]-buy["cash"]; costs=buy["signed_cost_vs_reference_mid"]+sell["signed_cost_vs_reference_mid"]
            reference_pnl=buy["economic_base"]*(sell["mid"]-buy["mid"])
            req(pnl==reference_pnl-costs,"CYCLE_PNL_IDENTITY_FAILED")
            cash+=pnl-other;req(cash>=0,"NEGATIVE_CASH")
            total_trade_pnl+=pnl;total_exec_cost+=costs
            total_commission+=buy["fee_valued_at_reference_mid"]+sell["fee_valued_at_reference_mid"]
            total_other+=other
            rows.append({"cycle_index":len(rows)+1,"buy_fill_count":buy["fills"],"sell_fill_count":sell["fills"],
                "closed_economic_base":fmt(buy["economic_base"]),"quote_buy_debit":fmt(buy["cash"]),"quote_sell_credit":fmt(sell["cash"]),
                "quote_trade_pnl":fmt(pnl),"reference_mid_pnl":fmt(reference_pnl),
                "reference_spread_cost":fmt(buy["reference_spread_cost"]+sell["reference_spread_cost"]),
                "signed_price_and_delay_deviation":fmt(buy["signed_deviation_vs_reference_touch"]+sell["signed_deviation_vs_reference_touch"]),
                "commission_paid_in_base":fmt(buy["base_fee"] + sell["base_fee"]),
                "commission_paid_in_quote":fmt(buy["quote_fee"] + sell["quote_fee"]),
                "commission_quote_equivalent_at_reference_mid":fmt(buy["fee_valued_at_reference_mid"]+sell["fee_valued_at_reference_mid"]),
                "signed_execution_cost_vs_reference_mid":fmt(costs),"known_ancillary_quote":fmt(other),
                "unknown_ancillary_components":unknown,"net_after_declared_known_ancillary":fmt(pnl-other)})
        req(cash==closing,"QUOTE_BALANCE_RECONCILIATION_FAILED")
        req(cash-opening==total_trade_pnl-total_other,"ACCOUNT_IDENTITY_FAILED")
        return deny("LOCAL_ARITHMETIC_RECONCILED_AUTHENTICATION_MISSING",
            statement_sha256=sha(statement_raw),market=bundle["market"],quote_asset=quote,
            cycles_reconciled=len(rows),fills_reconciled=len(fills),
            total_quote_trade_pnl=fmt(total_trade_pnl),total_signed_execution_cost_vs_mid=fmt(total_exec_cost),
            total_commission_quote_equivalent_at_reference_mid=fmt(total_commission),total_declared_known_ancillary_quote=fmt(total_other),
            net_after_declared_known_ancillary=fmt(cash-opening),quote_balance_reconciled=True,
            ancillary_unknown_cycles=sum(bool(r["unknown_ancillary_components"]) for r in rows),
            actual_full_net_pnl=None,rows=rows,
            limitation="Declared normalized values and statement bytes hash reconcile locally. No claim that values came from the statement, reference was authentic, fees were actual, or all attempts were exported.")

def intake(bundle_path,statement_path):
    try:
        return analyze(strict(load_raw(bundle_path)), load_raw(statement_path))
    except Invalid as e:
        return deny("REJECTED_INCOMPLETE_OR_INCONSISTENT",error=str(e),rows=None)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,ArithmeticError,OverflowError,RecursionError):
        return deny("REJECTED_INCOMPLETE_OR_INCONSISTENT",error="INPUT_VALIDATION_FAILED",rows=None)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--normalized",type=Path,required=True); p.add_argument("--private-statement",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(argv)
    out=intake(a.normalized,a.private_statement)
    # Do not let a permissive umask expose derived private settlement values.
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_BINARY",0),0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(out,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    # No success exit capable of being misinterpreted as positive proof.
    return 2

if __name__=="__main__": raise SystemExit(main())
