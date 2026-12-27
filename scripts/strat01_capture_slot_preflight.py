#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fail-closed actual-clock slot decision for redundant STRAT-01 capture.

Pure read-only standard-library preflight. Does not retrieve a candle, create a
market source timestamp, synthesize missing bars, sign a transaction, or prove
profitability. GitHub schedule times are NOT independent provider first-seen.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from scripts.strat01_base_identity_forward import START_OOS, BAR, _utc_bar_start
from scripts.strat01_investment_readiness import (
    MAX_BYTES_PER_CAPTURE, SOURCE_LAG_DIAGNOSTIC_SEC, audit_capture_dir, read_strict
)

# Operational source protection only. This does not change the frozen
# strategy, excuse any missing candle, or authorize a different provider.
PAIR_SOURCE_OUTAGE_FAILED_SLOTS = 6
PAIR_SOURCE_OUTAGE_COOLDOWN_SEC = 24 * 60 * 60
PROVIDER_ACCESS_STOP_ERRORS = frozenset({
    "BoundedError:HTTP_403", "BoundedError:HTTP_429", "BoundedError:HTTP_529",
    "BoundedError:PROVIDER_ACCESS_STOPPED", "BoundedError:OVERSIZE_RESPONSE",
})


def _source_health(source_dir: Path, manifest: list[dict], now_unix: int) -> dict:
    """Assess retained first-seen observations; never make provider requests.

    The cause of missing paired candles remains unknown. Count distinct
    attempted slots, not duplicate backup runs; only a genuinely complete
    paired observation resets the gap. A current, explicit access refusal
    is not retried on a timer.
    """
    records=[]
    for row in manifest:
        seen=int(datetime.fromisoformat(row["first_seen"]).timestamp())
        records.append((seen,row))
    records.sort(key=lambda pair:(pair[0],pair[1]["filename"]))
    last_seen=records[-1][0] if records else None
    complete=[(seen,row) for seen,row in records if row["two_asset_bar_received"]]
    last_pair=complete[-1][0] if complete else None
    paired_slots={row["closed_bar_start"] for _,row in complete}
    failed_slots={
        row["closed_bar_start"] for seen,row in records
        if (last_pair is None or seen>last_pair)
        and not row["two_asset_bar_received"]
        and row["closed_bar_start"] is not None
        and row["closed_bar_start"] not in paired_slots
    }

    # Inspect the current gap's exact, already-audited observations. Verify file
    # identity again rather than trusting a path that might have changed.
    # A later failed observation must not erase a refusal within this current
    # unresolved gap. A previously retained complete pair starts a new gap;
    # older, superseded observations are not reclassified as current refusals.
    access_stop=False
    for seen,row in records:
        if last_pair is not None and seen<last_pair:
            continue
        doc,digest=read_strict(source_dir / row["filename"],MAX_BYTES_PER_CAPTURE)
        if digest!=row["sha256"]:
            raise ValueError("Source changed during provider health audit: FAIL_CLOSED")
        body=doc["data"]
        errors=[body.get("base_rpc_error")]
        for key in ("provider_candles","quotes"):
            errors.extend(x.get("error") for x in body.get(key,[]) if type(x) is dict)
        network=body.get("network_cost_source")
        if type(network) is dict:
            errors.append(network.get("reason"))
        access_stop=access_stop or any(type(error) is str and error in PROVIDER_ACCESS_STOP_ERRORS
                                      for error in errors)
    persistent=len(failed_slots)>=PAIR_SOURCE_OUTAGE_FAILED_SLOTS
    cooldown_until=(last_seen+PAIR_SOURCE_OUTAGE_COOLDOWN_SEC
                    if persistent and last_seen is not None else None)
    cooling=(cooldown_until is not None and now_unix<cooldown_until)
    return {
        "classification":"PAIR_SOURCE_AVAILABILITY_DIAGNOSTIC_NOT_MARKET_DATA",
        "state":("PROVIDER_ACCESS_REVIEW_REQUIRED" if access_stop else
                 "PAIR_SOURCE_OUTAGE_COOLDOWN" if cooling else
                 "PAIR_SOURCE_OUTAGE_RECHECK_DUE" if persistent else
                 "NO_PERSISTENT_PAIR_SOURCE_OUTAGE_OBSERVED"),
        "last_retained_observation_unix":last_seen,
        "last_complete_paired_observation_unix":last_pair,
        "distinct_failed_slots_after_last_pair":len(failed_slots),
        "outage_trigger_distinct_slots":PAIR_SOURCE_OUTAGE_FAILED_SLOTS,
        "cooldown_seconds":PAIR_SOURCE_OUTAGE_COOLDOWN_SEC,
        "earliest_same_source_recheck_unix":None if access_stop else cooldown_until,
        "cause_of_missing_market_data_proven":False,
        "replacement_provider_authorized":False,
    }


