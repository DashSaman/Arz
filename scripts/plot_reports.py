"""Optional standalone research figures from already-generated derived CSVs."""
from pathlib import Path
import csv
import datetime


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def create_plots(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = Path(out)
    summary = rows(out/"summary.csv")
    names = list(dict.fromkeys(r["strategy"] for r in summary))
    holdout = [r for r in summary if r["case"] == "final_holdout"]
    utc = datetime.timezone.utc
    fig, ax = plt.subplots(figsize=(10, 5))
    for name in names:
        points = rows(out/f"full_exploratory_{name}_equity.csv")
        ax.plot([datetime.datetime.fromtimestamp(int(x["ts"]), utc) for x in points],
                [float(x["equity"]) for x in points], label=name.replace("_", " "))
    ax.axhline(100, color="#475569", ls="--", label="cash reference")
    ax.axvspan(datetime.datetime.fromtimestamp(int(holdout[0]["first_candle"]), utc),
               datetime.datetime.fromtimestamp(int(holdout[0]["last_candle"]), utc),
               alpha=.08, color="navy", label="holdout dates within full sample")
    ax.set(title="Historical simulation: USD 100 account / USD 20 entry", ylabel="Marked equity (USD)")
    ax.legend(fontsize=9)
    ax.grid(alpha=.2)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out/"equity_overview.png", dpi=170)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for k, case in enumerate(("final_holdout", "holdout_double_cost")):
        vals = [float(next(r["net_profit"] for r in summary if r["case"] == case and r["strategy"] == s)) for s in names]
        ax.bar([i + (.18 if k else -.18) for i in range(len(names))], vals, width=.36,
               label="Base costs" if k == 0 else "Doubled costs")
    ax.set_xticks(range(len(names)), [x.replace("_", " ") for x in names])
    ax.axhline(0, color="black", lw=.8)
    ax.set(ylabel="Modeled net profit (USD)", title="Final holdout and cost stress: no live trading")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out/"holdout_cost_stress.png", dpi=170)
    plt.close(fig)


def desk_rows(path, expected):
    """Read the very same ledger bytes authorized by the independent reconciliation."""
    import io
    from scripts.strat01_trend_confirmation import read_pin

    raw = read_pin(path, expected)
    if raw == b"no_records\n":
        return []
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True))


def _paired_series(folder, coverage):
    """Select the first complete capture per audited slot, never join partial captures."""
    import hashlib
    import json
    from scripts import strat01_investment_readiness as source

    audit = source.audit_capture_dir(folder)
    manifest = audit["source_manifest"]
    identity = [{"filename": r["filename"], "sha256": r["sha256"]} for r in manifest]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode())
    if (audit["errors"] or audit["conflicts"] or
            digest.hexdigest() != coverage["source_manifest_canonical_filename_and_sha256_list_sha256"]):
        raise ValueError("Conflicting, invalid or changed source files")
    valid = set(audit["complete_both_asset_bar_starts"])
    timely = set(audit["operationally_timely_both_market_bar_starts"])
    pairs = {}
    for item in sorted(manifest, key=lambda x: x["first_seen"]):
        t = item["closed_bar_start"]
        if not item["two_asset_bar_received"] or t not in valid or t in pairs:
            continue
        doc, file_hash = source.read_strict(folder / item["filename"], source.MAX_BYTES_PER_CAPTURE)
        if file_hash != item["sha256"]:
            raise ValueError("Saved candle changed during export")
        candles = {c["asset"]: c for c in doc["data"]["provider_candles"]}
        values = []
        for asset in ("WETH", "cbBTC"):
            point = candles[asset]
            if point["internal_pair_id_unverified"] != coverage["markets"][asset]["provider_pair_id"]:
                raise ValueError("Mismatched provider pair")
            fields = point["bars"][0]["ohlcv"]
            lag = point["first_observed_at"] - t - source.BAR_SECONDS
            values.append([fields[k] for k in "ohlcv"] + [lag])
        pairs[t] = [t, *values, t in timely]
    if set(pairs) != valid or len(pairs) != coverage["distinct_paired_complete_4h_bars"]:
        raise ValueError("Incomplete paired series")
    return [pairs[t] for t in sorted(pairs)], [r["closed_bar_start"] for r in manifest]


