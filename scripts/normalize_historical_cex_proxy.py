#!/usr/bin/env python3
"""Normalize two pinned public Git blobs for private, diagnostic research only.

No download, interpolation, credentials, actual DEX identity or execution proof.
The raw archive has no explicit license or audited chain of custody; do not
redistribute it. BTC/ETH USDT prices are not Base cbBTC/WETH/USDC pool prices.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

REPO = "yanniedog/binance-historical-OHLCV-data"
REV = "646927e67424160b328658cd43c8a135e639374e"
PINS = {
    "WETH": ("ETHUSDT_4h.csv", "3ef195f0ed47447fb2e692b9c80d5e59ba190a82",
             "9aa4ad3b5063c02330aa2ad525969fa3e9399d5a726cb405760f746766d8fbf7"),
    "cbBTC": ("BTCUSDT_4h.csv", "c641ada081d9ebaa780473915d1071ff622d6f98",
              "d03e5a5461eb35f81c303b6ec1b1d20e3c9ce8cfe06cfb6d3915c927e1f6790d"),
}
STEP = 14400

def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def validate_rows(path: Path, sha: str, sha256: str) -> list[tuple[int, str, str, str, str]]:
    raw = path.read_bytes()
    if git_blob_id(raw) != sha or hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError(f"{path.name}: immutable source hash mismatch")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["timestamp", "open", "high", "low", "close", "volume"]:
            raise ValueError("unexpected source header")
        rows = []
        last = None
        for line in reader:
            if None in line or any(v is None for v in line.values()):
                raise ValueError("malformed source fields")
            dt = datetime.strptime(line["timestamp"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            ts = int(dt.timestamp())
            o, h, l, c, v = [float(line[key]) for key in ("open", "high", "low", "close", "volume")]
            if ts % STEP or (last is not None and ts <= last):
                raise ValueError("invalid or duplicate candle timestamp")
            if not (all(math.isfinite(x) for x in (o,h,l,c,v)) and 0 < l <= min(o,c) <= max(o,c) <= h and v >= 0):
                raise ValueError("invalid OHLCV")
            rows.append((ts,line["open"],line["high"],line["low"],line["close"]))
            last = ts
        if not rows:
            raise ValueError("empty source")
        return rows

def iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def normalize(source: Path, output: Path, manifest: Path) -> dict:
    inputs = {(source / pin[0]).resolve() for pin in PINS.values()}
    destinations = {output.resolve(), manifest.resolve()}
    if len(destinations) != 2 or inputs & destinations or output.exists() or manifest.exists():
        raise ValueError("destinations must be distinct, new, and not source inputs")
    bars = {asset: validate_rows(source / pin[0], pin[1], pin[2]) for asset, pin in PINS.items()}
    stamps = [r[0] for r in bars["WETH"]]
    if stamps != [r[0] for r in bars["cbBTC"]]:
        raise ValueError("source timestamps are not exactly synchronized")
    gaps = [{"after_open_utc":iso(a),"before_open_utc":iso(b),"missing_4h_bars":(b-a)//STEP-1}
            for a,b in zip(stamps,stamps[1:]) if b-a != STEP]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", newline="", encoding="utf-8") as f:
        writer=csv.writer(f, lineterminator="\n")
        writer.writerow(["asset","ts","open","high","low","close"])
        for asset in PINS:
            for row in bars[asset]:
                writer.writerow([asset,*row])
    info = {
      "schema_version": 1,
      "dataset_class": "CEX_PROXY",
      "csv_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
      "source": f"https://github.com/{REPO}/tree/{REV}",
      "provenance_note": "Public third-party files labeled Binance OHLCV; Git blob and SHA256 verified; upstream exchange origin and timestamp timezone not attested by mirror. Naive 4h timestamps interpreted as UTC Binance-style bar opens. Not Base DEX, no actual costs or fill evidence. Raw data not redistributed; no explicit license; local diagnostic use only.",
      "markets": {"WETH": "ETHUSDT", "cbBTC": "BTCUSDT"},
      "last_complete_end_utc": iso(stamps[-1] + STEP),
      "first_open_utc": iso(stamps[0]),
      "last_open_utc": iso(stamps[-1]),
      "synchronized_pairs": len(stamps),
      "missing_grid_bars": sum(g["missing_4h_bars"] for g in gaps),
      "gaps": gaps,
      "source_pins":{asset:{"path":p[0],"git_blob_sha1":p[1],"sha256":p[2]} for asset,p in PINS.items()},
      "volume_retained_in_private_source_only": True,
      "no_interpolation": True,
      "not_oos": True,
      "investment_qualified": False,
    }
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(info,indent=2,sort_keys=True)+"\n")
    return info

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(normalize(a.source,a.output,a.manifest),indent=2))
