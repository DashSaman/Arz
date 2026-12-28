#!/usr/bin/env python3
"""Offline cross-provider native pool consistency diagnostic; no execution proof.

Independently verify and reassemble four typed GeckoTerminal connector pages;
compare the same 4-hour UTC slots to the previously retained 125 paired
Trading Strategy capture bars. Aggregate statistics only, no raw redistribution.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import statistics
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

BAR=14400
FIELDS=("open","high","low","close")
QUOTE="0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
MARKETS={
    "WETH":{"pool":"0xd0b53d9277642d899df5c87a3966a349a798f224",
            "token":"0x4200000000000000000000000000000000000006","old_pair_id":"4564367"},
    "cbBTC":{"pool":"0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef",
             "token":"0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf","old_pair_id":"4705508"},
}
RETAINED_SHA="a4ca959dc0ee03f0f1cd624add5384d16ed6347431d7f35edf37ebbf2bb90d98"
AUDIT_SHA="b68d87a301962a58574bfe771fd21099419d33a45879d3fc22d1b1444c2d7058"
NATIVE_SHA="0d6e9aebff641b1e7cb929e35fc5903cc8b0efe55e595eaab93e680bb1cd46cf"

def checked_bytes(path:Path,expected:str):
    data=path.read_bytes()
    if not isinstance(expected,str) or not re.fullmatch(r"[a-f0-9]{64}",expected) or hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError(f"{path.name}: exact byte hash mismatch")
    return data

def json_obj(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:
                raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    def invalid(_):
        raise ValueError("nonfinite JSON value")
    x=json.loads(raw,object_pairs_hook=pairs,parse_float=Decimal,parse_constant=invalid)
    if type(x) is not dict:
        raise ValueError("expected JSON object")
    return x

def int_str(x):
    if type(x) is not str or re.fullmatch(r"[0-9]+",x) is None:
        raise ValueError("invalid integer text")
    return int(x)

def integer(x):
    if type(x) is not int or x<0:
        raise ValueError("invalid unsigned integer")
    return x

def dt_epoch(x):
    if type(x) is not str:
        raise ValueError("missing timestamp")
    x=datetime.fromisoformat(x.replace("Z","+00:00"))
    if x.tzinfo is None or x.utcoffset().total_seconds()!=0 or x.microsecond:
        raise ValueError("timestamp must be an explicit UTC second")
    return int(x.timestamp())

def iso(x):
    return datetime.fromtimestamp(x,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def value(x):
    if not (type(x) is Decimal or type(x) is int or type(x) is str):
        raise ValueError("unexpected price representation")
    d=Decimal(x)
    if not d.is_finite() or not 0<d<10**12:
        raise ValueError("nonpositive/nonfinite/out-of-range value")
    return d

def ohlc(items):
    o,h,l,c=map(value,items)
    if not l<=min(o,c)<=max(o,c)<=h:
        raise ValueError("invalid OHLC envelope")
    return o,h,l,c

def volume(x):
    if not (type(x) is Decimal or type(x) is int or type(x) is str):
        raise ValueError("unexpected volume representation")
    d=Decimal(x)
    if not d.is_finite() or not 0<=d<10**20:
        raise ValueError("nonfinite or invalid observed volume")
    return d

def grid(t):
    if t<0 or t%BAR:
        raise ValueError("off-grid candle")
    return t

def read_retained(raw):
    rows=csv.DictReader(io.StringIO(raw.decode("utf-8"),newline=""))
    required={"asset","bar_start_unix","bar_start_utc","bar_close_utc","pool_address","pair_id",
              "o","h","l","c","v","timely_both_1h","execution_price_approved","original_publication_proven"}
    if not required<=set(rows.fieldnames or []) or len(rows.fieldnames)!=len(set(rows.fieldnames)):
        raise ValueError("retained schema")
    output={}
    for x in rows:
        a=x["asset"]
        if a not in MARKETS or x["pool_address"]!=MARKETS[a]["pool"] or x["pair_id"]!=MARKETS[a]["old_pair_id"]:
            raise ValueError("wrong retained identity")
        t=grid(int_str(x["bar_start_unix"]))
        if t!=dt_epoch(x["bar_start_utc"]) or t+BAR!=dt_epoch(x["bar_close_utc"]):
            raise ValueError("retained window timestamps mismatch")
        if (a,t) in output:
            raise ValueError("retained duplicate")
        if x["timely_both_1h"] not in ("True","False") or x["execution_price_approved"]!="False" or x["original_publication_proven"]!="False":
            raise ValueError("retained evidence status mismatch")
        volume(x["v"])
        output[a,t]=(ohlc(x[k] for k in ("o","h","l","c")),x["timely_both_1h"]=="True")
    return output

def read_native(raw):
    output={}
    rows=csv.DictReader(io.StringIO(raw.decode("utf-8"),newline=""))
    if rows.fieldnames!=["asset","ts","open","high","low","close"]:
        raise ValueError("native normalized schema mismatch")
    for x in rows:
        a=x["asset"];t=grid(int_str(x["ts"]))
        if a not in MARKETS or (a,t) in output:
            raise ValueError("wrong native asset/duplicate")
        output[a,t]=ohlc(x[k] for k in FIELDS)
    return output

def validate_page_meta(meta,a,entry):
    if meta["source"]!="GeckoTerminal through Firecrawl Alexandria purpose-built provider connector":
        raise ValueError("unrecognized connector name")
    h=meta["head"]
    m=MARKETS[a]
    if (h["network"],h["pool_address"],h["token"],h["base"]["address"],h["quote"]["address"],
        h["aggregate"],h["timeframe"],h["currency"])!=("base",m["pool"],m["token"],m["token"],QUOTE,4,"hour","token"):
        raise ValueError("page metadata pool/token/currency identity mismatch")
    if h["source_url"]!=entry["source_url"] or integer(h["observed_at_ms"])!=integer(entry["observed_at_ms"]):
        raise ValueError("page metadata source observation mismatch")
    u=urlsplit(h["source_url"]); q=parse_qs(u.query,strict_parsing=True)
    expect={"aggregate":["4"],"limit":["1000"],"currency":["token"],"before_timestamp":[str(h["before_timestamp"])],"token":[m["token"]]}
    if (u.scheme!="https" or u.netloc!="api.geckoterminal.com" or u.fragment or
            u.path!=f"/api/v2/networks/base/pools/{m['pool']}/ohlcv/hour" or q!=expect):
        raise ValueError("unexpected page request source URL")
    if integer(h["before_timestamp"])!=dt_epoch(entry["request_before_utc"]):
        raise ValueError("page request timestamp mismatch")
    if integer(h["count"])!=integer(entry["record_count"]) or h["count"]!=1000 or h["limit"]!=1000:
        raise ValueError("page count mismatch")
    return h

def reassemble(audit,page_dir:Path):
    if audit["classification"]!="NATIVE_BASE_DEX_INDEXED_HISTORICAL_CANDLES_NOT_EXECUTION_PROOF":
        raise ValueError("wrong evidence classification")
    if audit["markets"]!={a:{k:m[k] for k in ("pool","token")} for a,m in MARKETS.items()} or audit["quote_token"]!=QUOTE:
        raise ValueError("audit market identity mismatch")
    if audit["onchain_log_reconstruction_verified"] or audit["cost_verified"] or audit["profitability_proved"]:
        raise ValueError("audit unsupported proof status")
    cutoff=grid(dt_epoch(audit["cutoff_utc"])); out={}; all_pages={}
    entries={(e["asset"],e["page"]):e for e in audit["source_pages"] if "page" in e}
    keys={(a,p) for a in MARKETS for p in ("first","second")}
    if set(entries)!=keys or sum("page" in e for e in audit["source_pages"])!=4:
        raise ValueError("four unique source pages required")
    verification={}
    for a in MARKETS:
        seen={}; duplicates=excluded=0
        for p in ("first","second"):
            entry=entries[a,p]
            raw_meta=checked_bytes(page_dir/f"{a}_{p}.meta.json",entry["metadata_sha256"])
            meta=validate_page_meta(json_obj(raw_meta),a,entry)
            raw_data=checked_bytes(page_dir/f"{a}_{p}.jsonl",entry["normalized_page_sha256"])
            ts=[]
            for line in raw_data.splitlines():
                x=json_obj(line)
                if set(x)!=set(FIELDS)|{"timestamp","volume"}:
                    raise ValueError("unexpected typed page schema")
                t=grid(integer(x["timestamp"])); vals=ohlc(x[k] for k in FIELDS)+(volume(x["volume"]),)
                if ts and t>=ts[-1]:
                    raise ValueError("page duplicate/reordering")
                if t>meta["before_timestamp"]:
                    raise ValueError("page row after requested bound")
                ts.append(t)
                if t in seen:
                    if seen[t]!=vals:
                        raise ValueError("conflicting duplicate page candle")
                    duplicates+=1
                seen[t]=vals
            if (len(ts)!=meta["count"] or ts[0]!=meta["newest_timestamp"] or ts[-1]!=meta["oldest_timestamp"] or
                    ts[0]!=dt_epoch(entry["newest_utc"]) or ts[-1]!=dt_epoch(entry["oldest_utc"])):
                raise ValueError("page boundaries/count mismatch")
            all_pages[a,p]=(ts[0],ts[-1],len(ts))
            if p=="first" and meta["before_timestamp"]!=cutoff:
                raise ValueError("first request not bounded by the fixed cutoff")
            if p=="second" and (meta["before_timestamp"]!=all_pages[a,"first"][1] or ts[0]!=all_pages[a,"first"][1]):
                raise ValueError("second page is not exact inclusive-boundary continuation")
        for t,vals in seen.items():
            if t+BAR>cutoff:
                excluded+=1
            else:
                out[a,t]=vals[:4]
        verification[a]={"typed_page_records":2000,"exact_pagination_overlap_records":duplicates,
                         "incomplete_or_after_cutoff_excluded":excluded,"validated_complete_rows":len(seen)-excluded}
        if duplicates!=1 or excluded!=1:
            raise ValueError("observed page overlap/cutoff exclusion mismatch")
    return out,verification

def paired_starts(mapping):
    a={t for asset,t in mapping if asset=="WETH"};b={t for asset,t in mapping if asset=="cbBTC"}
    if not a or a!=b:
        raise ValueError("asset grids must match exactly")
    return sorted(a)

def stats(observed):
    if not observed:
        raise ValueError("comparison overlap empty")
    abs_values=[abs(x) for x in observed]
    p95=(statistics.quantiles(abs_values,n=100,method="inclusive")[94] if len(abs_values)>1 else abs_values[0])
    return {"count":len(observed),"median_abs_relative_diff_pct":statistics.median(abs_values),
            "p95_abs_relative_diff_pct":p95,"max_abs_relative_diff_pct":max(abs_values),
            "median_signed_relative_diff_pct":statistics.median(observed),
            "abs_diff_over_0_1pct_count":sum(x>0.1 for x in abs_values),
            "abs_diff_over_0_5pct_count":sum(x>0.5 for x in abs_values),
            "abs_diff_over_1pct_count":sum(x>1.0 for x in abs_values)}

def compare(retained_path:Path,native_path:Path,audit_path:Path,page_dir:Path):
    old=read_retained(checked_bytes(retained_path,RETAINED_SHA))
    new=read_native(checked_bytes(native_path,NATIVE_SHA))
    audit=json_obj(checked_bytes(audit_path,AUDIT_SHA))
    derived,check=reassemble(audit,page_dir)
    if new!=derived or audit["csv_sha256"]!=NATIVE_SHA:
        raise ValueError("independent typed page replay differs from normalized native CSV")
    old_ts=paired_starts(old); new_ts=paired_starts(new)
    overlap=sorted(set(old_ts)&set(new_ts))
    if len(new_ts)!=1998 or len(old_ts)!=125 or len(overlap)!=125 or len(new_ts)!=(new_ts[-1]-new_ts[0])//BAR+1:
        raise ValueError("pinned overlap/contiguous range mismatch")
    if new_ts[0]!=dt_epoch(audit["first_open_utc"]) or new_ts[-1]+BAR!=dt_epoch(audit["last_complete_end_utc"]):
        raise ValueError("audit native range mismatch")
    t_ok=[t for t in overlap if all(old[a,t][1] for a in MARKETS)]
    if not t_ok or len(t_ok)!=43:
        raise ValueError("retained timely subset mismatch")
    metrics={}
    for a in MARKETS:
        metrics[a]={}
        for label,subset in (("all_overlap",overlap),("retained_timely_1h_subset",t_ok)):
            metrics[a][label]={k:stats([float(100*(new[a,t][i]/old[a,t][0][i]-1)) for t in subset])
                               for i,k in enumerate(FIELDS)}
    target_start=dt_epoch("2026-10-27T00:00:00Z"); target_end=dt_epoch("2026-12-27T20:00:00Z")
    req=set(range(target_start,target_end,BAR))
    if not set(old_ts)<=req:
        raise ValueError("old capture time grid inconsistent")
    recovered=len((req-set(old_ts))&set(new_ts))
    return {"schema_version":1,
            "classification":"CROSS_PROVIDER_NATIVE_POOL_SOURCE_CONSISTENCY_DIAGNOSTIC_NOT_EXECUTION_PROOF",
            "financial_decision":"NO-GO","live_trading":"DISABLED","authorized_capital_usd":0,
            "native_provider_csv_sha256":NATIVE_SHA,"retained_capture_csv_sha256":RETAINED_SHA,
            "native_source_audit_sha256":AUDIT_SHA,"independent_page_reassembly_matches_exact_normalized_rows":True,
            "page_verification":check,"source_upstream_http_bytes_verified":False,
            "native_paired_contiguous_4h_slots":len(new_ts),"native_first_open_utc":iso(new_ts[0]),
            "native_last_complete_end_utc":iso(new_ts[-1]+BAR),
            "retained_archive_source_paired_slots":len(old_ts),"overlap_paired_slots":len(overlap),
            "overlap_first_open_utc":iso(overlap[0]),"overlap_last_open_utc":iso(overlap[-1]),
            "retained_operationally_timely_pair_overlap":len(t_ok),
            "retained_historical_requested_grid_slots":len(req),
            "retained_requested_grid_missing_slots_now_covered_by_retro_provider":recovered,
            "coverage_is_retroactive_not_prospective_backfill":True,
            "comparison_definition":"100*(new GeckoTerminal token-quote candle price/old retained Trading Strategy candle price - 1); reported absolute and signed summary only, exact timestamp, no time shift",
            "volume_comparison_performed":False,
            "onchain_log_completeness_or_same_candle_semantics_proven":False,
            "proof_of_exact_current_follower_quote_or_cost":False,"qualified_prospective_days":0,
            "metrics_by_asset":metrics,
            "limits":["The new provider is a DEX-indexed typed candle source. Exact typed-page hashes and normalized rows reassemble, not raw upstream HTTP bytes or receipt/log completeness.",
                      "Retained capture and token-quote source may differ in USDC-vs-USD normalization, filtering, and candle construction. No USD/USDC peg assumption or exact matching asserted.",
                      "Extreme high/low disagreements can exceed 5%; no intrabar risk, stop execution, follower quote, or reproducible fee proof may be inferred.",
                      "The 246 historical missing capture slots now having retrospective provider prices are NOT historical original first-seen observations or qualified paper days.",
                      "No raw historical values or external licensed data exported by this aggregate diagnostic."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--retained",type=Path,required=True);p.add_argument("--native",type=Path,required=True)
    p.add_argument("--audit",type=Path,required=True);p.add_argument("--pages",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    inputs={x.resolve() for x in (a.retained,a.native,a.audit)}
    for asset in MARKETS:
        for page in ("first","second"):
            for ext in (".meta.json",".jsonl"):
                inputs.add((a.pages/f"{asset}_{page}{ext}").resolve())
    if a.out.resolve() in inputs or a.out.exists():
        p.error("output must be a new file distinct from all inputs")
    d=compare(a.retained,a.native,a.audit,a.pages)
    with a.out.open("x",encoding="utf-8") as f:
        f.write(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":
    main()