def decide(source_dir: Path, now_unix: int) -> dict:
    """Skip a redundant attempt or suspend repeated unavailable-source probes.

    All checks derive from the actual runner wall clock and strict source
    filename/body verification; never rely on nominal GitHub cron time.
    """
    if type(now_unix) is not int or now_unix < START_OOS:
        raise ValueError("Invalid/non-frozen actual wall clock")
    slot = _utc_bar_start(now_unix)
    if slot is None:
        return {
            "schema_version": 1,
            "classification": "RUNTIME_SLOT_PREFLIGHT_NOT_MARKET_DATA",
            "decision": "NO_CLOSED_OOS_BAR",
            "capture": False,
            "actual_wall_clock_utc":datetime.fromtimestamp(now_unix,timezone.utc).isoformat(),
            "target_bar_start_unix":None,
            "matching_timely_source_files":[],
            "financial_decision":"NO-GO",
            "live_trading":"DISABLED",
            "real_capital_authorized_usd":0,
            "qualifying_paper_days":0
        }
    if slot%BAR or slot + BAR > now_unix:
        raise AssertionError("Preflight selected an unclosed or unaligned bar")
    evidence = audit_capture_dir(source_dir)
    # The 'missing directory' response is an ordinary first-run state, not a
    # permission to ignore previously recorded corruption or revisions.
    unexpected_errors=[x for x in evidence["errors"]
                       if x != "NO_SCHEDULED_APPEND_FILE_PRESENT"]
    if unexpected_errors or evidence["conflicts"]:
        raise ValueError("Recorded market source invalid or revised: FAIL_CLOSED")
    # The offline auditor intentionally supports retrospective examination.
    # A runtime decision additionally requires every retained observation to
    # exist by its explicit clock, including HTTP receipts after collection
    # started. Never let a clock-drifted/future record suppress collection.
    decision_clock=datetime.fromtimestamp(now_unix,timezone.utc)
    for record in evidence["source_manifest"]:
        if (datetime.fromisoformat(record["first_seen"]) > decision_clock
                or any(record["closed_bar_start"] + BAR + lag > now_unix
                       for lag in record["observed_bar_close_lag_seconds"].values())):
            raise ValueError("Recorded source observed after actual runtime clock: FAIL_CLOSED")
    matches=[x for x in evidence["source_manifest"]
             if x["closed_bar_start"]==slot
             and x["two_asset_bar_received"]
             and x["operational_timeliness_1h_both_assets"]]
    if len(matches)>1 and len({x["sha256"] for x in matches})>1:
        # Even identical candle hashes can differ in metadata/time; preserve
        # both, but don't claim independent schedule/profit verification.
        pass
    redundant=bool(matches)
    health=_source_health(source_dir,evidence["source_manifest"],now_unix)
    if health["state"]=="PROVIDER_ACCESS_REVIEW_REQUIRED":
        decision="PROVIDER_ACCESS_REVIEW_REQUIRED"
    elif redundant:
        decision="ALREADY_PAIRED_TIMELY_SKIP_DUPLICATE"
    elif health["state"]=="PAIR_SOURCE_OUTAGE_COOLDOWN":
        decision="PAIR_SOURCE_OUTAGE_COOLDOWN"
    elif health["state"]=="PAIR_SOURCE_OUTAGE_RECHECK_DUE":
        decision="CAPTURE_ONCE_AFTER_SOURCE_OUTAGE_COOLDOWN"
    else:
        decision="CAPTURE_ONCE_AT_ACTUAL_CLOCK"
    return {
        "schema_version": 1,
        "classification": "RUNTIME_SLOT_PREFLIGHT_NOT_MARKET_DATA",
        "decision":decision,
        "capture":decision in ("CAPTURE_ONCE_AT_ACTUAL_CLOCK","CAPTURE_ONCE_AFTER_SOURCE_OUTAGE_COOLDOWN"),
        "actual_wall_clock_utc":datetime.fromtimestamp(now_unix,timezone.utc).isoformat(),
        "target_bar_start_unix":slot,
        "target_bar_closed_at_unix":slot+BAR,
        "matching_timely_source_files":[{"file":x["filename"],"sha256":x["sha256"]}
                                        for x in matches],
        "existing_source_file_count":evidence["file_count"],
        "existing_valid_paired_bar_count":len(evidence["complete_both_asset_bar_starts"]),
        "existing_longest_contiguous_timely":evidence["max_consecutive_operationally_timely_bars"],
        "operational_lag_diagnostic_seconds":SOURCE_LAG_DIAGNOSTIC_SEC,
        "source_health":health,
        "source_publication_independently_verified":False,
        "read_only_quoter_is_filled_order":False,
        "financial_decision":"NO-GO",
        "live_trading":"DISABLED",
        "real_capital_authorized_usd":0,
        "qualifying_paper_days":0
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",type=Path,default=Path("reports/strat01/forward"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--now-unix",type=int,default=None,
                        help="Synthetic regression clock only; omit for GitHub runtime")
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Never overwrite a prior slot decision")
    at=int(time.time()) if args.now_unix is None else args.now_unix
    record=decide(args.source_dir,at)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+"\n",
                           encoding="utf-8")
    print(json.dumps({"decision":record["decision"],
                      "capture":record["capture"],
                      "target":record["target_bar_start_unix"],
                      "existing_paired":record.get("existing_valid_paired_bar_count",0),
                      "financial_decision":"NO-GO"},sort_keys=True))


if __name__=="__main__":
    main()
