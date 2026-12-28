"""Offline-only validation of retained, authorized Coinbase 6-hour exports.

No network, account, funding, trading or venue approval. Only aggregate
diagnostic receipts are exported; raw prices and page bytes remain local.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ASSETS = ("BTC-USD", "ETH-USD")
STEP = 21600
START = "2018-01-01T00:00:00Z"
END = "2026-12-27T18:00:00Z"
HEADER = b"time,open,high,low,close,volume\n"
SOURCE = "Coinbase Exchange via authorized data connector"
SCOPE = "HISTORICAL_COINBASE_USD_SPOT_NOT_TOOBIT_NO_EXECUTION"
PAGE_MAX = 3000


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def strict_json(data):
    def pairs(xs):
        result = {}
        for k, v in xs:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result

    def invalid(_):
        raise ValueError("nonfinite JSON value")
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def epoch(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    require(t.utcoffset() is not None and t.utcoffset().total_seconds() == 0,
            "non-UTC or missing timezone")
    require(t.microsecond == 0, "subsecond boundary")
    return int(t.timestamp())


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def split_pages(start, end):
    require(start % STEP == end % STEP == 0 and start <= end, "invalid acquisition grid")
    for t in range(start, end + 1, PAGE_MAX * STEP):
        n = min(PAGE_MAX, (end - t) // STEP + 1)
        yield t, t + (n - 1) * STEP, n


def validate_rows(raw, start, end):
    rows = {}
    last = None
    require(raw and raw.endswith(b"\n"), "empty or unterminated CSV")
    text = raw.decode("ascii")
    for r in csv.reader(io.StringIO(text)):
        require(len(r) == 6 and all(v and v == v.strip() for v in r), "malformed candle")
        require(r[0].isdigit(), "noninteger time")
        t = int(r[0])
        require(start <= t <= end and t % STEP == 0 and (last is None or t > last),
                "out-of-range, duplicate or out-of-order candle")
        o, h, l, c, volume = (Decimal(v) for v in r[1:])
        require(all(v.is_finite() for v in (o, h, l, c, volume)), "nonfinite numeric value")
        require(0 < l <= min(o, c) <= max(o, c) <= h and volume >= 0, "invalid OHLC or volume")
        rows[t] = volume > 0
        last = t
    return rows


def validate_page(raw, m, pair, page, start, end, count):
    require(m["provider"] == SOURCE and m["data_scope"] == SCOPE
            and m["product_id"] == pair and m["granularity"] == STEP
            and type(m["page"]) is int and m["page"] == page, "wrong source identity")
    require(epoch(m["requested_start"]) == epoch(m["provider_reported_start"]) == start
            and epoch(m["requested_end_inclusive"]) == epoch(m["provider_reported_end"]) == end
            and type(m["expected_buckets"]) is int and m["expected_buckets"] == count,
            "wrong source range")
    require(m["provider_reported_next_start"] is None, "unfinished acquisition page")
    require(type(m["provider_reported_observed_at_ms"]) is int
            and m["provider_reported_observed_at_ms"] >= (end + STEP) * 1000,
            "unclosed source period")
    require(type(m["upstream_request_count"]) is int
            and 1 <= m["upstream_request_count"] <= 10
            and m["upstream_request_count"] == (count + 299) // 300, "unverified page request count")
    require(isinstance(m["connector_request_id"], str) and m["connector_request_id"], "missing connector receipt")
    require(m["connector_reported_http_status"] in (None, 200), "documented HTTP failure")
    u = urlsplit(m["source_url"])
    require((u.scheme, u.netloc, u.path, u.fragment) ==
            ("https", "api.exchange.coinbase.com", f"/products/{pair}/candles", ""), "incorrect origin")
    q = parse_qs(u.query, strict_parsing=True)
    require(set(q) == {"granularity", "start", "end"} and q["granularity"] == [str(STEP)]
            and len(q["start"]) == len(q["end"]) == 1
            and epoch(q["start"][0]) == start
            and epoch(q["end"][0]) == min(end, start + 299 * STEP), "wrong first upstream page URL")
    require(sha(raw) == m["normalized_csv_sha256"], "page digest mismatch")
    rows = validate_rows(raw, start, end)
    require(type(m["emitted_rows"]) is int and len(rows) == m["emitted_rows"] <= count, "page row count mismatch")
    if len(rows) < count:
        require(any(w.get("code") == "sparse_buckets" for w in m["warnings"]), "unmarked sparse page")
    return rows


def full_day_segments(valid):
    days = sorted(t for t in valid if t % 86400 == 0 and all(t + i * STEP in valid for i in range(4)))
    runs = []
    for day in days:
        if not runs or day != runs[-1][-1] + 86400:
            runs.append([])
        runs[-1].append(day)
    return [{"start_utc": utc(r[0]), "end_exclusive_utc": utc(r[-1]+86400), "days": len(r)}
            for r in runs]


def audit(base: Path, start=START, end=END):
    st, et = epoch(start), epoch(end)
    expected = set(range(st, et + 1, STEP))
    windows = list(split_pages(st, et))
    report = {"scope": SCOPE, "source": SOURCE, "requested_start": start, "requested_end_inclusive": end,
              "granularity_seconds": STEP, "expected_per_asset": len(expected), "assets": {},
              "raw_redistributed": False, "source_first_seen_verified": False, "execution_cost_verified": False,
              "continuous_uptime_verified": False, "toobit_data_verified": False, "paper_credit": 0,
              "financial_decision": "NO-GO", "authorized_capital_usd": 0}
    valids = []
    for pair in ASSETS:
        meta_bytes = (base / f"{pair}.meta.json").read_bytes()
        combined = (base / f"{pair}.csv").read_bytes()
        metadata = strict_json(meta_bytes)
        require(metadata["product_id"] == pair and metadata["granularity"] == STEP
                and metadata["expected_buckets"] == len(expected)
                and epoch(metadata["requested_start"]) == st and epoch(metadata["requested_end"]) == et
                and len(metadata["pages"]) == len(windows)
                and sha(combined) == metadata["csv_sha256"], "invalid combined metadata/digest")
        pieces = []
        rows = {}
        receipts = []
        for i, (a, b, n) in enumerate(windows, 1):
            p = base / "pages" / f"{pair}.{i}.csv"
            raw = p.read_bytes()
            pm = strict_json(Path(str(p) + ".meta.json").read_bytes())
            require(pm == metadata["pages"][i-1], "page metadata mismatch")
            r = validate_page(raw, pm, pair, i, a, b, n)
            require(not (set(rows) & set(r)), "page overlap")
            rows.update(r)
            pieces.append(raw)
            receipts.append(pm)
        require(combined == HEADER + b"".join(pieces), "combined file not byte-exact concatenation")
        require(len(rows) == metadata["emitted_rows"], "combined count mismatch")
        valid = {t for t, usable in rows.items() if usable}
        missing = sorted(expected - rows.keys())
        zero = sorted(t for t, usable in rows.items() if not usable)
        require(sorted(epoch(x) for x in metadata["missing_bucket_opens_utc"]) == missing
                and sorted(epoch(x) for x in metadata["zero_volume_bucket_opens_utc"]) == zero, "gap manifest mismatch")
        valids.append(valid)
        report["assets"][pair] = {"expected": len(expected), "emitted": len(rows),
            "positive_volume_valid": len(valid), "missing_bucket_opens_utc": [utc(t) for t in missing],
            "zero_volume_bucket_opens_utc": [utc(t) for t in zero],
            "combined_csv_sha256": sha(combined), "combined_metadata_sha256": sha(meta_bytes),
            "pages": receipts}
    paired = valids[0] & valids[1]
    report["paired_positive_volume_valid"] = len(paired)
    report["paired_missing_or_invalid"] = len(expected - paired)
    report["full_utc_day_segments"] = full_day_segments(paired)
    report["classification"] = "COMPLETE_GRID_AUDIT_WITH_EXPLICIT_GAPS_NOT_EXECUTION"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.input_dir)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