def four_hour_evidence(root, bars, requested, coverage):
    """Bound a single WETH trip, without claiming an executable OHLC path."""
    import json
    from arz.accounting import Portfolio
    from arz.config import Config
    from scripts.strat01_trend_confirmation import read_pin

    pin = "0aa32aab542e5044db7c92544901323f44d464e5f532e20993bdd026ab783186"
    protocol = json.loads(read_pin(root / "research/strat01/2026-12-31-four-hour-feasibility.json", pin))
    cfg = Config.from_dict(json.loads(read_pin(root / "configs/research.json", protocol["research_config_sha256"])))
    captures = set(requested)
    if (cfg.pool != coverage["markets"]["WETH"]["pool_address"] or cfg.interval_s != coverage["bar_seconds"]
            or not bars or not {row[0] for row in bars} <= captures
            or len(captures) > coverage["expected_4h_slots"] or None in captures):
        raise ValueError("Invalid WETH sample or grid")
    t, eth, _, _ = max(bars, key=lambda row: row[1][1] / row[1][2])
    high, low = eth[1:3]
    returns = []
    for k in (1, 2):
        account = Portfolio(cfg.initial_capital)
        slip, fee, gas = k * cfg.slippage_bps / 10000, k * cfg.fee_bps / 10000, k * cfg.gas_usd
        account.buy(cfg.target_order, low * (1 + slip), fee, gas)
        account.sell(account.units, high * (1 - slip), fee, gas)
        returns.append(100 * (account.cash / cfg.initial_capital - 1))
    return {
        "protocol_sha256": pin,
        "matches_frozen_sample": coverage["source_manifest_canonical_filename_and_sha256_list_sha256"]
                                 == protocol["archive_manifest_sha256"],
        "no_capture": coverage["expected_4h_slots"] - len(captures),
        "unpaired": len(captures) - len(bars),
        "late": sum(not row[3] for row in bars),
        "best_start": t, "gross_multiple": high / low, "oracle_account_pct": returns,
        "reserve": cfg.reserve, "fills_before_entry_lock": cfg.max_trades_day,
    }


def desk_snapshot(root):
    """Join views of separately dated research evidence without aligning their prices."""
    import hashlib
    import json
    from scripts import mission03_quant_reaudit as ledger
    from scripts import strat01_local_monitor as monitor
    from scripts import strat01_prospective_shadow_ledger as shadow
    from scripts import strat01_retained_archive_coverage as coverage
    from scripts import strat01_trend_confirmation as confirmation

    folder = root / "reports/strat01"
    old = (folder / "2026-11-05-final-blockers/dashboard-status.json").read_bytes()
    if hashlib.sha256(old).hexdigest() != "d3b5178f1ff45f1ebadcabcdf0b97c2e052239e5dd78d19c9671a4a2b1e35144":
        raise ValueError("Original monitor evidence changed")
    previous = monitor.html_report(json.loads(old))
    archive = coverage.summarize(root)
    bars, requested = _paired_series(folder / "forward", archive)
    replay = shadow.replay(folder / "prospective-shadow-source-only-v1", folder / "forward", folder / "audits")
    journal = shadow.summary(*replay, "REPLAY_VERIFIED_NO_FINANCIAL_GO")
    result = ledger.run(root)
    if result["financial_decision"] != "NO_GO" or result["live_trading"] != "DISABLED":
        raise ValueError("Incompatible historical account report")
    accounts = []
    for case in result["cases"]:
        stem = "reports/backtests/" + case["case"] + "_" + case["strategy"]

        def pinned(suffix):
            name = stem + suffix
            return desk_rows(root / name, result["source_files_sha256"][name])

        equity = pinned("_equity.csv")
        trades = pinned("_closed_trades.csv")
        accounts.append({
            **{key: case[key] for key in ("case", "strategy", "net_account_return_pct",
                "max_close_mark_drawdown_pct", "closed_cycles", "profit_factor",
                "saved_commission_usd", "saved_network_fees_usd", "saved_slippage_cost_usd")},
            "start": int(equity[0]["ts"]),
            "end": int(equity[-1]["ts"]) + ledger.INTERVAL_SECONDS,
            "curve": [float(x["equity"]) for x in equity],
            "position": float(equity[-1]["position_value"]), "cash": float(equity[-1]["cash"]),
            "trades": [[int(x["entry_ts"]), int(x["exit_ts"]), float(x["entry_cost"]),
                        float(x["net_pnl"]), float(x["entry_price"])] for x in trades],
        })
    screen = confirmation.run(root)
    return {"accounts": accounts, "screen": screen, "bars": bars, "requested": requested, "previous": previous,
            "fourHour": four_hour_evidence(root, bars, requested, archive),
            "coverage": archive, "journal": journal, "ledgerHash": result["source_summary_sha256"]}


