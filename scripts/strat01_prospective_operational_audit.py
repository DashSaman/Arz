#!/usr/bin/env python3
"""Offline source-clock coverage; never a paper execution qualification adapter."""
import argparse
from collections import Counter
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import re

BAR=14400
DAY=86400
GRACE=3600
START=1793059200
WORKFLOW=397678963
HEX40=re.compile(r"[0-9a-f]{40}\Z")
HEX64=re.compile(r"[0-9a-f]{64}\Z")
FILENAME=re.compile(r"\d{8}T\d{6}Z\.json\Z")
ROOT="reports/strat01/forward/"

def refuse(msg): raise ValueError(msg)
def timestamp(v):
    if not isinstance(v,str): refuse("UTC text required")
    x=datetime.fromisoformat(v.replace("Z","+00:00"))
    if x.tzinfo is None or x.utcoffset().total_seconds()!=0: refuse("UTC only")
    if x.timestamp()%1: refuse("whole UTC seconds only")
    return int(x.timestamp())
def iso(t): return datetime.fromtimestamp(t,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def strict(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d: refuse("duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:refuse("nonfinite JSON"))
def digest(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def require(value,msg):
    if not value:refuse(msg)

def compute(snapshot, audit, pinned, *, asof):
    require(type(asof)is int and asof>=START+DAY,"invalid audit cutoff")
    require(snapshot.get("schema")=="ARZ_GITHUB_SCHEDULE_AND_TREE_SNAPSHOT_V1" and snapshot.get("repo")=="DashSaman/Arz" and HEX40.fullmatch(snapshot.get("commit","")) and snapshot.get("tree_truncated") is False,"wrong repository or incomplete tree")
    pages=snapshot["schedule_pages"]; runs=snapshot["runs"]
    require(type(pages)is list and 0<len(pages)<=100 and type(runs)is list and 0<len(runs)<=10000,"invalid bounded run snapshot")
    require([p["page"] for p in pages]==list(range(1,len(pages)+1)) and all(type(p["rows"])is int and p["rows"]>0 and p["total_count"]==len(runs) for p in pages) and sum(p["rows"] for p in pages)==len(runs),"incomplete or drifting pagination")
    by_id={}
    for r in runs:
        k=r["id"]
        require(type(k)is int and k>0 and k not in by_id and r["workflow_id"]==WORKFLOW and r["head_branch"]=="main" and r["event"]=="schedule" and HEX40.fullmatch(r["head_sha"]),"invalid or duplicated scheduler metadata")
        created,started,updated=map(timestamp,(r["created_at"],r["run_started_at"],r["updated_at"]))
        require(created<=started<=updated<=asof,"missing or future scheduler observation clock")
        require(r["status"]=="completed" and r["conclusion"] in ("success","cancelled","failure","timed_out","skipped","neutral","action_required","stale","startup_failure"),"unknown or incomplete schedule status")
        by_id[k]=(r,created,started,updated)
    files=snapshot["source_files"]
    require(pinned.get("schema")=="ARZ_PINNED_RETAINED_FORWARD_GIT_BLOBS_V1" and pinned.get("repo")=="DashSaman/Arz" and HEX40.fullmatch(pinned.get("commit","")) and files==pinned.get("files"),"tree differs from independently pinned captures; revalidate before reporting")
    source_names=set()
    for f in files:
        p=f["path"]
        require(p.startswith(ROOT) and FILENAME.fullmatch(p.removeprefix(ROOT)) and p.removeprefix(ROOT) not in source_names and HEX40.fullmatch(f["git_blob_sha1"]) and type(f["bytes"])is int and f["bytes"]>0,"invalid source tree entry")
        source_names.add(p.removeprefix(ROOT))
    require(audit.get("investment_recommendation")=="NO-GO" and audit.get("capital_activation_authorized")is False and audit.get("live_trading")=="DISABLED" and audit.get("market_trade_execution_profit_evidence_verified") is False,"source audit misrepresents authorization")
    ledger=audit["source_capture_audit"]; rows=ledger["source_manifest"]
    require(ledger["conflicts"]==[] and ledger["errors"]==[] and len(rows)==len(files)==ledger["file_count"]==ledger["valid_source_files"] and ledger.get("qualified_trading_days")==0 and ledger.get("source_exact_20USDC_execution_fee_paid_verified")is False and ledger.get("full_historical_continuous_warmup_verified")is False,"invalid or promoted source audit")
    matched={}; seen_names=set(); linked_non_success=0; unlinked=0; all_slots=set();complete=set();timely=set(); source_attempts={}
    for r in rows:
        t,seen,name=r["closed_bar_start"],timestamp(r["first_seen"]),r["filename"]
        require(name in source_names and name not in seen_names and HEX64.fullmatch(r["sha256"]), "missing/duplicate source manifest item")
        seen_names.add(name)
        require(type(t)is int and t%BAR==0 and START<=t and t+BAR<=seen<=asof and t==(seen//BAR-1)*BAR,"invalid or backdated target bar")
        require(type(r["two_asset_bar_received"])is bool and type(r["operational_timeliness_1h_both_assets"])is bool,"bad completeness flags")
        lags=r["observed_bar_close_lag_seconds"]
        require(type(lags)is dict and set(lags)<=set(("WETH","cbBTC")) and all(type(n)is int and 0<=n<=seen-t-BAR+180 for n in lags.values()),"invalid lag evidence")
        require(not r["two_asset_bar_received"] or set(lags)=={"WETH","cbBTC"},"complete pair lacks both lags")
        require(r["operational_timeliness_1h_both_assets"]==(r["two_asset_bar_received"] and all(n<=GRACE for n in lags.values())),"bad source timeliness")
        k=r.get("runner_reported_run_id")
        if k is None:unlinked+=1
        else:
            require(type(k)is int and k in by_id and k not in matched and r.get("runner_reported_event_name")=="schedule","source runner not in complete schedule snapshot")
            run,_,start,finish=by_id[k]
            require(start<=seen<=finish,"source first-seen not within actual matched run")
            matched[k]=r
            linked_non_success+=run["conclusion"]!="success"
        all_slots.add(t); source_attempts.setdefault(t,[]).append(r)
        if r["two_asset_bar_received"]:complete.add(t)
        if r["operational_timeliness_1h_both_assets"]:timely.add(t)
    require(source_names==seen_names and sorted(complete)==ledger["complete_both_asset_bar_starts"] and sorted(timely)==ledger["operationally_timely_both_market_bar_starts"],"audit aggregate inconsistent with manifest")
    def longest(slots):
        prev=None;run=best=0
        for t in sorted(slots):
            run=run+1 if prev is not None and t==prev+BAR else 1
            prev=t;best=max(best,run)
        return best
    require(longest(complete)==ledger["max_consecutive_complete_both_asset_bars"] and longest(timely)==ledger["max_consecutive_operationally_timely_bars"],"audit streak inconsistent")
    # Day is the UTC bar-open day; do not mark last slots missed until their
    # full one-hour diagnostic grace has elapsed, including midnight closure.
    cutoff=((asof-GRACE)//BAR)*BAR
    require(cutoff>=START and (cutoff-START)//BAR<=15000,"unbounded scoring grid")
    grid=set(range(START,cutoff,BAR))
    def summarize(g):
        return {"elapsed_expected_slots":len(g),"distinct_requested_slots":len(g&all_slots),"complete_pairs":len(g&complete),"timely_complete_pairs":len(g&timely),"missed_complete_pair_slots":len(g-complete),"missing_timely_pair_slots":len(g-timely),"source_capture_attempts_targeting_elapsed_slots":sum(len(source_attempts.get(t,[])) for t in g)}
    days=[]
    for d in range(START,cutoff,DAY):
        g=set(range(d,min(d+DAY,cutoff),BAR))
        dayruns=[r for r,c,_,_ in by_id.values() if d<=c<d+DAY]
        day={**summarize(g),"utc_bar_open_date":iso(d)[:10],"nominal_schedule_opportunities_if_full_day":12 if len(g)==6 else None,"scheduled_jobs_created_that_utc_day":len(dayruns),"successful_schedule_jobs_created":sum(r["conclusion"]=="success" for r in dayruns),"complete_six_bar_data_day":len(g)==6 and g<=complete,"timely_six_bar_data_day":len(g)==6 and g<=timely,"qualified_prospective_paper_day":False}
        days.append(day)
    recent=days[-7:]
    return {"schema_version":1,"classification":"SCHEDULE_AND_SOURCE_OPERATIONAL_AUDIT_NOT_PAPER_OR_EXECUTION","current_main_commit":snapshot["commit"],"prior_pinned_capture_commit":pinned["commit"],"asof_utc":iso(asof),"elapsed_grid_close_cutoff_utc":iso(cutoff),"start_bar_utc_inclusive":iso(START),"current_capture_tree_matches_prior_exactly":True,
      "scheduled_runs_returned":len(runs),"schedule_status_counts":dict(Counter(r["conclusion"] for r in runs)),"retained_files":len(rows),"capture_files_bound_to_unique_run_ids_and_clock":len(matched),"linked_captures_in_non_success_runs":linked_non_success,"source_files_without_independent_run_match":unlinked,"scheduled_runs_without_retained_capture":len(by_id.keys()-matched.keys()),"runs_with_complete_source_file":sum(r["two_asset_bar_received"] for r in matched.values()),"runs_with_timely_complete_source_file":sum(r["operational_timeliness_1h_both_assets"] for r in matched.values()),
      "all_elapsed_grid":summarize(grid),"longest_complete_pairs":longest(complete),"longest_timely_pairs":longest(timely),"latest_complete_pair_close_utc":iso(max(complete)+BAR) if complete else None,"latest_timely_pair_close_utc":iso(max(timely)+BAR) if timely else None,"latest_source_attempt_utc":max((r["first_seen"] for r in rows),key=timestamp),"current_consecutive_timely_tail":next((i for i in range(len(grid)+1) if cutoff-(i+1)*BAR not in timely),len(grid)),
      "last_seven_utc_bar_open_days":{k:sum(d[k] for d in recent) for k in ("elapsed_expected_slots","distinct_requested_slots","complete_pairs","timely_complete_pairs","missed_complete_pair_slots","source_capture_attempts_targeting_elapsed_slots","scheduled_jobs_created_that_utc_day","successful_schedule_jobs_created")},
      "last_seven_date_range":[recent[0]["utc_bar_open_date"],recent[-1]["utc_bar_open_date"]],"daily":days,"complete_six_bar_days":sum(d["complete_six_bar_data_day"] for d in days),"timely_six_bar_days":sum(d["timely_six_bar_data_day"] for d in days),"workflow_state_observation":snapshot["workflow_states"],
      "required_contiguous_timely_pairs":194,"required_qualified_paper_days":90,"required_closed_cycles":100,"qualified_prospective_paper_days":0,"independent_follower_costs_verified":False,"actual_paper_account_performance":None,"diagnostic_only":True,"qualification_adapter_implemented":False,"host_uptime_or_alert_delivery_proven":False,"financial_decision":"NO-GO","live_trading":"DISABLED","real_capital_authorized_usd":0,
      "limitations":["Run creation UTC date differs from target bar UTC open date; success is not a market capture.", "Matching run metadata and immutable source manifest does not prove a provider's first publication time, receipt completeness, quote execution or independent host uptime.","The newest fully elapsed target with grace is included even if no source file exists; no missing candle or paper observation is imputed.","A complete/timely six-bar source day is not a qualified paper-account day. Runtime costs/signal proof gate and actual deployment remain separate."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("snapshot","capture-audit","pinned-captures","out"):p.add_argument("--"+a,type=Path,required=True)
    p.add_argument("--asof-utc",required=True)
    a=p.parse_args()
    require(not a.out.exists() and len({x.resolve() for x in (a.snapshot,a.capture_audit,a.pinned_captures,a.out)})==4,"outputs must be new separate files")
    sb,ab,pb=[x.read_bytes() for x in (a.snapshot,a.capture_audit,a.pinned_captures)]
    s=strict(sb); receipt=s["latest_audit"]
    require(a.capture_audit.name==Path(receipt["path"]).name and len(ab)==receipt["bytes"] and blob(ab)==receipt["git_blob_sha1"] and digest(ab)==receipt["sha256"],"saved in-run audit differs from current pinned blob")
    r=compute(s,strict(ab),strict(pb),asof=timestamp(a.asof_utc))
    r["input_sha256"]={"normalized_schedule_tree":digest(sb),"exact_latest_capture_audit":digest(ab),"prior_pinned_capture_list":digest(pb)}
    with a.out.open("x",encoding="utf-8") as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")

if __name__=="__main__":main()
