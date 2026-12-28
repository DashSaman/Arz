"""Offline-only, point-in-time audit of authorized Coinbase Exchange exports.

No networking, trading, credentials, venue readiness promotion, or raw data publishing.
The snapshot checks are diagnostics; they cannot establish future availability or fills.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

PAIRS = ("BTC-USD", "ETH-USD")
PROVIDER = "api-exchange-coinbase-com"
CANDLE = "markets/get_candles"
BOOK = "markets/get_order_book"
HOUR = 3600
BOOK_MAX_AGE_SECONDS = Decimal(10)
HYPOTHETICAL_NOTIONAL = Decimal(20)
MIN_PRIOR_OVERLAP = 20


def dec(v: Any) -> Decimal:
    if isinstance(v, bool) or v is None:
        raise ValueError("not a number")
    d = Decimal(str(v))
    if not d.is_finite() or d <= 0:
        raise ValueError("nonpositive or nonfinite")
    return d


def epoch(v: str) -> Decimal:
    t = datetime.fromisoformat(v.replace("Z", "+00:00"))
    if t.utcoffset() is None or t.utcoffset().total_seconds() != 0:
        raise ValueError("expected UTC timestamp")
    return Decimal(str(t.timestamp()))


def utc(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")


def integer(v: Any) -> int:
    if type(v) is not int:
        raise ValueError("expected integer")
    return v


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strict_json(raw: bytes) -> Any:
    def pairs(xs):
        result = {}
        for k, v in xs:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k] = v
        return result

    def invalid(_):
        raise ValueError("nonfinite JSON value")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def source_url_check(data: dict, capability: str, pair: str) -> None:
    u = urlsplit(data["source_url"])
    if (u.scheme, u.netloc, u.fragment) != ("https", "api.exchange.coinbase.com", ""):
        raise ValueError("wrong source URL origin")
    stem = f"/products/{pair}"
    q = parse_qs(u.query, strict_parsing=True)
    if capability == CANDLE:
        if u.path != stem + "/candles" or q != {
            "granularity": ["3600"], "start": [data["start"]], "end": [data["end"]]
        }:
            raise ValueError("wrong candle source URL path or query")
        cutoff = integer(data["observed_at_ms"]) // 1000 // HOUR * HOUR
        if epoch(data["start"]) != cutoff - 24 * HOUR or epoch(data["end"]) != cutoff:
            raise ValueError("wrong candle source range")
    elif capability == BOOK:
        if u.path != stem + "/book" or q != {"level": ["2"]}:
            raise ValueError("wrong book source URL path or query")
    else:
        raise ValueError("unexpected capability")


def candle_values(r: dict) -> tuple[Decimal, ...]:
    values = tuple(dec(r[k]) for k in ("open", "high", "low", "close", "volume"))
    o, h, l, c, _ = values
    if not l <= min(o, c) <= max(o, c) <= h:
        raise ValueError("invalid OHLC")
    return values


def envelope(records: list[dict], capability: str, pair: str) -> dict:
    match = [r for r in records if r.get("provider") == PROVIDER
             and r.get("capability") == capability
             and isinstance(r.get("data"), dict)
             and r["data"].get("product_id") == pair]
    if len(match) != 1 or match[0].get("upstreamStatus") != 200:
        raise ValueError(f"{pair} {capability}: missing/duplicate/non-200 response")
    source_url_check(match[0]["data"], capability, pair)
    return match[0]


def check_candles(data: dict, prior: dict[int, tuple[Decimal, ...]]) -> dict:
    obs = integer(data["observed_at_ms"])
    if integer(data["granularity"]) != HOUR:
        raise ValueError("not hourly")
    cutoff = (obs // 1000 // HOUR) * HOUR
    expected = set(range(cutoff - 24 * HOUR, cutoff, HOUR))
    completed = {}
    open_or_future = []
    seen = set()
    for r in data["candles"]:
        t = integer(r["time"])
        if t % HOUR or epoch(r["time_iso"]) != t or t in seen:
            raise ValueError("duplicate or misaligned candle")
        seen.add(t)
        if t >= cutoff:
            if t > cutoff:
                raise ValueError("future candle")
            open_or_future.append(t)
            continue
        if t not in expected:
            raise ValueError("unexpected candle outside requested completed window")
        completed[t] = candle_values(r)
    if integer(data["count"]) != len(seen) or set(completed) != expected:
        raise ValueError("incomplete or inconsistent 24h completed candle window")
    overlap = set(completed) & set(prior)
    mismatches = sum(completed[t] != prior[t] for t in overlap)
    return {
        "observed_at_ms": obs,
        "completed_candles": len(completed),
        "excluded_unclosed_candles": len(open_or_future),
        "first_completed_open_utc": utc(min(completed)),
        "last_completed_close_utc": utc(max(completed) + HOUR),
        "last_completed_close_age_seconds": float(Decimal(obs) / 1000 - cutoff),
        "missing_completed_candles": 0,
        "prior_export_overlap": len(overlap),
        "prior_export_mismatches": mismatches,
        "candle_window_valid": mismatches == 0,
    }


def check_book(data: dict) -> dict:
    obs = integer(data["observed_at_ms"])
    if data["auction_mode"] is not False or integer(data["level"]) != 2:
        raise ValueError("unexpected auction or book level")
    if integer(data["sequence"]) <= 0:
        raise ValueError("invalid book sequence")
    age = Decimal(obs) / 1000 - epoch(data["time"])
    if not 0 <= age <= BOOK_MAX_AGE_SECONDS:
        raise ValueError("stale or future book")
    sides = {}
    for key in ("bids", "asks"):
        levels = [(dec(r["price"]), dec(r["size"])) for r in data[key]]
        if not levels or len(levels) > integer(data["depth"]):
            raise ValueError("empty or inconsistent book depth")
        if any((p >= q if key == "asks" else p <= q)
               for (p, _), (q, _) in zip(levels, levels[1:])):
            raise ValueError("unordered/duplicate levels")
        sides[key] = levels
    bid, bid_qty = sides["bids"][0]
    ask, ask_qty = sides["asks"][0]
    if bid >= ask:
        raise ValueError("locked/crossed book")
    mid = (bid + ask) / 2
    return {
        "observed_at_ms": obs,
        "book_age_seconds": float(age),
        "book_sequence": data["sequence"],
        "quoted_spread_bps": float((ask - bid) / mid * 10000),
        "hypothetical_20_usd_best_bid_depth_sufficient": bid * bid_qty >= HYPOTHETICAL_NOTIONAL,
        "hypothetical_20_usd_best_ask_depth_sufficient": ask * ask_qty >= HYPOTHETICAL_NOTIONAL,
        "book_valid": True,
    }


def audit(raw: Path, prior_dir: Path) -> dict:
    raw_bytes = raw.read_bytes()
    records = strict_json(raw_bytes)
    if not isinstance(records, list) or len(records) != 4:
        raise ValueError("expected four source responses")
    report = {"scope": "COINBASE_POINT_IN_TIME_INDEPENDENT_DIAGNOSTIC_ONLY",
              "source": "Coinbase Exchange via authorized data connector",
              "raw_normalized_response_sha256": hashlib.sha256(raw_bytes).hexdigest(),
              "pairs": {}, "toobit_health_verified": False,
              "dex_health_verified_by_this_report": False,
              "continuous_uptime_verified": False, "actual_fill_verified": False,
              "paper_credit": 0}
    all_obs = []
    for pair in PAIRS:
        prior_file = prior_dir / f"{pair}.hourly.3.csv"
        prior = {}
        with prior_file.open() as f:
            for row in csv.reader(f):
                t = int(row[0])
                if t in prior or len(row) != 6:
                    raise ValueError("invalid previous export")
                # Prior exports contain zero-volume diagnostic rows; allow outside overlap.
                prior[t] = tuple(Decimal(v) for v in row[1:])
        c, b = envelope(records, CANDLE, pair), envelope(records, BOOK, pair)
        cr, br = check_candles(c["data"], prior), check_book(b["data"])
        all_obs.extend([cr["observed_at_ms"], br["observed_at_ms"]])
        report["pairs"][pair] = {
            "candles": cr, "book": br, "prior_export_sha256": file_hash(prior_file),
            "provider_request_ids": [c["providerRequestId"], b["providerRequestId"]],
            "source_urls": [c["data"]["source_url"], b["data"]["source_url"]],
            "upstream_statuses": [200, 200]}
    interval = max(all_obs) - min(all_obs)
    report["response_observation_span_ms"] = interval
    report["snapshot_status"] = ("PASS_SINGLE_SNAPSHOT" if interval <= 10000
        and all(p["candles"]["candle_window_valid"] and p["book"]["book_valid"]
                and p["candles"]["prior_export_overlap"] >= MIN_PRIOR_OVERLAP
                for p in report["pairs"].values())
        and len({p["candles"]["last_completed_close_utc"] for p in report["pairs"].values()}) == 1
        else "FAIL_OR_INSUFFICIENT")
    return report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--prior-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    result = audit(args.source, args.prior_dir)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    if result["snapshot_status"] != "PASS_SINGLE_SNAPSHOT":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
