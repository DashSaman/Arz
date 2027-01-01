"""Audit the two private virtual challenges using local receipts only."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal as D
from email.utils import parsedate_to_datetime
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

from scripts import strat01_binance_holdout as hourly
from scripts import strat01_four_hour_spot as spot
from scripts import strat01_spot_scalp as scalp
from scripts.strat01_binance_holdout import require

ENTRY = spot.PLAN.with_name("2026-12-31-forward-entry.json")
ENTRY_SHA = "041c5977ef5f839740f414832cb0ae898e0b5963103c17b4aba25056c93735c1"
SCALP_ENTRY = spot.PLAN.with_name("2026-12-31-spot-scalp-entry.json")
SCALP_SHA = "288f6f5d2fc2ae72b8c4b3c66a2facdacd90ef00481631c7168f174278fa027d"
PAIR = ("BTCUSDT","ETHUSDT")
PUBLIC = "https://data-api.binance.vision/api/v3/"


def digest(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 8000000,
            "Missing or invalid local receipt")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo == timezone.utc, "Require a UTC receipt")
    return dt.timestamp()


def bind(root, index, sha):
    manifest = json.loads(spot.pinned(index,sha))
    for filename, expected in manifest["sha256"].items():
        spot.pinned(root/filename,expected)
    return manifest


def query(names):
    return "?symbols="+quote(json.dumps(list(names),separators=(",",":")))


def receipt(root, name, suffix, limit=15):
    meta = json.loads((root/(name+".meta.json")).read_bytes())
    raw = spot.pinned(root/(name+".json"),meta["sha256"])
    start, end = utc(meta["start"]), utc(meta["received"])
    server = parsedate_to_datetime(meta["server_date"]).timestamp()
    require(meta["source"] == PUBLIC+suffix and len(raw)==meta["size"]
            and 0 <= end-start <= limit and abs(end-server)<=15, "Invalid source or stale receipt")
    return json.loads(raw),start,end


def initial_choice(root, cutoff):
    choices = {}
    require(type(cutoff) is int and cutoff%60==0, "Invalid UTC boundary")
    times = []
    for symbol in PAIR:
        path = f"klines?symbol={symbol}&interval=1m&limit=121&endTime={cutoff*1000-1}"
        rows,t0,t1 = receipt(root,symbol,path,20)
        bars = spot.normalize(rows,1000,cutoff,with_flow=True)
        require(len(bars)==len(rows)==121 and bars[-1].t+60==cutoff and t0>=cutoff,
                "Invalid signal coverage")
        last = bars[-1].close
        if last>bars[0].close and last*sum(b.volume for b in bars[1:])>spot.SCALE*sum(
                b.quote for b in bars[1:]):
            choices[symbol] = D(last)/bars[0].close
        times.append(t1)
    return max(choices,key=choices.get) if choices else "CASH", max(times)


def endpoint_case(a,b,rule,factor):
    require(type(factor) is int and factor in (1,2), "Invalid cost case")
    fee,slip = D(factor)/1000,D(factor)/2000
    entry_price = a.ask*(1+slip)
    units = hourly.affordable(rule,entry_price,D(9),fee)
    entry_notional = units*entry_price
    entry_fee = hourly.commission(rule,entry_notional,fee)
    require(units<=a.ask_qty and hourly.valid_lot(rule,units,entry_price)
            and entry_notional+entry_fee<=9, "Insufficient entry size or depth")
    cash = 10-entry_notional-entry_fee
    price = b.bid*(1-slip)
    gross = units*price
    exit_fee = hourly.commission(rule,gross,fee)
    valid = units<=b.bid_qty and hourly.valid_lot(rule,units,price)
    return {"factor":factor,"units":str(units),"cash_after_entry":str(cash),
            "entry_ask":str(a.ask),"entry_assumed":str(entry_price),"exit_bid":str(b.bid),
            "exit_assumed":str(price) if valid else None,"entry_fee":str(entry_fee),
            "exit_fee":str(exit_fee) if valid else None,
            "end":str(cash+gross-exit_fee) if valid else None}


def endpoint(root, final_sha):
    ref = bind(root,ENTRY,ENTRY_SHA)
    spot.pinned(ENTRY.with_name("2026-12-31-forward-four-hours.json"),ref["plan_sha256"])
    decision = json.loads((root/"decision.json").read_bytes())
    choice,last = initial_choice(root,decision["cutoff"])
    decision_at = utc(decision["at"])
    require(last <= decision_at <= decision["cutoff"]+90 and ref["selected"]==choice==decision["choice"]
            and decision_at==utc(ref["decision_utc"]), "Unbound or late choice")
    filters,_,filter_end = receipt(root,"filters","exchangeInfo"+query(PAIR),20)
    rules = hourly.rules_from(filters,PAIR)
    path = "ticker/bookTicker"+query(PAIR)
    data,t0,t1 = receipt(root,"entry",path,20)
    require(t0>=decision_at+60 and t0>=filter_end and t1==utc(ref["entry_received_utc"]),
            "Entry too early or unbound")
    opening = scalp.quotes(data,PAIR)
    spot.pinned(root/"exit.meta.json",final_sha)
    data,t2,t3 = receipt(root,"exit",path,20)
    require(t1+14400<=t2<=t3<=t1+14490 and abs(utc(ref["exit_target_utc"])-t1-14400)<.001,
            "Four-hour endpoint missed")
    closing = scalp.quotes(data,PAIR)
    holds = {s:[endpoint_case(opening[s],closing[s],rules[s],k) for k in (1,2)] for s in PAIR}
    return {"id":ref["id"], "entry_pin":ENTRY_SHA, "exit_metadata_sha256":final_sha,
            "selected":choice, "start":ref["entry_received_utc"],
            "end":datetime.fromtimestamp(t3,timezone.utc).isoformat(),"seconds":t3-t1,"holds":holds,
            "simulated_end":[x["end"] for x in holds[choice]] if choice!="CASH" else ["10","10"]}


def grid_timing(i,start,received,previous,first):
    require(0<=i<=240 and abs(received-first-60*i)<=15, "Off-grid observation")
    if i:
        require(start>=previous and 0<received-previous<=80, "Gap or overlapping request")


def rotation(root, final_sha, *, through=None, frames=None):
    """Audit the full run or an explicitly incomplete, privately rendered prefix."""
    full = through is None
    require((full and isinstance(final_sha, str) and len(final_sha) == 64)
            or (final_sha is None and type(through) is int and 0 <= through < 240),
            "Choose terminal or prefix evidence")
    anchor = bind(root,SCALP_ENTRY,SCALP_SHA)
    spot.pinned(scalp.PLAN,scalp.PLAN_SHA)
    roster = json.loads((root/"roster.json").read_bytes())
    require(roster==anchor["selection"] and roster["protocol"]==scalp.PLAN_SHA
            and roster["kernel"]==digest(Path(scalp.__file__)), "Decision code or identity mismatch")
    tickers,_,t0 = receipt(root,"universe","ticker/24hr")
    info,started,ended = receipt(root,"filters","exchangeInfo"+query(scalp.candidates(tickers)[:32]))
    rules = scalp.shortlist(tickers,info)
    require(t0<=started<=ended<=utc(roster["selected_utc"]) and list(rules)==roster["names"],
            "Roster or ordering mismatch")
    done = json.loads(spot.pinned(root/"complete.json",final_sha)) if full else None
    first = utc(anchor["first_received"])
    previous = utc(roster["selected_utc"])
    prior_receipt = previous
    history = []
    runs = [scalp.Virtual(k) for k in (1,2)]
    passive = {s:[scalp.Virtual(k) for k in (1,2)] for s in rules}
    chain = anchor["sha256"]["roster.json"]
    path = "ticker/bookTicker"+query(rules)
    for i in range(241 if full else through+1):
        label = f"q{i:03d}"
        raw,start,received = receipt(root,label,path)
        grid_timing(i,start,received,prior_receipt,first)
        prior_receipt = received
        if i == 0:
            require(received == first, "First receipt clock mismatch")
        require(previous<=start, "Non-causal quotation")
        history.append(scalp.quotes(raw,rules))
        decision_path = root/(label+".decision.json")
        chain_next = digest(decision_path)
        decision = json.loads(decision_path.read_bytes())
        require(decision["previous"]==chain and decision["quote"]==digest(root/(label+".json"))
                and decision["meta"]==digest(root/(label+".meta.json"))
                and decision["states"]==[x.step(history,rules) for x in runs],
                "Journal differs from deterministic replay")
        for sym,controls in passive.items():
            for control in controls:
                control.step(history,rules,sym)
        chain = chain_next
        previous = utc(decision["recorded"])
        require(received<=previous<=received+15, "Invalid decision clock")
        if frames is not None:
            frames.append({"utc": datetime.fromtimestamp(received,timezone.utc).isoformat(),
                           "quotes": [[float(v) for v in vars(history[-1][s]).values()] for s in rules],
                           "states": decision["states"]})
    if not full:
        return {"id":anchor["id"], "initial_pin":SCALP_SHA, "prefix_head":chain,
                "observations":len(history), "symbols":list(rules), "incomplete":True,
                "scenarios":[{**x.summary(),"end_if_flat":None} for x in runs]}
    require(chain==done["head"] and first==utc(done["first"]) and received==utc(done["end"])
            and abs(received-first-done["elapsed"])<.001, "Terminal binding failed")
    bound = scalp.hindsight(history)
    for trial in runs:
        require(trial.equity[-1]<=bound, "Simulation exceeded frictionless bound")
    return {"id":anchor["id"],"initial_pin":SCALP_SHA,"completion_sha256":final_sha,
            "start":done["first"],"end":done["end"],"seconds":done["elapsed"],"observations":len(history),
            "symbols":list(rules),"scenarios":[trial.summary() for trial in runs],
            "passive_ends":{name:[x.summary()["end_if_flat"] for x in values] for name,values in passive.items()},
            "grid_only_clairvoyant_upper":str(bound),"target_excluded_on_grid":bound<=18000}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private-inputs", required=True, type=Path)
    cli.add_argument("--mode",required=True,choices=["endpoint","rotation"])
    cli.add_argument("--terminal-sha256",required=True)
    cli.add_argument("--out",required=True,type=Path)
    args = cli.parse_args(argv)
    if args.out.resolve().is_relative_to(spot.ROOT):
        cli.error("Use a new private file outside Git")
    result = (rotation if args.mode=="rotation" else endpoint)(args.private_inputs,args.terminal_sha256)
    spot.write(args.out, {**result, "scope":"BINANCE_SPOT_VIRTUAL_SINGLE_TRIAL",
                         "initial_usdt":10, "cash_control":10, "actual_cost_verified":False,
                         "actual_pnl":None, "paper_days":0, "live_trading":"DISABLED",
                         "authorized_capital":0, "financial_decision":"NO-GO"})


if __name__ == "__main__":
    main()
