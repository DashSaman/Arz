"""Offline replication on a frozen minute grid with shared four-hour boundaries."""
import argparse
import csv
from decimal import Decimal as D
import hashlib
import io
import json
from pathlib import Path
import statistics
import zipfile

from scripts import strat01_four_hour_spot as spot
from scripts import strat01_scalp_transfer as t
from scripts.strat01_binance_holdout import require

PLAN = t.PLAN.with_name("2026-12-31-scalp-horizons.json")
PLAN_SHA = "1be397a56093b6708f7694d9d29c5ec526e4ece91f2309d655ee8a0f4089e43e"
PINS = PLAN.with_name("2026-12-31-scalp-horizons-pins.json")
PINS_SHA = "719bd933afc2583c5e1db4aa2a379fc55ab184ecfbf7a7415a7a0536f1705778"
START = t.h.epoch(32)
TARGET = D(18000)


def check_sources():
    plan = json.loads(spot.pinned(PLAN, PLAN_SHA))
    require(tuple(plan["symbols"]) == t.SYMBOLS, "Market mismatch")
    spot.pinned(Path(t.__file__), plan["transfer"])
    spot.pinned(Path(t.scalp.__file__), plan["kernel"])
    spot.pinned(Path(spot.__file__), "a55293ae42ca44e408fdf6ce3bd01b8094ad9039218176c9be255ea25a5b46dc")
    spot.pinned(Path(t.h.__file__), "244f96c54003714a6d09268a3c2c99d879cbdbd632b8bf3129235bc17af1e4d1")
    return plan