def desk_html(snapshot, lang="fa"):
    import json
    if lang not in ("en", "fa"):
        raise ValueError("Unknown language")
    journal = snapshot["journal"]
    screen = snapshot["screen"]
    if (screen["financial_decision"] != "NO-GO" or screen["live_trading"] != "DISABLED"
            or screen["authorized_usd"] != 0 or screen["paper_days"] != 0
            or screen["untouched_oos"] is not False):
        raise ValueError("Invalid research classification")
    if (journal["financial_decision"] != "NO-GO" or journal["live_trading"] != "DISABLED"
            or journal["real_capital_authorized_usd"] != 0 or journal["actual_fills"] != 0
            or journal["hypothetical_fills"] != 0 or journal["execution_costs_verified"] is not False
            or journal["pnl_usdc"] is not None or journal["paper_qualified_days"] != 0):
        raise ValueError("The offline desk cannot display a promoted record")
    assets = Path(__file__).with_name("desk")
    template = (assets / "desk.html").read_text(encoding="utf-8")
    page = template.replace("{{LANG}}", lang).replace("{{CSS}}", (assets / "desk.css").read_text(encoding="utf-8"))
    page = page.replace("{{JS}}", (assets / "desk.js").read_text(encoding="utf-8"))
    data = json.dumps(snapshot, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    return page.replace("{{DATA}}", data)


def write_desk(snapshot, output, lang="fa"):
    page = desk_html(snapshot, lang)
    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page)


