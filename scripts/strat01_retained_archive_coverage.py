#!/usr/bin/env python3
"""Summarize existing STRAT-01 archived observations without disclosing prices.

Read-only, offline, no network orders, no new data, no trading decision. Reuses
repository's strict source auditor. Only aggregate counts, range endpoints and
source hashes are emitted. Never fills gaps or qualifies a paper trading day.
Run from an Arz checkout: python scripts/strat01_retained_archive_coverage.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

def utc(value: int) -> str:
    return datetime.fromtimestamp(value, timezone.utc).isoformat()

def summarize(source: Path) -> dict:
    source=source.resolve()
    sys.path.insert(0,str(source))
    from scripts.strat01_investment_readiness import (
        audit_capture_dir, BAR_SECONDS, FROZEN_START, WARMUP_BARS, MIN_FORWARD_DAYS)
    archive=source/'reports/strat01/forward'
    identity=source/'reports/strat01/2026-10-27-base-identity-observed.json'
    audit=audit_capture_dir(archive)
    if audit['errors']:
        raise ValueError(f'Archive validation errors: {len(audit["errors"])}')
    seen=sorted(audit['complete_both_asset_bar_starts'])
    requested=[r['closed_bar_start'] for r in audit['source_manifest'] if r['closed_bar_start'] is not None]
    if not seen or not requested:
        raise ValueError('No valid paired bars and request range to summarize')
    frozen=int(FROZEN_START.timestamp());last_requested=max(requested)
    grid_slots=(last_requested-frozen)//BAR_SECONDS+1
    within_range=(seen[-1]-seen[0])//BAR_SECONDS+1
    leading=(seen[0]-frozen)//BAR_SECONDS
    trailing=(last_requested-seen[-1])//BAR_SECONDS
    manifest_bytes=json.dumps([{'filename': row['filename'],'sha256':row['sha256']}
        for row in audit['source_manifest']],sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    return {
        'evidence_category':'LOCAL_EXISTING_RETAINED_ARCHIVE_AGGREGATE_NOT_HISTORICAL_BACKTEST',
        'chain':'Base','chain_id':8453,'exchange':'Uniswap V3','fee_ppm':500,
        'markets':{
            'WETH':{'pool_address':'0xd0b53d9277642d899df5c87a3966a349a798f224','provider_pair_id':4564367},
            'cbBTC':{'pool_address':'0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef','provider_pair_id':4705508}},
        'bar_seconds':BAR_SECONDS,
        'source_archive_path':'reports/strat01/forward',
        'source_capture_files':audit['file_count'],'valid_source_files':audit['valid_source_files'],
        'source_manifest_canonical_filename_and_sha256_list_sha256':hashlib.sha256(manifest_bytes).hexdigest(),
        'identity_file_path':'reports/strat01/2026-10-27-base-identity-observed.json',
        'identity_file_sha256':hashlib.sha256(identity.read_bytes()).hexdigest(),
        'first_preregistered_bar_start_utc':utc(frozen),'last_requested_bar_start_utc':utc(last_requested),
        'first_complete_bar_start_utc':utc(seen[0]),'last_complete_bar_start_utc':utc(seen[-1]),
        'last_complete_bar_close_utc':utc(seen[-1]+BAR_SECONDS),
        'expected_4h_slots':grid_slots,'distinct_paired_complete_4h_bars':len(seen),
        'missing_expected_slots':grid_slots-len(seen),
        'missing_leading_slots':leading,'missing_internal_slots':within_range-len(seen),
        'missing_trailing_slots':trailing,'internal_gap_intervals':len(audit['observed_candle_grid_gaps']),
        'conflicted_bar_slots_excluded':len(audit['conflicts']),
        'both_assets_operationally_timely_1h_bars':len(audit['operationally_timely_both_market_bar_starts']),
        'longest_complete_consecutive_bars':audit['max_consecutive_complete_both_asset_bars'],
        'longest_timely_consecutive_bars':audit['max_consecutive_operationally_timely_bars'],
        'maximum_observed_lag_seconds':audit['max_observed_bar_close_to_source_lag_seconds'],
        'required_contiguous_warmup_bars':WARMUP_BARS,'required_new_forward_days':MIN_FORWARD_DAYS,
        'full_historical_continuous_warmup_verified':False,
        'provider_original_publication_proven':False,
        'source_exact_20USDC_execution_fee_paid_verified':False,
        'qualified_trading_days':0,'profit_or_compounding_verified':False,
        'source_transport_bytes_revalidated':False,'new_market_data_obtained':False,
        'financial_decision':'NO-GO','live_trading':'DISABLED',
        'rights_note':'Private local analysis of retained observations; no assertion of provider commercial-use or redistribution rights.'}

def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT)
    args=p.parse_args()
    print(json.dumps(summarize(args.source),indent=2,sort_keys=True))
if __name__=='__main__':main()
