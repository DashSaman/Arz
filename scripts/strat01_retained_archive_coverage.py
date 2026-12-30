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

CROSSCHECK_SHA = "cc4b4c9c37f166e4fc03820f8083aad53bd833144845d580179c67e3938c1060"


def utc(value: int) -> str:
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


def history_window(folder: Path) -> tuple[int, int]:
    """Read the fixed comparison's time envelope only. No raw candle is implied."""
    from scripts import strat01_native_provider_crosscheck as native

    audit = native.json_obj(native.checked_bytes(folder / "native_candle_source_audit.json", native.AUDIT_SHA))
    report = native.json_obj(native.checked_bytes(folder / "native_provider_crosscheck.json", CROSSCHECK_SHA))
    first = native.dt_epoch(audit["first_open_utc"])
    end = native.dt_epoch(audit["last_complete_end_utc"])
    if (audit["csv_sha256"] != native.NATIVE_SHA
            or report["native_source_audit_sha256"] != native.AUDIT_SHA
            or report["native_provider_csv_sha256"] != native.NATIVE_SHA
            or report["native_paired_contiguous_4h_slots"] * native.BAR != end - first):
        raise ValueError("Inconsistent historical window")
    return first, end


def gap_inventory(start, requests, complete, timely, window):
    """Partition missing observations through the last requested bar, end exclusive."""
    from scripts.strat01_investment_readiness import BAR_SECONDS as step, MAX_CAPTURE_FILES

    first, end = window
    targets, pairs, prompt = set(requests), set(complete), set(timely)
    if (not targets or not prompt <= pairs <= targets
            or any(type(t) is not int or t % step for t in (first, end, start, *targets))
            or first >= end
            or min(targets) < start or max(targets) - start >= MAX_CAPTURE_FILES * step):
        raise ValueError("Inconsistent capture grid")
    grid = range(start, max(targets) + step, step)
    gaps = []
    historical = 0
    for t in grid:
        if t in pairs:
            continue
        overlap = first <= t < end
        historical += int(overlap)
        reason = "REQUESTED_WITHOUT_PAIR" if t in targets else "NO_RETAINED_CAPTURE"
        opened = utc(t)
        if (gaps and gaps[-1]["end_exclusive_utc"] == opened
                and gaps[-1]["reason"] == reason and gaps[-1]["in_report_window"] == overlap):
            gaps[-1]["slots"] += 1
            gaps[-1]["end_exclusive_utc"] = utc(t + step)
        else:
            gaps.append({"start_utc": opened, "end_exclusive_utc": utc(t + step),
                         "slots": 1, "reason": reason, "in_report_window": overlap})
    return {
        "repeat_requests": len(requests) - len(targets),
        "missing_without_capture": len(grid) - len(targets),
        "requested_without_pair": len(targets - pairs),
        "historical_report_only": historical,
        "outside_historical_report": len(grid) - len(pairs) - historical,
        "unavailable_for_first_seen": len(grid) - len(pairs),
        "unavailable_for_one_hour_diagnostic": len(grid) - len(prompt),
        "historical_report_sha256": CROSSCHECK_SHA,
        "gaps": gaps,
    }


def summarize(source: Path, *, include_gaps: bool = False) -> dict:
    source=source.resolve()
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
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
    result = {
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

    if include_gaps:
        history = source / "reports/strat01/2026-12-28-native-dex-recovery"
        result["gap_inventory"] = gap_inventory(
            frozen, requested, seen, audit["operationally_timely_both_market_bar_starts"], history_window(history))
    return result


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT)
    p.add_argument('--gap-inventory', action='store_true',
                   help='Break down missing slots against the pinned historical report only')
    args=p.parse_args()
    print(json.dumps(summarize(args.source, include_gaps=args.gap_inventory),indent=2,sort_keys=True))
if __name__=='__main__':main()
