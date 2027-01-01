"""Reconcile sealed rotation exits, then examine isolated, capacity-limited reductions."""
import argparse
from collections import Counter
import csv
from dataclasses import replace
from datetime import datetime
from decimal import Decimal as D
import json
from pathlib import Path

from arz.risk import Risk
from scripts import strat01_binance_holdout as h
from scripts import strat01_participation as p
from scripts import strat01_residual_rotation as rotation
from scripts.strat01_binance_holdout import require
from scripts.strat01_spot_flow import SpotLimits

PINS = rotation.PLAN.with_name("2026-12-31-residual-rotation-pins.json")
PINS_SHA = "a4ef94ab62a5c2519065f88b30298689966f4da882b2227fad803bf52b537def"
RATE = D(".001")
FRACTION = D(".000001")


def receipt(root):
    pins = json.loads(p.spot.pinned(PINS, PINS_SHA))
    p.spot.pinned(Path(rotation.__file__), pins["implementation_sha256"])
    result = json.loads(p.spot.pinned(root/"result.json", pins["result_sha256"]))
    require(all(result[k] == pins[k] for k in ("id", "implementation_sha256", "plan_sha256",
            "early_index_sha256", "known_index_sha256")), "Inconsistent historical receipt")
    return result


def exit_path(seq, rule, units, due, end, split):
    """Replay one sale intention. Never convert a mark into proceeds."""
    require(type(split) is bool and units.is_finite() and units > 0
            and type(due) is int and type(end) is int and due % h.HOUR == end % h.HOUR == 0
            and seq and seq[0].t < due < end <= seq[-1].t+h.HOUR, "Bad exit interval")
    risk = Risk(SpotLimits(slippage_bps=10, max_volume_fraction=float(FRACTION)))
    sales, proceeds = [], D(0)
    for ts in range(due, end, h.HOUR):
        j = (ts-seq[0].t)//h.HOUR
        require(seq[j].t == ts and seq[j-1].t == ts-h.HOUR, "Noncontiguous sale window")
        price = h.price_at(seq[j].open, 1, -1)
        turnover = D(seq[j-1].quote)/h.SCALE
        limits = replace(rule, max_notional=min(rule.max_notional, turnover*FRACTION)) if split else rule
        qty = p.prior.sale_size(limits, units, price)
        gross = price*qty
        fee = h.commission(rule, gross, RATE)
        if (not h.valid_lot(rule, qty, price)
                or risk.check("sell", float(gross), 0., float(units*price),
                              float(turnover), float(fee))):
            continue
        require(qty <= units, "Overfilled sale")
        units -= qty
        proceeds += gross-fee
        sales.append({"ts": ts, "units": str(qty), "gross": str(gross), "fee": str(fee)})
        if not units:
            break
    return {"sales": sales, "remaining": str(units), "proceeds": str(proceeds)}


def compare(account, markets, rules):
    require(account["thin"] and account["factor"] == 1 and account["buy_fee"] == "quote",
            "Only registered thin quote cases are supported")
    end = int(datetime.fromisoformat(account["end_exclusive"]).timestamp())
    entries = [x for x in account["fills"] if x["side"] == "buy"]
    sells = [x for x in account["fills"] if x["side"] == "sell"]
    attempts = sorted(x["ts"] for x in sells+account["rejections"] if x["side"] == "sell")
    results = []
    for entry, boundary in zip(entries, [x["ts"] for x in entries[1:]]+[end]):
        s, opened = entry["symbol"], entry["ts"]
        due = next((t for t in attempts if opened < t < boundary), None)
        row = {"symbol": s, "entry": opened, "debit": str(D(entry["gross"])+D(entry["fee"])),
               "first_attempt": due}
        if due is None:
            require(boundary == end and opened+12*h.HOUR >= end and not account["halt"]
                    and account["held"] == s and D(account["units"]) == D(entry["remaining"]),
                    "Missing original sale attempt")
            pending = {"sales": [], "remaining": entry["remaining"], "proceeds": "0"}
            results.append({**row, "original": pending, "split": pending.copy()})
            continue
        original = [x for x in sells if opened < x["ts"] < boundary]
        args = (markets[s], rules[s], D(entry["remaining"]), due, end)
        whole = exit_path(*args, False)
        observed = [{k:x[k] for k in ("ts", "units", "gross", "fee")} for x in original]
        require(whole["sales"] == observed and all(x["symbol"] == s for x in original),
                "Whole-size replay diverged from registered sales")
        partial = exit_path(*args, True)
        results.append({**row, "original": whole, "split": partial})
    require(sum(len(x["original"]["sales"]) for x in results) == len(sells),
            "Unattributed original sale")
    return results


