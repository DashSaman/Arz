"""Reproduce the price-consistency diagnostic with lawfully obtained exact input bytes.

This script neither fetches nor contains market data, and computes no strategy outcomes.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import statistics as st
from pathlib import Path

EXPECTED = {
    "btc": {
        "proxy": ("BTCUSDT_4h.csv", "d03e5a5461eb35f81c303b6ec1b1d20e3c9ce8cfe06cfb6d3915c927e1f6790d", "c641ada081d9ebaa780473915d1071ff622d6f98"),
        "reference": ("btc.csv", "06495ff8e643432e6948b7b4686ce44fc106217287dabdc1b38351d9ddec46c3", "5e50f336d268e1f3a38e9885b5aaef36de529700"),
    },
    "eth": {
        "proxy": ("ETHUSDT_4h.csv", "9aa4ad3b5063c02330aa2ad525969fa3e9399d5a726cb405760f746766d8fbf7", "3ef195f0ed47447fb2e692b9c80d5e59ba190a82"),
        "reference": ("eth.csv", "46b18f3df967405374b1f6ee8a3d11ee1b7a5b176ac9fb4342caf6bf8648f2cc", "d8e4f389b37626f432a923805e5cc5fa2ad5490b"),
    },
}
HOURS = {0, 4, 8, 12, 16, 20}

def finite(x):
    try:
        v = float(x)
        return v if math.isfinite(v) and v > 0 else None
    except (ValueError, TypeError):
        return None

def hash_sha(path):
    b = path.read_bytes()
    return dict(sha256=hashlib.sha256(b).hexdigest(),
                git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),
                bytes=len(b))

def verify(directory, record):
    name, expected_sha256, expected_git = record
    path = directory / name
    got = hash_sha(path)
    if got['sha256'] != expected_sha256 or got['git_blob_sha1'] != expected_git:
        raise ValueError(f"{name}: exact expected input hash mismatch")
    return path, got

def load_proxy(path):
    grouped = {}
    seen = set()
    previous = None
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != ['timestamp','open','high','low','close','volume']:
            raise ValueError(f"{path.name}: unexpected OHLCV schema")
        for row in reader:
            t = dt.datetime.fromisoformat(row['timestamp'])
            if (t.tzinfo is not None or t.hour not in HOURS or
                t.minute or t.second or t.microsecond):
                raise ValueError(f"{path.name}: timestamp not naive UTC-style 4h grid: {t}")
            if t in seen or (previous is not None and t <= previous):
                raise ValueError(f"{path.name}: duplicate/nonmonotonic timestamp: {t}")
            seen.add(t)
            previous = t
            close = finite(row['close'])
            if close is None:
                raise ValueError(f"{path.name}: invalid close at {t}")
            grouped.setdefault(t.date(), {})[t.hour] = close
    if not grouped:
        raise ValueError(f"{path.name}: no OHLCV records")
    closes = {d:r[20] for d,r in grouped.items() if set(r) == HOURS}
    return closes, len(grouped)-len(closes)

def load_reference(path):
    pmap, rmap = {}, {}
    previous = None
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not {"time","PriceUSD","ReferenceRateUSD"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path.name}: missing expected reference schema")
        for row in reader:
            d = dt.date.fromisoformat(row['time'])
            if d in pmap or (previous is not None and d <= previous):
                raise ValueError(f"{path.name}: duplicate/nonmonotonic reference day: {d}")
            previous = d
            pmap[d] = finite(row['PriceUSD'])
            rmap[d] = finite(row['ReferenceRateUSD'])
    if not pmap:
        raise ValueError(f"{path.name}: no reference records")
    return pmap, rmap

def stats(pairs):
    a = sorted(abs(c/m-1)*100 for _,c,m in pairs)
    if not a:
        return {'n':0}
    return dict(n=len(a), first=str(pairs[0][0]), last=str(pairs[-1][0]),
                median_absolute_relative_deviation_pct=st.median(a),
                p95_absolute_relative_deviation_pct=st.quantiles(a,n=100,method='inclusive')[94] if len(a)>1 else a[0],
                max_absolute_relative_deviation_pct=max(a),
                mean_absolute_relative_deviation_pct=st.mean(a))

def run(proxy_dir, reference_dir):
    results = {}
    for asset, pins in EXPECTED.items():
        p, psha = verify(proxy_dir, pins["proxy"])
        cp, csha = verify(reference_dir, pins["reference"])
        closes, incomplete = load_proxy(p)
        pmap,rmap = load_reference(cp)
        if not closes:
            raise ValueError(f"{asset}: no complete UTC proxy days")
        out = dict(csv_mirror=psha, coinmetrics_csv=csha,
                   reference_valid_price_n=sum(v is not None for v in pmap.values()),
                   complete_proxy_UTC_days=len(closes), incomplete_proxy_UTC_days_excluded=incomplete,
                   first_complete_proxy_day=str(min(closes)), last_complete_proxy_day=str(max(closes)), comparison={})
        for metric,m in [('PriceUSD',pmap),('ReferenceRateUSD',rmap)]:
            for shift in (0,1):
                pairs = [(d,c,m[d+dt.timedelta(days=shift)]) for d,c in sorted(closes.items())
                         if m.get(d+dt.timedelta(days=shift)) is not None]
                out['comparison'][str(shift)+'_day_shift_'+metric] = stats(pairs)
        if not out['comparison']['0_day_shift_PriceUSD']['n']:
            raise ValueError(f"{asset}: no shared PriceUSD dates")
        results[asset] = out
    return {
        'class':'SOURCE_PRICE_LEVEL_CONSISTENCY_DIAGNOSTIC_ONLY',
        'primary_convention':'Proxy timestamp interpreted as candle OPEN UTC; 20:00 last 4h close is end of same UTC calendar date. Coin Metrics PriceUSD daily end-of-day same calendar date; ReferenceRateUSD same value dated next day instant. Check both dated variants explicitly. No alignment chosen from return performance.',
        'method':'Require all six UTC 4h opens and finite positive closes per date; compare last close to Coin Metrics valid PriceUSD (no fallback); absolute relative difference = 100*abs(proxy_close / CM_price - 1); p95 inclusive linear interpolation. Also compare ReferenceRateUSD to demonstrate metric-label difference.',
        'source_documentation':'https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/market/priceusd.md',
        'limits':'Source-level plausibility only; cross-provider prices can differ, shared constituent exchanges possible, no independent official provider byte/checksum attestation or intraday OHLCV validation; dates all before end of prior Arz historical CEX research; never Base DEX execution/fill evidence.',
        'results':results,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy-dir", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    # Do NOT overwrite any input path (including a symlink alias).
    inputs = {(d / pin[0]).resolve() for pins in EXPECTED.values()
              for d,pin in ((args.proxy_dir,pins['proxy']),(args.reference_dir,pins['reference']))}
    if args.out.resolve() in inputs:
        parser.error("--out must not overwrite an input file")
    data = run(args.proxy_dir,args.reference_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(data,indent=2)+'\n',encoding="utf-8")

if __name__ == "__main__":
    main()