def write_spot_desk(folder, output, lang="fa"):
    """Keep the one-minute exchange view isolated from legacy Base evidence."""
    import json
    from scripts import strat01_four_hour_spot as spot

    if output.resolve().is_relative_to(spot.ROOT) or lang not in ("fa", "en"):
        raise ValueError("Use a supported language and a private path outside Git")
    report = json.loads(spot.pinned(folder / "spot-switch.json",
        "979861c4516a8ddcd31bb8a6c6b8d7b70744cfd2d69b3d1e2238723db5ccc498"))
    pins = json.loads(spot.pinned(spot.INPUTS, spot.INPUTS_SHA))
    for symbol in ("BTCUSDT", "ETHUSDT"):
        for recent in (True, False):
            seq, meta = spot.read_sample(folder, pins, symbol, recent)
            sample = report["samples"][meta["file"]]
            if sample["input_sha256"] != meta["input_sha256"] or sample["minutes"] != len(seq):
                raise ValueError("Spot sample mismatch")
            sample["bars"] = [bar[1:5] for bar in seq]
    template = (Path(__file__).with_name("desk") / "spot.html").read_text(encoding="utf-8")
    data = json.dumps(report, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(template.replace("{{LANG}}", lang).replace("{{SPOT}}", data))


def write_session_desk(folder, output, lang="fa", *, terminal=None, through=None, studies=None):
    """Reconstruct display data only from the audited public-quote challenge."""
    import json
    from scripts import strat01_forward_four_hours as audit
    from scripts import strat01_four_hour_spot as spot

    if output.resolve().is_relative_to(spot.ROOT) or lang not in ("fa", "en"):
        raise ValueError("Use a supported language and a private path outside Git")
    frames = []
    data = audit.rotation(folder, terminal, through=through, frames=frames)
    if not frames or len(frames) != data["observations"] or (
            (len(frames) != 241) != data.get("incomplete", False)):
        raise ValueError("Unbound session")
    data["frames"] = frames
    if studies:
        grid = json.loads(spot.pinned(studies / "Arz-Spot-Grid-20261231" / "grid.json",
            "18dd8c5ea7446870a8668d29bd64086dd34675326bb8043675adfd6f13115a50"))
        study = json.loads(spot.pinned(studies / "Arz-Spot-Holdout-20261231" / "final.json",
            "6be5b270533b7787d040f32e6be7eef9272f28f9ed0f445a2aba7ad5b49a06f1"))
        data["grid"] = [{k: row[k] for k in ("available", "flat_ends", "wins", "median", "best")}
                        for row in grid["results"]]
        data["upper"] = grid["rolling"]
        keys = ("end", "closed", "drawdown", "profit_factor", "daily_equity", "days", "halt")
        data["history"] = {name: {model: [{k: account[k] for k in keys} for account in runs]
                                 for model, runs in group.items()}
                           for name, group in study["paths"].items()}
    assets = Path(__file__).with_name("desk")
    page = (assets / "desk.html").read_text(encoding="utf-8").replace("{{LANG}}", lang)
    for token, names in (("{{CSS}}", ("desk.css", "session.css")), ("{{JS}}", ("session.js",))):
        page = page.replace(token, "\n".join((assets / n).read_text(encoding="utf-8") for n in names))
    blob = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page.replace("{{DATA}}", blob))


ARENA_SHA = "769d172f5a15005376485579fc438909dbe624b067cfb4ec118e723d9ae38c94"
SINGLE_BOUNDS = {
    "2023": "96aa42bd3cc1eb059c5bde1ede7a03f36c794ba6443a99d0d98d96b59a71ddac",
    "2026": "744e0e62261b17c4c64e36ff20ba8619f71c9fd4858d63edc84eca2e20867b16",
}


def arena_window(row, minutes):
    """Reconcile each round trip and keep rejected requests out of cash and fees."""
    from decimal import Decimal as D

    if "untraded_minute" in row:
        return {"start": row["start"], "missing": [s[:-4] for s in row["untraded_minute"]]}
    if row["end_if_flat"] is None:
        raise ValueError("This export supports only unavailable or fully closed windows")
    cash, fees, held = D(10), D(0), None
    previous = closed = 0
    events = []
    for e in row["events"]:
        minute = e["block"] * 240 + e["step"]
        if not (1 <= e["step"] <= 240 and previous < minute <= minutes):
            raise ValueError("Invalid execution clock")
        previous = minute
        symbol, side = e["symbol"][:-4], e["side"]
        if not e["filled"]:
            events.append([minute, symbol, side, None, None, None, None, str(cash)])
            continue
        units, gross, fee = (D(e[k]) for k in ("units", "gross", "fee_if_filled"))
        pnl = None
        if side == "buy" and held is None:
            held = symbol, units, gross + fee
            cash -= gross + fee
        elif side == "sell" and held and held[:2] == (symbol, units):
            pnl = gross - fee - held[2]
            if pnl != D(row["pnl"][closed]):
                raise ValueError("Net close mismatch")
            closed += 1
            held = None
            cash += gross - fee
        else:
            raise ValueError("Unmatched fill")
        fees += fee
        events.append([minute, symbol, side, str(units), str(gross), str(fee),
                       None if pnl is None else str(pnl), str(cash)])
    if (held or not closed == row["closed"] == len(row["pnl"])
            or not cash == D(row["end_if_flat"]) == D(row["cash"])):
        raise ValueError("Unreconciled trial")
    return {"start": row["start"], "end": str(cash), "fees": str(fees), "events": events,
            "lock": row["stopped"], "dd": row["drawdown"], "closed": closed}


