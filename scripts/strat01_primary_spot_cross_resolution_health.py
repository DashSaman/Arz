"""Offline diagnostic: match current completed 1h candles to retained native 6h.
A healthy instant is not continuous uptime or exchange readiness.
"""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from scripts import audit_independent_coinbase_spot as live
from scripts import strat01_primary_sixhour_source_audit as historic

HOUR = 3600


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def aggregate(rows, t):
    require(t % historic.STEP == 0 and all(t+i*HOUR in rows for i in range(6)),
            "incomplete or misaligned 6-hour interval")
    c = [live.candle_values(rows[t+i*HOUR]) for i in range(6)]
    return c[0][0], max(r[1] for r in c), min(r[2] for r in c), c[-1][3], sum(r[4] for r in c)


def compare(completed, history):
    common = [t for t in sorted(completed) if t % historic.STEP == 0 and t in history
              and all(t+i*HOUR in completed for i in range(6))]
    mismatched = []
    for t in common:
        if aggregate(completed, t) != history[t]:
            mismatched.append(t)
    return {"matched_complete_sixhour_windows": len(common) - len(mismatched),
            "compared_complete_sixhour_windows": len(common),
            "mismatch_sixhour_opens_utc": [historic.utc(t) for t in mismatched],
            "matched_windows_utc": [historic.utc(t) for t in common if t not in mismatched]}


def audit(raw: Path, inputs: Path):
    historical = historic.audit(inputs)
    raw_bytes = raw.read_bytes()
    records = live.strict_json(raw_bytes)
    require(isinstance(records, list) and len(records) == 4, "expected four source responses")
    results = {"classification":"COINBASE_POINT_IN_TIME_CROSS_RESOLUTION_ONLY", "pairs":{},
        "raw_normalized_response_sha256":hashlib.sha256(raw_bytes).hexdigest(),
        "verified_execution":False, "toobit_health_verified":False, "dex_health_verified":False,
        "continuous_uptime_verified":False, "prospective_paper_credit":0,
        "financial_decision":"NO-GO", "authorized_capital_usd":0}
    obs = []
    for pair in live.PAIRS:
        ca, bo = live.envelope(records,live.CANDLE,pair), live.envelope(records,live.BOOK,pair)
        c, b = ca["data"], bo["data"]
        cr = live.check_candles(c,{})
        br = live.check_book(b)
        cutoff = c["observed_at_ms"] // 1000 // HOUR * HOUR
        rows = {r["time"]:r for r in c["candles"] if r["time"] < cutoff}
        file = inputs / f"{pair}.csv"
        values = {}
        with file.open() as f:
            reader = csv.reader(f); require(next(reader)==["time","open","high","low","close","volume"],"bad history schema")
            for r in reader:
                values[int(r[0])] = tuple(Decimal(v) for v in r[1:])
        comparison = compare(rows,values)
        obs.extend([cr["observed_at_ms"],br["observed_at_ms"]])
        # empty previous-hourly-overlap diagnostic is not represented as a pass
        for key in ("prior_export_overlap","prior_export_mismatches","candle_window_valid"):
            cr.pop(key)
        results["pairs"][pair] = {"completed_hourly":cr,"book":br,"sixhour_cross_check":comparison,
            "historical_combined_csv_sha256":historical["assets"][pair]["combined_csv_sha256"],
            "provider_request_ids":[ca["providerRequestId"],bo["providerRequestId"]],
            "source_urls":[c["source_url"],b["source_url"]],"upstream_http_status":[200,200]}
    span = max(obs)-min(obs)
    results["observation_span_ms"] = span
    results["snapshot_status"] = ("PASS_SINGLE_CROSS_RESOLUTION_SNAPSHOT"
        if span <= 10000 and len({r["completed_hourly"]["last_completed_close_utc"] for r in results["pairs"].values()}) == 1
        and all(r["sixhour_cross_check"]["compared_complete_sixhour_windows"]>=2 and not r["sixhour_cross_check"]["mismatch_sixhour_opens_utc"]
                for r in results["pairs"].values()) else "FAIL_OR_INSUFFICIENT")
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--historical-inputs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    r=audit(a.source,a.historical_inputs)
    with a.output.open("x") as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    if r["snapshot_status"]!="PASS_SINGLE_CROSS_RESOLUTION_SNAPSHOT":raise SystemExit(1)


if __name__=="__main__":main()
