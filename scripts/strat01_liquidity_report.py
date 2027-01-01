"""Export the sealed full-account runs and the separately labelled safety replay."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from scripts import strat01_liquidity_rotation as lab
from scripts.strat01_binance_holdout import require

# Accept the registered ledgers or their byte-identical content with the later
# source fingerprint. No user-supplied result can override these receipts.
FILES = {
    "legacy.json": ("888412ce64523c50b6945c63751f6d445f65a9bee3368e0520755a2131e05bf3",
                    "a88b3bd91226f34eaf37bee71c15287e36e187c72e0dce41266654689cde62a2"),
    "transfer-result.json": ("1f55501cf00763b60073960e3b01108abb9c67417d2f32938a294459dc56ae12",
                             "1fb88d4a28ae65710097bdbbde9632aeaa9e4fd0e51d8f0153dbb5e8dfd15ef4"),
    "guard-legacy.json": ("4120a834ea0bd3fb256e343d524032e7d913eb585d0952b4d4db035c857dbb2a",),
    "guard-transfer.json": ("8158557f6f88fcd9ba56e51c1cac29366ed187c07ff80ba975ef8d908f64b0e7",),
}
COLUMNS = ("days", "end", "total_return", "daily_geometric", "closed", "wins", "profit_factor",
           "drawdown", "sharpe", "fees", "adverse", "gross_move", "dust_cost", "residual_gross_mark",
           "partial_sales", "halt_utc", "held", "units", "cash", "inventory_mark", "open_hours",
           "buy_fee", "factor", "delay_hours", "thin", "passed", "start", "end_exclusive")
FILL = ("side", "symbol", "trigger", "units", "price", "reference", "gross", "fee", "fee_asset",
        "residual", "remaining", "cash")


def load(root, name):
    path = root/name
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 32000000,
            "Missing or unbounded result")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() in FILES[name], "Unrecognized ledger "+name)
    return json.loads(raw)


def summary(account):
    row = {k:account[k] for k in COLUMNS}
    hold = account["hold_end"]
    row.update(lower_7=account["corrected_lower"]["7"], lower_30=account["corrected_lower"]["30"],
               best_hold=max(hold.values()), hold_symbol=max(hold, key=hold.get),
               max_closed_hours=max(account["holding_hours"], default=None),
               sell_rejections=sum(x["side"] == "sell" for x in account["rejections"]),
               skipped_stages=sum(x["trigger"] == "stage" for x in account["rejections"]),
               stages=sum(x["trigger"] == "stage" for x in account["fills"]))
    return row


def export(root, out):
    require(not out.resolve().is_relative_to(lab.p.spot.ROOT) and not out.exists(),
            "Choose a fresh private directory")
    accounts, fills, view = [], [], {}
    for name in FILES:
        study = load(root, name)
        cohort = study["cohort"]
        post = name.startswith("guard-")
        block = view.setdefault(cohort, {"symbols":study["symbols"], "changed":study["changed_picks"],
                                         "decisions":study["decisions"], "paths":{}})
        for key, group in study["paths"].items():
            require(key not in block["paths"] and len(group) == 7, "Unexpected case count")
            block["paths"][key] = []
            for j,a in enumerate(group):
                row = summary(a)
                accounts.append({"cohort":cohort, "arm":key, "case":j, "posthoc":post, **row})
                for x in a["fills"]:
                    utc = datetime.fromtimestamp(x["ts"],timezone.utc).isoformat()
                    fills.append([cohort,key,j,post,utc,*(x[k] for k in FILL)])
                block["paths"][key].append({**row, "daily":a["daily_equity"],
                                            "holds":a["hold_end"], "panels":a["panels"]})
    require(len(accounts) == 98, "Incomplete account set")
    template = Path(__file__).with_name("desk").joinpath("liquidity.html").read_text(encoding="utf-8")
    payload = json.dumps(view, separators=(",",":"), allow_nan=False).replace("<", "\\u003c")
    out.mkdir()
    with (out/"Arz-Liquidity.html").open("x", encoding="utf-8", newline="\n") as page:
        page.write(template.replace("{{DATA}}", payload))
    with (out/"accounts.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(accounts[0]))
        writer.writeheader()
        writer.writerows(accounts)
    with (out/"fills.csv").open("x", encoding="utf-8", newline="") as stream:
        output = csv.writer(stream)
        output.writerow(["cohort","arm","case","posthoc","utc",*FILL])
        output.writerows(fills)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--results", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    export(args.results, args.out)