def arena_snapshot(folder):
    """Only accept the exact audited study. Never rescore or combine horizons."""
    import json
    from scripts import strat01_four_hour_spot as spot

    report = json.loads(spot.pinned(folder / "study.json", ARENA_SHA))
    data = {"id": report["id"], "sha": ARENA_SHA, "cases": []}
    if any((folder / f"single-{year}.json").exists() for year in SINGLE_BOUNDS):
        data["bounds"] = {}
        for year, digest in SINGLE_BOUNDS.items():
            source = json.loads(spot.pinned(folder / f"single-{year}.json", digest))
            data["bounds"][year] = {"sha": digest, "pairs": source["gross_upper_only"]}
    for run in report["results"]:
        case = {}
        for key, minutes in (("four", 240), ("day", 1440)):
            group = run[key]
            case[key] = {k: group[k] for k in ("wins", "losses", "ties", "flat", "closed",
                                               "median", "best", "worst", "target_hits")}
            case[key]["windows"] = [arena_window(row, minutes) for row in group["windows"]]
        data["cases"].append(case)
    return data


def write_arena(folder, output, lang="fa"):
    """Build a private interactive view of the archived Spot challenges."""
    import json

    if output.resolve().is_relative_to(Path(__file__).resolve().parents[1]) or lang not in ("fa", "en"):
        raise ValueError("Use a supported language and a private path outside Git")
    data = json.dumps(arena_snapshot(folder), separators=(",", ":"), allow_nan=False)
    assets = Path(__file__).with_name("desk")
    page = (assets / "arena.html").read_text(encoding="utf-8").replace("{{LANG}}", lang)
    for token, name in (("{{CSS}}", "arena.css"), ("{{JS}}", "arena.js")):
        page = page.replace(token, (assets / name).read_text(encoding="utf-8"))
    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page.replace("{{DATA}}", data.replace("<", "\\u003c")))


if __name__ == "__main__":
    import argparse
    import sys
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desk", type=Path, help="Export a new, self-contained offline dashboard")
    parser.add_argument("--lang", choices=("fa", "en"), default="fa")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--arena-inputs", type=Path, help="Explore the pinned 4h and 24h Spot study")
    sources.add_argument("--spot-inputs", type=Path, help="Render the private pinned 1m spot study only")
    sources.add_argument("--session-inputs", type=Path, help="Render an audited virtual rotation")
    binding = parser.add_mutually_exclusive_group()
    binding.add_argument("--terminal-sha256", help="Digest of the completion receipt")
    binding.add_argument("--through", type=int, help="Last step of an incomplete prefix, 0 to 239")
    parser.add_argument("--studies", type=Path, help="Parent of the two private historical studies")
    args = parser.parse_args()
    if (args.spot_inputs or args.session_inputs or args.arena_inputs) and not args.desk:
        parser.error("Choose --desk for the private export")
    if (args.studies or args.terminal_sha256 or args.through is not None) and not args.session_inputs:
        parser.error("Session options require --session-inputs")
    if args.desk:
        if args.desk.resolve().is_relative_to(root):
            parser.error("Choose a private file outside the repository for the archived candles.")
        sys.path.insert(0, str(root))
        sys.path.insert(0, str(root / "src"))
        if args.arena_inputs:
            write_arena(args.arena_inputs, args.desk, args.lang)
        elif args.session_inputs:
            write_session_desk(args.session_inputs, args.desk, args.lang,
                               terminal=args.terminal_sha256, through=args.through, studies=args.studies)
        elif args.spot_inputs:
            write_spot_desk(args.spot_inputs, args.desk, args.lang)
        else:
            write_desk(desk_snapshot(root), args.desk, args.lang)
    else:
        create_plots(root / "reports/backtests")
