#!/usr/bin/env python3
"""Verify and normalize retained typed GeckoTerminal responses, offline only.

These exact connector-provided records are historical DEX candles, not full
on-chain log proofs, executable +60s quotes, or real fees. No network, signing,
interpolation, or promotion. Do not redistribute raw source without permission.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

STEP = 14400
CUTOFF = 1798416000
USDC = '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'
MARKETS = {
 'WETH': {'pool': '0xd0b53d9277642d899df5c87a3966a349a798f224', 'token': '0x4200000000000000000000000000000000000006'},
 'cbBTC': {'pool': '0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef', 'token': '0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf'},
}
PAGES = ('first','second')
PINS = {
 'WETH_first.jsonl': 'd0a6c18279936fbec2a7d7cbd62e165980c487300967521d33cf5a9dc2e93ba6',
 'WETH_second.jsonl': 'b5822c4105a6c7022a0ca12acc72427004136f90aca659eacb8d05dfde2fe4bc',
 'cbBTC_first.jsonl': 'dd8ea7dc8626a317b06d8c0f127d31360dd24e2a2f096d075eb03aaf917dd174',
 'cbBTC_second.jsonl': '0f3a3010a743bd0838a4017111e45e348815b877494c25856d747ea8593ca9e6',
}
META_PINS = {
 'WETH_first.meta.json': 'b9ddf34e17711a5ce080f039fbd24c3b3f0994e22980ea6be8328cf85c45f324',
 'WETH_second.meta.json': 'ba4a8fd9a19ada464b05fceb349bb27f424992f5071c71a4dd6422d0ddc285bd',
 'cbBTC_first.meta.json': 'af33dffdb9186daa1fa3e24b8e16d2bc7be280de72d4b80f0c43f09337679a08',
 'cbBTC_second.meta.json': '5a22a5da05ce0e3a8adca930ce3baf37a5627a62d25c64b390b2dd74f58acf81',
}
EXPECTED_FIELDS = {'timestamp','open','high','low','close','volume'}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def iso(t: int) -> str:
    return datetime.fromtimestamp(t,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def strict_json(data: str):
    def pairs(xs):
        result = {}
        for k,v in xs:
            if k in result:
                raise ValueError('duplicate JSON key')
            result[k]=v
        return result
    def invalid(_):
        raise ValueError('nonfinite JSON value')
    return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)

def validate_record(r):
    if not isinstance(r,dict) or set(r)!=EXPECTED_FIELDS or type(r['timestamp']) is not int:
        raise ValueError('invalid candle schema')
    t=r['timestamp']
    if t<0 or t%STEP:
        raise ValueError('invalid grid timestamp')
    vals=[r[k] for k in ('open','high','low','close','volume')]
    if not all(type(x) in (int,float) and math.isfinite(x) for x in vals):
        raise ValueError('invalid finite OHLCV')
    o,h,l,c,v=vals
    if not 0<l<=min(o,c)<=max(o,c)<=h or v<=0:
        raise ValueError('invalid OHLC or nonpositive volume')
    return r

def validate_page(path,meta_path,asset,requested_before,expected_sha):
    if sha(path)!=expected_sha:
        raise ValueError('pinned page SHA256 mismatch')
    if sha(meta_path)!=META_PINS[meta_path.name]:
        raise ValueError('pinned page metadata SHA256 mismatch')
    m=strict_json(meta_path.read_text(encoding='utf-8'));h=m['head'];market=MARKETS[asset]
    if (h['network'],h['pool_address'],h['token'],h['base']['address'],h['quote']['address'])!=('base',market['pool'],market['token'],market['token'],USDC):
        raise ValueError('wrong chain/pool/token identity')
    if h['aggregate']!=4 or h['timeframe']!='hour' or h['currency']!='token' or h['before_timestamp']!=requested_before or h['limit']!=1000:
        raise ValueError('wrong request units/cursor')
    rows=[validate_record(strict_json(line)) for line in path.read_text(encoding='utf-8').splitlines()]
    if len(rows)!=h['count'] or not rows or len(rows)>h['limit']:
        raise ValueError('wrong page count')
    ts=[x['timestamp'] for x in rows]
    if any(b>=a for a,b in zip(ts,ts[1:])) or ts[0]>requested_before:
        raise ValueError('unordered or out-of-request page')
    if (h['newest_timestamp'],h['oldest_timestamp'],h['next_before_timestamp'])!=(ts[0],ts[-1],ts[-1]):
        raise ValueError('inconsistent cursor')
    if type(h['observed_at_ms']) is not int or h['observed_at_ms']<CUTOFF*1000:
        raise ValueError('provider observation before cutoff')
    url=h['source_url']
    if not url.startswith('https://api.geckoterminal.com/api/v2/networks/base/pools/'+market['pool']+'/ohlcv/hour?'):
        raise ValueError('unexpected source URL')
    return rows,h

def collect(pages: Path):
    actual={};audits=[]
    for asset in MARKETS:
        seen={};before=CUTOFF;dup=0;removed=0
        for page in PAGES:
            name=f'{asset}_{page}.jsonl';path=pages/name;meta=pages/f'{asset}_{page}.meta.json'
            rows,h=validate_page(path,meta,asset,before,PINS[name])
            for r in rows:
                t=r['timestamp']
                if t in seen:
                    if r!=seen[t]:
                        raise ValueError('conflicting duplicate candle')
                    dup+=1
                else:
                    seen[t]=r
            audits.append({'asset':asset,'page':page,'record_count':len(rows),'normalized_page_sha256':sha(path),'metadata_sha256':sha(meta),'request_before_utc':iso(before),'source_url':h['source_url'],'oldest_utc':iso(rows[-1]['timestamp']),'newest_utc':iso(rows[0]['timestamp']),'observed_at_ms':h['observed_at_ms']})
            before=h['next_before_timestamp']
        actual[asset]={t:r for t,r in seen.items() if t+STEP<=CUTOFF}
        removed=len(seen)-len(actual[asset])
        audits.append({'asset':asset,'deduplicated_exact_overlaps':dup,'incomplete_or_after_cutoff_excluded':removed,'unique_completed':len(actual[asset])})
    if set(actual['WETH'])!=set(actual['cbBTC']):
        raise ValueError('unsynchronized histories')
    ts=sorted(actual['WETH'])
    if not ts or any(b-a!=STEP for a,b in zip(ts,ts[1:])):
        raise ValueError('missing native-pool interval; no gap filling')
    return actual,ts,audits

def normalize(pages: Path, output: Path, manifest: Path, audit: Path):
    outs=[output,manifest,audit]
    if len({p.resolve() for p in outs})!=3 or any(p.exists() or p.resolve().is_relative_to(pages.resolve()) for p in outs):
        raise ValueError('outputs must be distinct new paths outside source directory')
    rows,ts,items=collect(pages)
    for p in outs:p.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['asset','ts','open','high','low','close'])
        for asset in MARKETS:
            for t in ts:
                r=rows[asset][t];w.writerow([asset,t,r['open'],r['high'],r['low'],r['close']])
    source_manifest={'schema_version':1,'dataset_class':'BASE_DEX_CANDLES_UNVERIFIED','csv_sha256':sha(output),
      'source':'GeckoTerminal exact Base Uniswap V3 native pools via typed Alexandria connector (two completed pages per market).',
      'provenance_note':'Base chain 8453 pool addresses and token identity pinned by prior repo receipt; prices expressed in USDC token currency, UTC 4h opens. Connector typed historical records, not upstream HTTP bytes or full on-chain log reconstruction; source historic candles do not verify +60s executable quotes, fees, or prospective paper. Deduplicated exact inclusive pagination overlap and excluded unfinished latest candle. No interpolation. Raw source not redistributed; private research only, no commercial rights assertion.',
      'markets':{asset:market['pool'] for asset,market in MARKETS.items()},'last_complete_end_utc':iso(ts[-1]+STEP)}
    with manifest.open('x',encoding='utf-8') as f:json.dump(source_manifest,f,indent=2,sort_keys=True);f.write('\n')
    report={'schema_version':1,'classification':'NATIVE_BASE_DEX_INDEXED_HISTORICAL_CANDLES_NOT_EXECUTION_PROOF',
      'financial_decision':'NO-GO','live_trading':'DISABLED','capital_authorized_usd':0,
      'cutoff_utc':iso(CUTOFF),'source_pages':items,'markets':MARKETS,'quote_token':USDC,
      'complete_synchronized_4h_pairs':len(ts),'asset_rows':len(ts)*2,'missing_grid_intervals':0,
      'longest_contiguous_pairs':len(ts),'first_open_utc':iso(ts[0]),'last_open_utc':iso(ts[-1]),'last_complete_end_utc':iso(ts[-1]+STEP),
      'csv_sha256':sha(output),'replay_manifest_sha256':sha(manifest),'history_warmup_194_met':len(ts)>=194,
      'upstream_raw_http_bytes_verified':False,'onchain_log_reconstruction_verified':False,'cost_verified':False,
      'prospective_paper_days_qualified':0,'profitability_proved':False,'new_paid_service_purchased':False}
    with audit.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('pages','output','manifest','audit'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();print(json.dumps(normalize(a.pages,a.output,a.manifest,a.audit),indent=2))
if __name__=='__main__':main()