def review(known, root):
    result = receipt(root)
    config = rotation.plan()
    markets, rules, _ = p.load(known, config["known_index_sha256"], True)
    early = rotation.earlier(root, rotation.EARLY_SHA)
    markets = {s: early[s]+markets[s] for s in p.SYMBOLS}
    p.validate(markets, h.epoch(-8), result["hours_each"])
    exits = {}
    for key, group in result["paths"].items():
        for a in group:
            if a["thin"]:
                exits[key+"/"+str(a["delay_hours"])] = compare(a, markets, rules)
    require(len(exits) == 4, "Incomplete stress cases")
    return result, {"id": result["id"]+"-EXIT-REVIEW", "isolated_sales_only": True,
                    "financial_decision": "NO-GO", "live_trading": "DISABLED",
                    "authorized_capital": 0, "qualified_days": 0, "exits": exits}


def snapshot(result, diagnostic):
    paths = {}
    for key, group in result["paths"].items():
        paths[key] = []
        for a in group:
            row = {k:a[k] for k in ("start", "end_exclusive", "days", "end", "closed", "delay_hours",
                                    "daily_geometric", "profit_factor", "sharpe", "drawdown", "fees",
                                    "adverse", "held", "halt_utc", "corrected_lower", "hold_end",
                                    "daily_equity", "residual_gross_mark", "inventory_mark")}
            row["buys"] = Counter(x["symbol"] for x in a["fills"] if x["side"] == "buy")
            row["signals"] = len(a["signals"])
            row["blocked_sales"] = sum(x["side"] == "sell" for x in a["rejections"])
            if a["thin"]:
                row["exits"] = diagnostic["exits"][key+"/"+str(a["delay_hours"])]
            paths[key].append(row)
    return {"paths": paths, "symbols": result["symbols"]}


def export(known, root, out):
    require(not out.resolve().is_relative_to(p.spot.ROOT) and not out.exists(),
            "Use a new private output directory")
    result, diagnostic = review(known, root)
    template = Path(__file__).with_name("desk").joinpath("rotation.html").read_text(encoding="utf-8")
    payload = json.dumps(snapshot(result, diagnostic), allow_nan=False, separators=(",", ":"))
    out.mkdir()
    p.spot.write(out/"exits.json", diagnostic)
    with (out/"Arz-Rotation.html").open("x", encoding="utf-8", newline="\n") as page:
        page.write(template.replace("{{DATA}}", payload.replace("<", "\\u003c")))
    fields = ("buy_fee", "factor", "delay_hours", "thin", "days", "end", "total_return",
              "daily_geometric", "profit_factor", "drawdown", "sharpe", "closed", "wins",
              "gross_move", "fees", "adverse", "cash", "held", "inventory_mark",
              "residual_gross_mark", "halt", "halt_utc", "passed")
    with (out/"accounts.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["path", *fields, "lower_7", "lower_30", "signals", "rejections",
                         "best_hold", "best_hold_end"])
        for key, group in result["paths"].items():
            for a in group:
                hold = a["hold_end"]
                writer.writerow([key, *(a[k] for k in fields), a["corrected_lower"]["7"],
                                 a["corrected_lower"]["30"], len(a["signals"]), len(a["rejections"]),
                                 max(hold, key=hold.get), max(hold.values())])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--known", type=Path, required=True)
    cli.add_argument("--early", type=Path, required=True)
    cli.add_argument("--output-dir", type=Path, required=True)
    args = cli.parse_args()
    export(args.known, args.early, args.output_dir)
