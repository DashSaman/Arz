"""Post hoc execution diagnostics and an offline reader for the frozen BTC study."""
import argparse
import csv
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path

from scripts import strat01_btc_ten as b
from scripts import strat01_participation as p
from scripts.strat01_binance_holdout import require

PINS = b.PLAN.with_name("2026-12-31-btc-ten-pins.json")
PIN_SHA = "90c6f61264f4544231fb1e663dfee847e85f822bd0519c11e1226a53edbd159b"
REVIEW_SHA = "5350e12979071401b4f28956f1135e547f526065e225fa3cf004bd35d308f725"


def reports(root):
    reg = json.loads(b.spot.pinned(PINS,PIN_SHA))
    b.spot.pinned(Path(b.__file__),reg["implementation_sha256"])
    study = json.loads(b.spot.pinned(root/"final-result.json",reg["final_report_sha256"]))
    dev = json.loads(b.spot.pinned(root/"development-result.json",reg["development_report_sha256"]))
    require(dev["decisions"] == study["decisions"][:123], "Changed historical votes")
    return reg,dev,study


def diagnostics(root, reg, dev, study):
    seq,rule,precision = b.load(root,reg["reserved_index_sha256"],True)
    start = (b.h.epoch(10)-b.h.epoch(0))//3600
    decisions = study["decisions"][123:]
    require(len(seq)-start == len(decisions)*24, "Unexpected reserve length")
    paths = {}
    for j,name in enumerate(b.NAMES):
        key = name+"/reserved"
        signals = {start+i*24:b.SYMBOL for i,x in enumerate(decisions) if x["votes"][j]}
        require([seq[i].t for i in signals] == [r["ts"] for r in study["paths"][key][0]["signals"]],
                "Signals diverged from original run")
        paths[key] = []
        for lag,thin in [(2,False),(1,True),(2,True)]:
            a = p.simulate({b.SYMBOL:seq},{b.SYMBOL:rule},{b.SYMBOL:precision},start,len(seq),
                           signals,1,"quote",symbols=(b.SYMBOL,),comparisons=934,delay=lag,thin=thin)
            a["delay_hours"],a["thin"] = lag,thin
            a["panels"] = p.prior.panels(a,[10,16,22,28,34])
            a["regimes"] = b.regimes(a["daily_equity"],[x["regime"] for x in decisions])
            paths[key].append(a)
    marks = {}
    for key,accounts in {**dev["paths"],**study["paths"]}.items():
        px = D(seq[start-1 if key.endswith("development") else -1].close)/b.spot.SCALE
        marks[key] = [str(sum(map(D,a["dust"].values()),D(0))*px) for a in accounts]
    return {"id":reg["id"]+"-DIAGNOSTICS","historical_only":True,"financial_decision":"NO-GO",
            "qualified_days":0,"paths":paths,"gross_residual_marks":marks,"authorized_capital":0,
            "live_trading":"DISABLED"}


def snapshot(dev,study,extra):
    keys = ("days","end","total_return","daily_geometric","closed","wins","profit_factor",
            "drawdown","sharpe","fees","adverse","halt","start","end_exclusive","delay_hours",
            "thin","factor","buy_fee","regimes","panels","corrected_lower")
    accounts = []
    for post,groups in ((False,dev["paths"]),(False,study["paths"]),(True,extra["paths"])):
        for key,cases in groups.items():
            model,span = key.split("/")
            for j,a in enumerate(cases):
                item = {k:a[k] for k in keys}
                item.update(model=model,period=span,posthoc=post,case=j+4 if post else j,
                            hold=a["hold_end"][b.SYMBOL],rejected=len(a["rejections"]),
                            residual=0 if post else float(extra["gross_residual_marks"][key][j]),
                            daily=[round(x,8) for x in a["daily_equity"]])
                accounts.append(item)
    return {"names":study["models"],"accounts":accounts,
            "votes":[sum(day["votes"]) for day in study["decisions"]]}


def export(root,out):
    require(not out.resolve().is_relative_to(b.spot.ROOT), "Choose a new private output directory")
    reg,dev,study = reports(root)
    extra = diagnostics(root,reg,dev,study)
    raw = b.spot.serialize(extra).encode("utf-8")
    require(hashlib.sha256(raw).hexdigest()==REVIEW_SHA,"Diagnostic output mismatch")
    view = snapshot(dev,study,extra)
    template = Path(__file__).with_name("desk").joinpath("models.html").read_text(encoding="utf-8")
    data = json.dumps(view,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    out.mkdir()
    with (out/"diagnostic-result.json").open("xb") as stream:
        stream.write(raw)
    with (out/"Arz-BTC-10.html").open("x",encoding="utf-8",newline="\n") as stream:
        stream.write(template.replace("{{DATA}}",data))
    with (out/"accounts.csv").open("x",encoding="utf-8",newline="") as stream:
        cols = [k for k in view["accounts"][0] if k not in ("daily","panels","regimes","corrected_lower")]
        cols += ["lower_7","lower_30","up","down","sideways"]
        writer = csv.DictWriter(stream,fieldnames=cols,extrasaction="ignore")
        writer.writeheader()
        for a in view["accounts"]:
            writer.writerow({**a, **{k:v["return"] for k,v in a["regimes"].items()},
                             **{"lower_"+k:v for k,v in a["corrected_lower"].items()}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-inputs",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    args = parser.parse_args()
    export(args.private_inputs,args.output_dir)
