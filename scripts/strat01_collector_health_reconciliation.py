#!/usr/bin/env python3
"""Read-only, offline reconciliation of source health and alternative retained pages.

No network, credential, provider retry, order, cost proof or qualification.
Never converts a cooldown or a replacement-source page into a paper fill.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time

from scripts import strat01_capture_slot_preflight as legacy
from scripts import strat01_investment_readiness as source
from scripts import strat01_geckoterminal_native_candle_recovery as alt

BAR=14400
EMPTY_SHA=hashlib.sha256(b"").hexdigest()
HEX40=re.compile(r"[0-9a-f]{40}\Z")
HEX64=re.compile(r"[0-9a-f]{64}\Z")
SAFETY={"financial_decision":"NO-GO","live_trading":"DISABLED","real_capital_authorized_usd":0,"paper_qualified_days":0,"execution_costs_verified":False}
def req(x,m):
    if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def git_blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def iso(t):return datetime.fromtimestamp(t,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def strict(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            req(k not in d,"duplicate JSON key");d[k]=v
        return d
    def invalid(_):raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
def integer(x):return type(x)is int
def archive_tree(source_dir):
    d=Path(source_dir)
    req(d.is_dir() and not d.is_symlink(),"unsafe source directory")
    fs=sorted(d.iterdir())
    req(0<len(fs)<=source.MAX_CAPTURE_FILES,"empty or unbounded source")
    rows=[]
    for f in fs:
        req(f.is_file() and not f.is_symlink() and source.SNAP_FILENAME.fullmatch(f.name) and 0<f.stat().st_size<=source.MAX_BYTES_PER_CAPTURE,"unsafe source file")
        b=f.read_bytes()
        req(0<len(b)<=source.MAX_BYTES_PER_CAPTURE,"unsafe source bytes")
        rows.append({"path":"reports/strat01/forward/"+f.name,"git_blob_sha1":git_blob(b),"bytes":len(b)})
    return rows

def analyze(source_dir,pinned,*,now,expected_main=None):
    req(integer(now),"actual UTC whole seconds required")
    req(pinned.get("repo")=="DashSaman/Arz" and pinned.get("schema")=="ARZ_PINNED_RETAINED_FORWARD_GIT_BLOBS_V1" and HEX40.fullmatch(pinned.get("commit","")),"invalid old pin")
    tree=archive_tree(source_dir)
    req(tree==pinned.get("files"),"retained source changed; revalidate before use")
    if expected_main is not None:
        req(expected_main.get("repo")=="DashSaman/Arz" and expected_main.get("tree_truncated") is False and HEX40.fullmatch(expected_main.get("commit","")) and expected_main.get("source_files")==tree,"actual main source tree drift")
    audit=source.audit_capture_dir(Path(source_dir))
    req(audit["errors"]==[] and audit["conflicts"]==[] and audit["file_count"]==audit["valid_source_files"]==len(tree),"corrupted source audit")
    preflight=legacy.decide(Path(source_dir),now)
    req(preflight["real_capital_authorized_usd"]==0 and preflight["qualifying_paper_days"]==0 and preflight["live_trading"]=="DISABLED" and preflight["financial_decision"]=="NO-GO","preflight promoted")
    health=preflight["source_health"]
    last_pair=health["last_complete_paired_observation_unix"]
    scopes={"all":_counter(),"current_outage_after_last_pair":_counter()}
    last_idx=None
    for row in audit["source_manifest"]:
        f=Path(source_dir)/row["filename"]
        doc,digest=source.read_strict(f,source.MAX_BYTES_PER_CAPTURE)
        req(digest==row["sha256"],"source manifest changed")
        s=source.snapshot_summary(doc,filename=f.name)
        observed=int(source.iso_utc(s["first_seen"]).timestamp())
        req(observed<=now,"future source")
        # No transport bytes from old JSON are inferred. Exact SHA256(empty)
        # was recorded by collector after reading zero-byte successful body.
        _update(scopes["all"],doc,s)
        if last_pair is None or observed>last_pair:_update(scopes["current_outage_after_last_pair"],doc,s)
        if s["two_asset_bar_received"]:last_idx=s["bar_start"]
    for k in scopes: scopes[k]=_public(scopes[k])
    req(archive_tree(source_dir)==tree,"archive changed while analyzing")
    # Independent corroboration only; preflight's exact original code owns
    # access stop and cooldown semantics. Never authorize a retry ourselves.
    earliest=health["earliest_same_source_recheck_unix"]
    explicit_stop_codes=list(legacy.PROVIDER_ACCESS_STOP_ERRORS)
    return {
       "schema_version":1,"classification":"COLLECTOR_ARCHIVE_HEALTH_OFFLINE_NO_SOURCE_QUERY",
       "repo":"DashSaman/Arz","actual_main_commit":expected_main["commit"] if expected_main else None,
       "prior_source_pin_commit":pinned["commit"],"source_tree_matches_prior_pin":True,"current_main_tree_verified":expected_main is not None,
       "asof_utc":iso(now),"source_manifest_files":len(tree),
       "distinct_complete_pairs":len(audit["complete_both_asset_bar_starts"]),
       "distinct_timely_pairs":len(audit["operationally_timely_both_market_bar_starts"]),
       "longest_complete_pairs":audit["max_consecutive_complete_both_asset_bars"],
       "longest_timely_pairs":audit["max_consecutive_operationally_timely_bars"],
       "latest_complete_bar_close_utc":iso(max(audit["complete_both_asset_bar_starts"])+BAR) if audit["complete_both_asset_bar_starts"] else None,
       "latest_capture_utc":iso(health["last_retained_observation_unix"]) if health["last_retained_observation_unix"] is not None else None,
       "latest_complete_pair_observed_at_utc":iso(last_pair) if last_pair is not None else None,
       "outage_since_last_successful_pair_seconds":now-last_pair if last_pair is not None else None,
       "cooldown_recheck_earliest_utc":iso(earliest) if earliest is not None else None,
       "actual_clock_preflight":preflight,
       "scopes":scopes,"recorded_explicit_stop_codes":sorted(explicit_stop_codes),
       "source_permission_inferred_from_absence_of_stop":False,
       "cause_beyond_recorded_empty_body_and_errors_proven":False,
       "replacement_source_authorized":False,"no_live_market_requests_in_this_analysis":True,
       "paper_shadow_source_only_registration_distinct_from_actual_fills":True,
       "limitations":["Empty-body digest is retained collector evidence, not independently retained original HTTP transport bytes or provider outage root-cause proof.","Base RPC informational quotes are not delayed follower BUY and SELL execution evidence.","Current preflight determines no-capture based on its exact state. A future clock after cooldown is not evidence that a provider became reliable or allowed.","No price bars are fabricated or carried forward. Toobit spot market data and order execution are economically and operationally separate from Base DEX source."],**SAFETY}

def _counter():
    return {"attempts":0,"target_slots":set(),"complete_files":0,"timely_files":0,"candles":Counter(),"candle_errors":Counter(),"quotes":Counter(),"quote_errors":Counter(),"base_rpc_errors":Counter(),"network_cost_errors":Counter(),"explicit_access_stop_errors":Counter()}

def _check_missing_receipt(candle, summary):
    """Check retained request metadata without inferring why the bar is absent."""
    start = summary["bar_start"]
    req(integer(start) and start % BAR == 0, "missing closed slot")
    pair = candle.get("internal_pair_id_unverified")
    req(integer(pair) and pair == source.SOURCE_ASSETS[candle["asset"]]["old_pair_id"],
        "missing receipt for wrong market")
    req(integer(candle.get("requested_bar_start")) and candle["requested_bar_start"] == start
        and integer(candle.get("bar_closed_at")) and candle["bar_closed_at"] == start + BAR,
        "missing receipt for wrong slot")
    seen = candle.get("first_observed_at")
    collected = int(source.iso_utc(summary["first_seen"]).timestamp())
    req(integer(seen) and start + BAR <= seen <= collected + 180, "invalid missing receipt time")
    req(integer(candle.get("bar_count")) and candle["bar_count"] == 0 and candle.get("bars") == [],
        "missing receipt contains bars")
    req(source.valid_digest(candle.get("source_sha256")), "missing body digest")
    req(candle.get("approved_as_execution_price") is False
        and candle.get("source_publication_at_original_bar_close_proven") is False,
        "missing receipt promoted")


def _update(c,doc,s):
    b=doc["data"];c["attempts"]+=1
    if s["bar_start"] is not None:c["target_slots"].add(s["bar_start"])
    c["complete_files"]+=s["two_asset_bar_received"];c["timely_files"]+=s["operational_timeliness_1h_both_assets"]
    for x in b["provider_candles"]:
        k=x["asset"]+"|"+x["status"];c["candles"][k]+=1
        if x["status"] == "MISSING_CANDLE_AMBIGUOUS":
            _check_missing_receipt(x, s)
            evidence = "RECORDED_SHA256_EMPTY_BODY" if x["source_sha256"] == EMPTY_SHA else "NONEMPTY_BODY_NO_BAR"
            c["candles"][x["asset"]+"|"+evidence] += 1
        else:
            req(x.get("source_sha256") != EMPTY_SHA, "empty-source digest inconsistent")
        if x.get("error"):
            c["candle_errors"][x["asset"]+"|"+x["error"]]+=1
            _stop(c,"candle",x["error"])
    for x in b["quotes"]:
        c["quotes"][x["asset"]+"|"+x["status"]]+=1
        if x.get("error"):
            c["quote_errors"][x["asset"]+"|"+x["error"]]+=1
            _stop(c,"quote",x["error"])
    err=b.get("base_rpc_error")
    if err:c["base_rpc_errors"][err]+=1;_stop(c,"base_rpc",err)
    err=b.get("network_cost_source",{}).get("reason")
    if err:c["network_cost_errors"][err]+=1;_stop(c,"network_cost",err)
def _stop(c,label,err):
    req(type(err)is str and len(err)<=200,"invalid bounded error")
    if err in legacy.PROVIDER_ACCESS_STOP_ERRORS:c["explicit_access_stop_errors"][label+"|"+err]+=1
def _public(c):
    return {k:(len(v) if isinstance(v,set) else dict(sorted(v.items())) if isinstance(v,Counter) else v) for k,v in c.items()}

def source_control_observation(p):
    """Only summarise an existing preflight receipt, never construct market data."""
    req(p.get("classification")=="RUNTIME_SLOT_PREFLIGHT_NOT_MARKET_DATA" and p.get("financial_decision")=="NO-GO" and p.get("live_trading")=="DISABLED" and p.get("real_capital_authorized_usd")==0 and p.get("qualifying_paper_days")==0 and type(p.get("capture"))is bool,"wrong preflight receipt")
    now=source.iso_utc(p["actual_wall_clock_utc"])
    slot=p.get("target_bar_start_unix")
    req(slot is None or integer(slot) and slot%BAR==0 and slot==(int(now.timestamp())//BAR-1)*BAR,"invalid preflight target")
    req(p.get("decision") in {"NO_CLOSED_OOS_BAR","ALREADY_PAIRED_TIMELY_SKIP_DUPLICATE","PAIR_SOURCE_OUTAGE_COOLDOWN","PROVIDER_ACCESS_REVIEW_REQUIRED","CAPTURE_ONCE_AT_ACTUAL_CLOCK","CAPTURE_ONCE_AFTER_SOURCE_OUTAGE_COOLDOWN"},"unknown preflight choice")
    req((slot is None)==(p["decision"]=="NO_CLOSED_OOS_BAR"),"target bar required for this decision")
    req(p["capture"]==(p["decision"] in {"CAPTURE_ONCE_AT_ACTUAL_CLOCK","CAPTURE_ONCE_AFTER_SOURCE_OUTAGE_COOLDOWN"}),"preflight capture flag inconsistent")
    reason="PREFLIGHT_ALLOWED_ATTEMPT_NOT_A_CAPTURE" if p["capture"] else "NO_NEW_SOURCE_QUERY_CONTROL_ONLY"
    return {"classification":"CONTROL_OBSERVATION_NOT_MARKET_SOURCE_NOT_PAPER","reason":reason,"decision":p["decision"],"target_bar_start_unix":slot,"actual_wall_clock_utc":p["actual_wall_clock_utc"],"source_bar_created":False,"shadow_market_receipt_created":False,"prospective_observation_qualified":False,**SAFETY}

def existing_gecko_first_page_diagnostic(pages):
    """Validate actual earlier typed pages as a coverage/timing clue, never a new trial."""
    out=[]
    for a in alt.MARKETS:
        name=f"{a}_first.jsonl";path=pages/name;mp=pages/f"{a}_first.meta.json"
        rows,head=alt.validate_page(path,mp,a,alt.CUTOFF,alt.PINS[name])
        target=alt.CUTOFF-BAR;selected=[r for r in rows if r["timestamp"]==target]
        req(len(selected)==1,"retained typed page lacks exact last completed target")
        ts=head["observed_at_ms"]
        req(integer(ts) and ts>=alt.CUTOFF*1000,"alternative observed before close")
        age=ts-alt.CUTOFF*1000
        out.append({"asset":a,"pool":alt.MARKETS[a]["pool"],"token":alt.MARKETS[a]["token"],"quote":alt.USDC,"head_observed_at_ms":ts,"reported_age_after_target_close_seconds":age/1000,"within_1h_diagnostic":age<=3600000,"record_count_in_historical_page":len(rows),"selected_target_open_utc":iso(target),"selected_row_sha256":sha(json.dumps(selected[0],sort_keys=True,separators=(",",":"),allow_nan=False).encode()),"typed_page_sha256":alt.PINS[name],"typed_metadata_sha256":alt.META_PINS[mp.name]})
    return {"classification":"EARLIER_RETAINED_TYPED_INDEXED_SOURCE_TIMING_DIAGNOSTIC_NOT_NEW_PROSPECTIVE_DATA","target_closed_at_utc":iso(alt.CUTOFF),"both_exact_target_rows_present":True,"both_reported_within_one_hour":all(x["within_1h_diagnostic"] for x in out),"assets":out,"observed_at_is_provider_connector_reported_not_independent_host_clock":True,"raw_upstream_http_bytes_verified":False,"full_swap_log_completeness_verified":False,"current_live_endpoint_probed":False,"same_candle_semantics_as_legacy_proven":False,"not_registered_post107_shadow_observation":True,**SAFETY}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir",type=Path,required=True);p.add_argument("--pinned",type=Path,required=True)
    p.add_argument("--main-tree",type=Path);p.add_argument("--typed-pages",type=Path)
    p.add_argument("--frozen-actual-preflight",type=Path,help="Existing actual-clock receipt only; no clock override")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    req(not a.output.exists() and not a.output.resolve().is_relative_to(a.source_dir.resolve()) and (a.typed_pages is None or not a.output.resolve().is_relative_to(a.typed_pages.resolve())),"unsafe output path")
    old=strict(a.pinned.read_bytes());cur=strict(a.main_tree.read_bytes()) if a.main_tree else None
    if a.frozen_actual_preflight:
        b=a.frozen_actual_preflight.read_bytes();pre=strict(b);now=int(source.iso_utc(pre["actual_wall_clock_utc"]).timestamp())
    else:b=None;pre=None;now=int(time.time())
    r=analyze(a.source_dir,old,now=now,expected_main=cur)
    if pre is not None:req(pre==r["actual_clock_preflight"],"exact saved actual-clock decision did not reproduce")
    r["control_observation"]=source_control_observation(r["actual_clock_preflight"])
    if pre is not None:r["saved_preflight_sha256"]=sha(b)
    r["pinned_list_sha256"]=sha(a.pinned.read_bytes())
    if a.main_tree:r["current_main_tree_metadata_sha256"]=sha(a.main_tree.read_bytes())
    if a.typed_pages:r["alternative_prior_typed_evidence"]=existing_gecko_first_page_diagnostic(a.typed_pages)
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")

if __name__=="__main__":main()