def limit(intervals):
    """Start flat. One pending action per observation, one full sale per buy."""
    require(type(intervals) is int and intervals in (240, 1440), "Unknown horizon")
    return 10 + ((intervals+1)//2)*(25-6)


def minute(row, expected):
    require(len(row)==12 and spot.integer(row[0])==expected*1000000
            and spot.integer(row[6])==(expected+60)*1000000-1, "Invalid UTC minute")
    if spot.integer(row[8]) == 0:
        require(all(spot.ticks(row[j]) == 0 for j in (5,7,9,10)), "Silent minute with volume")
        return None
    bar, = spot.normalize([row],1000000,expected+60,with_flow=True)
    return t.Minute(expected,bar.close,bar.quote)


def load(root):
    plan = check_sources()
    pins = json.loads(spot.pinned(PINS,PINS_SHA))
    index = json.loads(spot.pinned(root/"receipts.json",pins["index_sha256"]))
    names = {(s,i):f"{s}-1m-{t.h.month(i)}.zip" for s in t.SYMBOLS for i in range(32,35)}
    expected = {"spot-rules.json"} | {n+x for n in names.values() for x in ("",".CHECKSUM")}
    require(set(index)==expected and {k:v["sha256"] for k,v in index.items()}==pins["files"]
            and index["spot-rules.json"]["sha256"]==plan["filters"], "Unexpected input manifest")
    info = json.loads(spot.pinned(root/"spot-rules.json",plan["filters"]))
    rules = t.h.rules_from(info,t.SYMBOLS)
    data = {s:[] for s in t.SYMBOLS}
    for (s,i),name in names.items():
        sha = index[name]["sha256"]
        check = name+".CHECKSUM"
        require(spot.pinned(root/check,index[check]["sha256"]).decode("ascii").split()==[sha,name],
                "Published checksum mismatch")
        with zipfile.ZipFile(io.BytesIO(spot.pinned(root/name,sha))) as z:
            member = name[:-4]+".csv"
            require(z.namelist()==[member] and z.getinfo(member).file_size<=16000000,
                    "Unexpected ZIP member")
            reader = csv.reader(io.StringIO(z.read(member).decode("ascii")))
            first = t.h.epoch(i)
            data[s].extend(minute(row,first+j*60) for j,row in enumerate(reader))
            require(len(data[s])==(t.h.epoch(i+1)-START)//60, "Incomplete monthly grid")
    return data,rules


def advance(ledger, marks, rules, block):
    before = len(ledger.events)
    t.play(ledger,marks,rules,block>0)
    for event in ledger.events[before:]:
        event["block"] = block
    require(len(ledger.pnls) <= (block+1)*120, "Too many closed trades")


def account(ledger, blocks):
    result = t.account(ledger)
    if blocks == 0:
        result["end_if_flat"] = None
    # The cash bound also covers unsold positions at cost, never their mark.
    require(ledger.cash <= 10+19*len(ledger.pnls), "Cash exceeded the fill bound")
    return {**result,"blocks":blocks}


def summarize(rows,tail):
    valid = [x for x in rows if "untraded_minute" not in x]
    flat = [x for x in valid if x["end_if_flat"] is not None]
    ends = [D(x["end_if_flat"]) for x in flat]
    better = sum(v>10 and all(u["state"]=="closed" and v>D(u["end"]) for u in x["holds"].values())
                 for v,x in zip(ends,flat))
    return {"scheduled":len(rows),"available":len(valid),"flat":len(ends),
            "open":len(valid)-len(ends),"tail":tail,"wins":sum(x>10 for x in ends),
            "losses":sum(x<10 for x in ends),"ties":ends.count(D(10)),
            "target_hits":sum(x>=TARGET for x in ends),"beats_all":better,
            "closed":sum(x["closed"] for x in valid),"locks":sum(x["stopped"] for x in valid),
            "median":str(statistics.median(ends)) if ends else None,
            "best":str(max(ends)) if ends else None,"worst":str(min(ends)) if ends else None,
            "windows":rows}


def run(data,rules,factor):
    require(set(data)==set(rules)==set(t.SYMBOLS), "Unexpected universe")
    size = len(data[t.SYMBOLS[0]])
    require(size>0 and all(len(seq)==size and all(
        v is None or (v.t==START+60*i and v.close>0 and v.quote>0)
        for i,v in enumerate(seq)) for seq in data.values()), "Inconsistent clock or missing row")
    full,blocks = True,0
    path = t.Guarded(factor)
    four,days = [],[]
    for k,offset in enumerate(range(0,size-t.WIDTH,t.WIDTH)):
        if k%6==0:
            day = t.Guarded(factor)
            day_start = spot.iso(START+(offset+1)*60)
            missing = set()
            entry = None
        first = spot.iso(START+(offset+1)*60)
        gaps = [s for s,seq in data.items() if None in seq[offset:offset+t.WIDTH+1]]
        if gaps:
            full = False
            missing.update(gaps)
            four.append({"start":first,"untraded_minute":gaps,"end_if_flat":None})
        else:
            marks = t.history(data,offset,factor)
            trial = t.Guarded(factor)
            advance(trial,marks,rules,0)
            holds = {s:t.passive(marks,s,rules[s],factor) for s in t.SYMBOLS}
            four.append({"start":first,**account(trial,1),"holds":holds})
            if full:
                advance(path,marks,rules,k)
                blocks += 1
            if not missing:
                if k%6==0:
                    entry = marks[1]
                advance(day,marks,rules,k%6)
        if k%6==5:
            if missing:
                days.append({"start":day_start,"untraded_minute":sorted(missing),"end_if_flat":None})
            else:
                # Passive needs only the first delayed observation and last one.
                holds = {s:t.passive([None,entry,marks[-1]],s,rules[s],factor) for s in t.SYMBOLS}
                days.append({"start":day_start,**account(day,6),"holds":holds})
    return {"factor":factor,"four":summarize(four,(size-1)%240),
            "day":summarize(days,(size-1)%1440),
            "continuous":{**account(path,blocks),"complete":bool(blocks and full)}}


def study(root):
    data,rules = load(root)
    return {"id":check_sources()["id"],"plan_sha256":PLAN_SHA,"pins_sha256":PINS_SHA,
            "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope":"HISTORICAL_SPOT_PROXY_ONLY","minutes":len(data[t.SYMBOLS[0]]),
            "silent":{s:seq.count(None) for s,seq in data.items()},
            "cash_ceiling":{"four":limit(240),"day":limit(1440)},
            "results":[run(data,rules,f) for f in (1,2)],
            "realized_pnl":None,"verified_costs":False,"qualified_days":0,
            "financial_decision":"NO-GO","live_trading":"DISABLED","authorized_capital":0}


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private-inputs",required=True,type=Path)
    cli.add_argument("--out",required=True,type=Path)
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(spot.ROOT):
        cli.error("Use a new private output outside Git")
    spot.write(args.out,study(args.private_inputs))
