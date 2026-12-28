#!/usr/bin/env python3
"""Prospectively register and append source-only NO_FILL observations.

No strategy selection, fill simulation, trading, fees, network, or wallet.
Uses an existing audited real-source receipt (not retrospective OHLCV).
Registration/append CLI use actual machine UTC; tests alone may supply clocks.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time

from scripts import strat01_investment_readiness as source

BAR=14400
MAX_APPEND_DELAY=900
PROTOCOL="ARZ-PROSPECTIVE-SOURCE-ONLY-NO-FILL-20261228-V1"
REG_KIND="ARZ_DIAGNOSTIC_SHADOW_REGISTRATION_V1"
EVENT_KIND="ARZ_DIAGNOSTIC_SHADOW_NO_FILL_EVENT_V1"
HEX40=re.compile(r"[0-9a-f]{40}\Z")
HEX64=re.compile(r"[0-9a-f]{64}\Z")
EVENT_NAME=re.compile(r"\d{10}\.json\Z")
MAX_EVENTS=16000
SAFETY={"financial_decision":"NO-GO","live_trading":"DISABLED","real_capital_authorized_usd":0,"paper_qualified_days":0,"hypothetical_fills":0,"actual_fills":0,"pnl_usdc":None,"execution_costs_verified":False}
def fail(msg):raise ValueError(msg)
def req(x,msg):
    if not x:fail(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def iso(t):return datetime.fromtimestamp(t,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def runtime_hash():
    files=(Path(__file__),Path(source.__file__),Path(source.__file__).with_name("strat01_base_identity_forward.py"))
    return sha(canonical({p.name:sha(p.read_bytes()) for p in files}))
def now_clock(n):
    req(type(n)is int and 1793059200<=n<=4102444800,"invalid clock")
    return n

def read(path,limit):
    p=Path(path)
    req(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit,"unsafe input")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:raw=f.read(limit+1)
    req(len(raw)<=limit,"oversized input")
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:fail("duplicate json key")
            d[k]=v
        return d
    out=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:fail("nonfinite JSON"))
    req(type(out)is dict,"expected JSON object")
    return out,sha(raw)

def safe_root(root):
    root=Path(root)
    req(root.is_dir() and not root.is_symlink(),"missing/unsafe shadow root")
    req(set(p.name for p in root.iterdir())<={"registration.json","events",".shadow.lock"},"unknown shadow state; review required")
    req(not(root/"events").is_symlink() and (not(root/"events").exists() or (root/"events").is_dir()),"unsafe events directory")
    return root

def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def write_once(path,obj):
    data=json.dumps(obj,indent=2,sort_keys=True,allow_nan=False).encode()+b"\n"
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    sync_dir(path.parent)

def register(root,baseline,now):
    now=now_clock(now)
    root=safe_root(root)
    req(not list(root.iterdir()),"registration requires new empty cohort directory")
    req(type(baseline)is str and HEX40.fullmatch(baseline),"reviewed baseline main commit required")
    r={"kind":REG_KIND,"protocol":PROTOCOL,"registered_at_unix":now,"registered_at_utc":iso(now),
       "first_eligible_close_unix":(now//BAR+1)*BAR,"first_eligible_close_utc":iso((now//BAR+1)*BAR),
       "reviewed_baseline_main":baseline,"runtime_sha256":runtime_hash(),"maximum_append_delay_seconds":MAX_APPEND_DELAY,
       "classification":"LOCAL_CLOCK_REGISTRATION_PENDING_INDEPENDENT_PUBLICATION_ATTESTATION",
       "source_only":True,"allow_fill_or_qualification":False,**SAFETY}
    write_once(root/"registration.json",r)
    return r

def registration(root):
    root=safe_root(root);r,h=read(root/"registration.json",16000)
    t=now_clock(r["registered_at_unix"]);expected={"kind":REG_KIND,"protocol":PROTOCOL,"registered_at_unix":t,"registered_at_utc":iso(t),
       "first_eligible_close_unix":(t//BAR+1)*BAR,"first_eligible_close_utc":iso((t//BAR+1)*BAR),
       "reviewed_baseline_main":r["reviewed_baseline_main"],"runtime_sha256":runtime_hash(),"maximum_append_delay_seconds":MAX_APPEND_DELAY,
       "classification":"LOCAL_CLOCK_REGISTRATION_PENDING_INDEPENDENT_PUBLICATION_ATTESTATION",
       "source_only":True,"allow_fill_or_qualification":False,**SAFETY}
    req(type(r["reviewed_baseline_main"])is str and HEX40.fullmatch(r["reviewed_baseline_main"]) and canonical(r)==canonical(expected),"changed registration/runtime; preserve cohort")
    return root,r,h

def receipt(src,audit):
    src,audit=Path(src),Path(audit)
    doc,h=read(src,source.MAX_BYTES_PER_CAPTURE)
    s=source.snapshot_summary(doc,filename=src.name)
    a,ah=read(audit,8_000_000)
    req(src.name==audit.name and a.get("investment_recommendation")=="NO-GO" and a.get("capital_activation_authorized")is False and a.get("live_trading")=="DISABLED" and a.get("market_trade_execution_profit_evidence_verified")is False,"not corresponding NO-GO source audit")
    q=a["source_capture_audit"]
    req(q.get("errors")==[] and q.get("conflicts")==[] and q["file_count"]==q["valid_source_files"]==len(q["source_manifest"]) and q.get("qualified_trading_days")==0 and q.get("source_exact_20USDC_execution_fee_paid_verified")is False,"invalid or promoted audit")
    m={"filename":src.name,"sha256":h,"first_seen":s["first_seen"],"closed_bar_start":s["bar_start"],
       "two_asset_bar_received":s["two_asset_bar_received"],"observed_bar_close_lag_seconds":s["observed_bar_close_lag_seconds"],
       "operational_timeliness_1h_both_assets":s["operational_timeliness_1h_both_assets"],"runner_reported_event_name":s["runner_reported_event_name"],
       "runner_reported_run_id":s["runner_reported_run_id"]}
    matches=[x for x in q["source_manifest"] if x.get("filename")==src.name]
    req(len(matches)==1 and canonical(matches[0])==canonical(m),"source bytes/metadata differ from exact audit")
    t=s["bar_start"];seen=int(source.iso_utc(s["first_seen"]).timestamp())
    req(type(t)is int and t%BAR==0 and t==(seen//BAR-1)*BAR,"not current last completed target")
    candles={c["asset"]:c["status"] for c in doc["data"]["provider_candles"]}
    quotes={c["asset"]:c["status"] for c in doc["data"]["quotes"]}
    reason=("NO_FILL_NO_COMPLETE_PAIRED_SOURCE" if not s["two_asset_bar_received"] else
            "NO_FILL_SOURCE_LATE_DIAGNOSTIC" if not s["operational_timeliness_1h_both_assets"] else
            "NO_FILL_COST_SIGNAL_PROOF_ADAPTER_UNIMPLEMENTED")
    return {"bar_start":t,"bar_close":t+BAR,"first_seen_unix":seen,"first_seen_utc":iso(seen),
       "source_filename":src.name,"source_sha256":h,"audit_sha256":ah,
       "runner_reported_event_name":s["runner_reported_event_name"],"runner_reported_run_id":s["runner_reported_run_id"],
       "runner_clock_independently_attested_by_this_tool":False,"source_original_publication_proven":False,
       "complete_pair":s["two_asset_bar_received"],"timely_pair":s["operational_timeliness_1h_both_assets"],
       "source_candle_status":candles,"source_quote_status":quotes,"reason":reason}

def build(rec,r,rh,appended,previous):
    req(rec["bar_close"]>=r["first_eligible_close_unix"] and rec["first_seen_unix"]>=r["registered_at_unix"],"historical receipt cannot enter registered shadow cohort")
    req(rec["runner_reported_event_name"]=="schedule" and type(rec["runner_reported_run_id"])is int and rec["runner_reported_run_id"]>0,"scheduled source runner provenance required")
    req(type(appended)is int and 0<=appended-rec["first_seen_unix"]<=MAX_APPEND_DELAY,"stale or future source receipt; no backfill")
    prevslot=previous["bar_start"] if previous else r["first_eligible_close_unix"]-BAR*2
    req(rec["bar_start"]>prevslot and (previous is None or rec["first_seen_unix"]>previous["first_seen_unix"] and appended>=previous["appended_unix"]),"out of order or revised observation")
    e={"kind":EVENT_KIND,"protocol":PROTOCOL,"registration_sha256":rh,"previous_event_sha256":previous["event_sha256"] if previous else None,
       "unobserved_slots_since_previous":(rec["bar_start"]-prevslot)//BAR-1,
       "appended_unix":appended,"appended_utc":iso(appended),"source_only":True,**rec,**SAFETY}
    e["event_sha256"]=sha(canonical(e))
    return e

def replay(root,src_dir,audit_dir):
    root,r,rh=registration(root);events=root/"events";out=[]
    paths=sorted(events.iterdir()) if events.exists() else []
    req(len(paths)<=MAX_EVENTS,"unbounded cohort")
    for p in paths:
        req(EVENT_NAME.fullmatch(p.name),"unexpected shadow file")
        e,_=read(p,32000);name=e.get("source_filename")
        req(type(name)is str and source.SNAP_FILENAME.fullmatch(name),"unsafe saved source name")
        src=Path(src_dir)/name;aud=Path(audit_dir)/name
        rec=receipt(src,aud)
        expected=build(rec,r,rh,e["appended_unix"],out[-1] if out else None)
        req(p.name==str(expected["bar_start"])+".json" and canonical(e)==canonical(expected),"changed chain, source, ordering or shadow record")
        out.append(e)
    return r,rh,out

def summary(r,rh,events,result):
    return {"kind":"ARZ_SHADOW_STATUS_NOT_QUALIFIED_PAPER","result":result,"protocol":PROTOCOL,"registration_sha256":rh,"registered_at_utc":r["registered_at_utc"],
       "first_eligible_close_utc":r["first_eligible_close_utc"],"observed_diagnostic_slots":len(events),
       "complete_pair_slots":sum(e["complete_pair"] for e in events),"timely_pair_slots":sum(e["timely_pair"] for e in events),
       "unobserved_gap_slots":sum(e["unobserved_slots_since_previous"] for e in events),
       "chain_tip_sha256":events[-1]["event_sha256"] if events else None,"qualified_account_performance":None,**SAFETY}

def append(root,src_dir,audit_dir,filename,now):
    now=now_clock(now);root=safe_root(root)
    req(type(filename)is str and source.SNAP_FILENAME.fullmatch(filename),"exact source basename required")
    lock=root/".shadow.lock"
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    os.close(fd)
    try:
        r,rh,events=replay(root,src_dir,audit_dir)
        rec=receipt(Path(src_dir)/filename,Path(audit_dir)/filename)
        req(rec["first_seen_unix"]<=now,"future source clock")
        # A previous exact file is idempotent even after the append window.
        existing=next((e for e in events if e["bar_start"]==rec["bar_start"]),None)
        if existing:
            req(rec["first_seen_unix"]>=existing["first_seen_unix"],"earlier conflicting attempt; no rewrite")
            if existing["source_sha256"]==rec["source_sha256"] and existing["audit_sha256"]==rec["audit_sha256"]:
                return summary(r,rh,events,"DUPLICATE_EXACT_RECEIPT_NO_ACTION")
            req(rec["first_seen_unix"]>existing["first_seen_unix"],"same-clock conflicting receipt")
            return summary(r,rh,events,"LATER_SAME_SLOT_RECEIPT_PRESERVED_FIRST_NO_ACTION")
        e=build(rec,r,rh,now,events[-1] if events else None)
        folder=root/"events"
        if not folder.exists():folder.mkdir(mode=0o700);sync_dir(root)
        write_once(folder/(str(e["bar_start"])+".json"),e)
        return summary(r,rh,events+[e],"APPENDED_PROSPECTIVE_DIAGNOSTIC_NO_FILL")
    finally:
        lock.unlink();sync_dir(root)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("register");q.add_argument("--root",type=Path,required=True);q.add_argument("--baseline-main",required=True)
    q=sub.add_parser("inspect");q.add_argument("--source",type=Path,required=True);q.add_argument("--audit",type=Path,required=True)
    for cmd in ("append","verify"):
        q=sub.add_parser(cmd);q.add_argument("--root",type=Path,required=True);q.add_argument("--source-dir",type=Path,required=True);q.add_argument("--audit-dir",type=Path,required=True)
        if cmd=="append":q.add_argument("--filename",required=True)
    a=p.parse_args()
    if a.cmd=="register":r=register(a.root,a.baseline_main,int(time.time()))
    elif a.cmd=="inspect":r={"classification":"RETROSPECTIVE_SOURCE_INSPECTION_NOT_NEW_PROSPECTIVE_OBSERVATION",**receipt(a.source,a.audit),**SAFETY}
    elif a.cmd=="append":r=append(a.root,a.source_dir,a.audit_dir,a.filename,int(time.time()))
    else:
        req(not(a.root/".shadow.lock").exists(),"unreviewed interrupted append")
        reg,rh,events=replay(a.root,a.source_dir,a.audit_dir);r=summary(reg,rh,events,"REPLAY_VERIFIED_NO_FINANCIAL_GO")
    print(json.dumps(r,sort_keys=True,indent=2,allow_nan=False))
if __name__=="__main__":main()
