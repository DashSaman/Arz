#!/usr/bin/env python3
"""Offline Base Uniswap V3 Swap-log reconstruction for the two pinned pools.

Produces post-Swap marginal (not executable) USDC/base OHLC plus exact raw
volume and observed trade-ratio OHLC. No network, signer, price imputation,
receipt-root authentication, finality proof, or investment approval.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from typing import Iterator

BAR = 14400
CHAIN = 8453
FEE = 500
TOPIC = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
IDENTITY_PATH = "reports/strat01/2026-10-27-base-identity-observed.json"
IDENTITY_SHA256 = "81d6b7597f4767f540bbfd4ec7b2a85d9b12f8122c93d1234145cb206597faa9"
MIN_SQRT = 4295128739
MAX_SQRT = 1461446703485210103287273052203988822378723970342
MAX_LINE = 16 * 1024 * 1024
CLASSES = {"BASE_SWAP_EXPORT_PROVIDER_COMPLETENESS_UNVERIFIED", "SYNTHETIC_TEST"}
MAX_WINDOWS = 100000

@dataclass(frozen=True)
class Pool:
    asset: str
    address: str
    token0: str
    token1: str
    decimals0: int
    decimals1: int
    asset_is_token0: bool

POOLS = {
    "WETH": Pool("WETH", "0xd0b53d9277642d899df5c87a3966a349a798f224",
                 "0x4200000000000000000000000000000000000006", USDC, 18, 6, True),
    "cbBTC": Pool("cbBTC", "0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef",
                  USDC, "0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf", 6, 8, False),
}
BY_ADDRESS = {p.address:p for p in POOLS.values()}

def fail(message: str) -> None:
    raise ValueError(message)

def sha256_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def strictly_json(raw: bytes) -> dict:
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:
                fail("duplicate JSON key")
            out[k]=v
        return out
    def invalid(_):
        fail("nonfinite JSON value")
    obj=json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
    if type(obj) is not dict:
        fail("expected JSON object")
    return obj

def fixed_hex(x, n: int, name: str) -> str:
    if type(x) is not str or re.fullmatch(r"0x[0-9a-fA-F]{%d}"%(2*n),x) is None:
        fail(f"invalid {name}: expected exact {n}-byte ABI hex")
    return x.lower()

def integer(x,name: str,minimum=0,maximum=2**64-1) -> int:
    if type(x) is not int or not minimum<=x<=maximum:
        fail(f"invalid {name}")
    return x

def iso(epoch: int) -> str:
    return datetime.fromtimestamp(epoch,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def epoch(s) -> int:
    if type(s) is not str or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",s) is None:
        fail("timestamp must be an explicit UTC second")
    return int(datetime.strptime(s,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())

def manifest(path: Path) -> dict:
    d=strictly_json(path.read_bytes())
    expected={"schema_version","dataset_class","chain_id","fee_ppm","pool_addresses",
              "swap_topic","source","from_block","to_block", "start_utc_inclusive",
              "end_utc_exclusive","retrieved_utc","headers_sha256","swaps_sha256"}
    if set(d)!=expected or integer(d["schema_version"],"schema version")!=1:
        fail("unexpected manifest schema")
    if type(d["dataset_class"]) is not str or d["dataset_class"] not in CLASSES:
        fail("unsupported evidence class")
    if integer(d["chain_id"],"chain_id")!=CHAIN or integer(d["fee_ppm"],"fee_ppm")!=FEE:
        fail("wrong chain or fee")
    if d["pool_addresses"]!={a:p.address for a,p in POOLS.items()} or d["swap_topic"]!=TOPIC:
        fail("wrong exact pinned pool addresses or Swap topic")
    if type(d["source"]) is not str or not d["source"].strip() or len(d["source"])>512:
        fail("source identifier required")
    lo=integer(d["from_block"],"from_block"); hi=integer(d["to_block"],"to_block")
    if hi<=lo:
        fail("block range must bracket the window")
    start=epoch(d["start_utc_inclusive"]); end=epoch(d["end_utc_exclusive"])
    if start%BAR or end%BAR or end<=start or (end-start)//BAR>MAX_WINDOWS:
        fail("complete aligned 4h window required")
    if epoch(d["retrieved_utc"])<end:
        fail("retrieval before scoring end")
    for k in ("headers_sha256","swaps_sha256"):
        if type(d[k]) is not str or not re.fullmatch("[0-9a-f]{64}",d[k]):
            fail("exact lowercase source SHA256 required")
    return d

def records(path: Path, expected_sha: str) -> Iterator[dict]:
    # Validate exactly the bytes that are parsed, not an earlier different read.
    h=hashlib.sha256()
    with path.open("rb") as f:
        while True:
            line=f.readline(MAX_LINE+1)
            if not line:
                break
            if len(line)>MAX_LINE or not line.strip():
                fail("oversized or empty NDJSON record")
            h.update(line)
            yield strictly_json(line)
    if h.hexdigest()!=expected_sha:
        fail("input byte hash mismatch")

@dataclass(frozen=True)
class Header:
    num: int
    timestamp: int
    hash: str
    parent: str

def header(d: dict) -> Header:
    if type(d) is not dict or set(d)!={"number","timestamp","hash","parentHash"}:
        fail("unexpected exact block header schema")
    return Header(integer(d["number"],"block number"),
                  integer(d["timestamp"],"block timestamp",0,253402300799),
                  fixed_hex(d["hash"],32,"block hash"),fixed_hex(d["parentHash"],32,"parent hash"))

def signed(word: int) -> int:
    return word-(1<<256) if word>=1<<255 else word

@dataclass(frozen=True)
class Swap:
    asset: str
    mid: Fraction
    executed_ratio: Fraction|None
    base_raw: int
    usdc_raw: int
    direction: str
    sqrt_x96: int
    tick: int
    liquidity: int
    log_index: int
    tx_index: int
    tx_hash: str

def decode_swap(log: dict) -> Swap:
    if type(log) is not dict or set(log)!={"address","topics","data","logIndex","transactionIndex","transactionHash"}:
        fail("unexpected exact filtered Swap log schema")
    addr=fixed_hex(log["address"],20,"pool")
    pool=BY_ADDRESS.get(addr)
    if pool is None:
        fail("wrong pool emitter")
    t=log["topics"]
    if type(t) is not list or len(t)!=3 or fixed_hex(t[0],32,"signature")!=TOPIC:
        fail("wrong Swap event topic/count")
    for item in t[1:]:
        topic=fixed_hex(item,32,"indexed address")
        if topic[2:26]!="0"*24:
            fail("noncanonical indexed address word")
    data=fixed_hex(log["data"],160,"Swap data")[2:]
    w=[int(data[i:i+64],16) for i in range(0,320,64)]
    a0,a1=signed(w[0]),signed(w[1])
    sqrt=w[2]; liquidity=w[3]; tick=signed(w[4])
    if not MIN_SQRT<=sqrt<MAX_SQRT or not 0<=liquidity<1<<128 or not -887272<=tick<=887272:
        fail("Swap sqrtPriceX96/tick/liquidity outside V3 bounds")
    if a0!=0 and a1!=0 and (a0>0)==(a1>0):
        fail("same-direction pool deltas")
    # sqrtPriceX96 represents raw token1/token0 after swap.
    raw=Fraction(sqrt*sqrt,1<<192)
    t1_per_t0=raw*Fraction(10**pool.decimals0,10**pool.decimals1)
    if pool.asset_is_token0:
        asset_delta,usdc_delta,asset_decimals=a0,a1,pool.decimals0
        mid=t1_per_t0
    else:
        asset_delta,usdc_delta,asset_decimals=a1,a0,pool.decimals1
        mid=1/t1_per_t0
    ratio=(Fraction(abs(usdc_delta)*10**asset_decimals,abs(asset_delta)*10**6)
           if asset_delta and usdc_delta else None)
    direction="ZERO_SIDE_NO_RATIO" if ratio is None else ("BASE_BUY" if asset_delta<0 else "BASE_SELL")
    return Swap(pool.asset,mid,ratio,abs(asset_delta),abs(usdc_delta),direction,sqrt,tick,liquidity,
                integer(log["logIndex"],"logIndex"),integer(log["transactionIndex"],"transactionIndex"),
                fixed_hex(log["transactionHash"],32,"transaction hash"))

def fmt(x: Fraction|None) -> str:
    if x is None:
        return ""
    with localcontext() as c:
        c.prec=60
        return format(Decimal(x.numerator)/Decimal(x.denominator),"f")

@dataclass
class Candle:
    o: Fraction
    h: Fraction
    l: Fraction
    c: Fraction
    base_raw: int = 0
    usdc_raw: int = 0
    swaps: int = 0
    zero_side: int = 0
    first_block: int = 0
    last_block: int = 0
    trade_o: Fraction|None = None
    trade_h: Fraction|None = None
    trade_l: Fraction|None = None
    trade_c: Fraction|None = None
    def add(self,event: Swap,block: int):
        self.h=max(self.h,event.mid); self.l=min(self.l,event.mid); self.c=event.mid
        self.base_raw+=event.base_raw; self.usdc_raw+=event.usdc_raw; self.swaps+=1
        self.zero_side+=int(event.executed_ratio is None)
        self.last_block=block
        q=event.executed_ratio
        if q is not None:
            if self.trade_o is None:
                self.trade_o=self.trade_h=self.trade_l=q
            else:
                self.trade_h=max(self.trade_h,q);self.trade_l=min(self.trade_l,q)
            self.trade_c=q

def sparse_records(path: Path, sha: str) -> Iterator[tuple[Header,list]]:
    last=-1
    for d in records(path,sha):
        if set(d)!={"header","logs"} or type(d["logs"]) is not list:
            fail("filtered stream must contain exactly header and logs")
        h=header(d["header"])
        if h.num<=last:
            fail("duplicate or reordered log block")
        last=h.num
        yield h,d["logs"]

def reconstruct(manifest_path: Path, headers_path: Path, swaps_path: Path) -> tuple[dict,list[dict]]:
    m=manifest(manifest_path)
    start=epoch(m["start_utc_inclusive"]);end=epoch(m["end_utc_exclusive"])
    stream=sparse_records(swaps_path,m["swaps_sha256"]);pending=next(stream,None)
    summaries={}; prev=None;first=None; blocks=0; raw_logs=0; outside=0
    for record in records(headers_path,m["headers_sha256"]):
        if set(record)!={"header"}:
            fail("header stream must contain exactly header")
        h=header(record["header"]);blocks+=1
        if first is None:
            first=h
            if h.num!=m["from_block"] or h.timestamp>=start:
                fail("initial block must be before exact scoring start")
        elif h.num!=prev.num+1 or h.parent!=prev.hash or h.timestamp<=prev.timestamp:
            fail("header gap/reorg/timestamp disorder")
        if pending is not None and pending[0].num<h.num:
            fail("log block not covered by header stream")
        if pending is not None and pending[0].num==h.num:
            log_head,logs=pending
            if log_head!=h:
                fail("log block header differs from canonical supplied header")
            last_log=-1;last_tx=-1;last_tx_hash=None
            for raw in logs:
                ev=decode_swap(raw);raw_logs+=1
                if ev.log_index<=last_log or ev.tx_index<last_tx:
                    fail("same-block log duplicate/order violation")
                if ev.tx_index==last_tx and ev.tx_hash!=last_tx_hash:
                    fail("contradictory transaction hash/index")
                if ev.tx_index!=last_tx and ev.tx_hash==last_tx_hash:
                    fail("same transaction hash with inconsistent index")
                last_log=ev.log_index; last_tx=ev.tx_index;last_tx_hash=ev.tx_hash
                if not start<=h.timestamp<end:
                    outside+=1
                    continue
                t=h.timestamp//BAR*BAR
                key=(ev.asset,t)
                if key not in summaries:
                    summaries[key]=Candle(ev.mid,ev.mid,ev.mid,ev.mid,first_block=h.num,last_block=h.num)
                summaries[key].add(ev,h.num)
            pending=next(stream,None)
        prev=h
    if first is None or prev.num!=m["to_block"] or prev.timestamp<end or blocks!=m["to_block"]-m["from_block"]+1:
        fail("complete bracketing block range missing")
    if pending is not None:
        fail("log stream contains out-of-range block")
    if not summaries:
        fail("no observed in-window Swap logs; no OHLC evidence")
    rows=[]
    for (a,t),c in sorted(summaries.items(),key=lambda z:(z[0][1],z[0][0])):
        rows.append({"asset":a,"ts":t,"open":fmt(c.o),"high":fmt(c.h),"low":fmt(c.l),"close":fmt(c.c),
                     "trade_ratio_open":fmt(c.trade_o),"trade_ratio_high":fmt(c.trade_h),
                     "trade_ratio_low":fmt(c.trade_l),"trade_ratio_close":fmt(c.trade_c),
                     "base_volume_atomic":str(c.base_raw),"usdc_volume_atomic":str(c.usdc_raw),
                     "observed_swap_count":c.swaps,"zero_side_swap_count":c.zero_side,
                     "first_swap_block":c.first_block,"last_swap_block":c.last_block})
    expected=(end-start)//BAR
    common=[t for t in range(start,end,BAR) if all((a,t) in summaries for a in POOLS)]
    longest=run=0;last=None
    for t in common:
        run=run+1 if last is not None and t==last+BAR else 1
        longest=max(longest,run);last=t
    result={
      "schema_version":1,"evidence_category":m["dataset_class"],
      "financial_decision":"NO-GO","live_trading":"DISABLED","authorized_capital_usd":0,
      "chain_id":CHAIN,"fee_ppm":FEE,"identity_reference":IDENTITY_PATH,
      "identity_reference_sha256":IDENTITY_SHA256,"manifest_sha256":sha256_file(manifest_path),
      "source":m["source"],"headers_sha256":m["headers_sha256"],"swaps_sha256":m["swaps_sha256"],
      "start_utc_inclusive":m["start_utc_inclusive"],"end_utc_exclusive":m["end_utc_exclusive"],
      "from_block":first.num,"to_block":prev.num,"first_block_timestamp_utc":iso(first.timestamp),
      "last_block_timestamp_utc":iso(prev.timestamp),"header_blocks_structurally_contiguous":blocks,
      "decoded_swap_logs_all_blocks":raw_logs,"excluded_outside_scoring_swap_logs":outside,
      "scored_observed_swap_logs":raw_logs-outside,"expected_complete_4h_slots":expected,
      "observed_slots_per_asset":{a:sum(k[0]==a for k in summaries) for a in POOLS},
      "observed_paired_slots":len(common),"unpaired_or_missing_slots":expected-len(common),
      "longest_observed_paired_slots":longest,"no_missing_candles_imputed":True,
      "source_claims_bound_to_input_bytes_only":True,
      "receipt_root_or_chain_finality_proven":False,"all_pool_events_cryptographically_verified":False,
      "source_provider_completeness_independently_proven":False,"verified_native_profitability":False,
      "follower_execution_cost_verified":False,"qualified_prospective_days":0,
      "quote_unit":"USDC_PER_BASE_NOT_USD","price_semantics":"POST_SWAP_MARGINAL_SQRTPRICE_MID_NOT_EXECUTABLE",
      "trade_ratio_semantics":"ABSOLUTE_POOL_DELTA_RATIO_INCLUDES_INPUT_POOL_FEE_NOT_ACCOUNT_PNL",
      "no_cost_adjustment_or_fee_double_count_assumed":True,
      "limitations":["Structural checks do not hash-reconstruct block headers or transaction receipts roots, prove chain ID from headers, prove finality, or prove that filtered logs were not omitted by the source.",
                     "No-event intervals remain missing. Reject malformed, reordered, wrong-identity, duplicate, or inconsistent data rather than interpolate.",
                     "Post-Swap marginal prices and historical executed swap ratios neither guarantee our $20 quote nor measure gas, price impact for our size, delay, failed execution, or wallet PnL.",
                     "Pool deltas and USDC are not USD conversion evidence. The open is first observed post-Swap price, not a quoted pre-trade bar-boundary fill."],
    }
    return result,rows

def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--headers",type=Path,required=True)
    p.add_argument("--swaps",type=Path,required=True)
    p.add_argument("--csv-out",type=Path,required=True)
    p.add_argument("--report-out",type=Path,required=True)
    a=p.parse_args()
    inputs={x.resolve() for x in (a.manifest,a.headers,a.swaps)}
    outputs={x.resolve() for x in (a.csv_out,a.report_out)}
    if len(inputs)!=3 or len(outputs)!=2 or outputs&inputs or a.csv_out.exists() or a.report_out.exists():
        p.error("all inputs and new outputs must be distinct; no overwrite")
    report,rows=reconstruct(a.manifest,a.headers,a.swaps)
    with a.csv_out.open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    report["csv_sha256"]=sha256_file(a.csv_out)
    with a.report_out.open("x",encoding="utf-8") as f:
        f.write(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
