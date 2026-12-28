#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only causal restore reconciliation for the frozen source-only shadow.

An independently retained, complete commit-tree inventory is an input, not
an attestation made by this script. Historical filenames before registration
are counted but do not enter or qualify the prospective cohort. No append,
network, provider, market, strategy, fake fills or paper credit.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import time

from scripts import strat01_prospective_shadow_ledger as shadow
from scripts import strat01_shadow_elapsed_coverage as elapsed

PREFIX = "reports/strat01/"
SOURCE = PREFIX + "forward/"
AUDIT = PREFIX + "audits/"
COHORT = PREFIX + "prospective-shadow-source-only-v1/"
REG = COHORT + "registration.json"
EVENTS = COHORT + "events/"
INVENTORY_LIMIT = 16_000_000
MAX_ENTRIES = 50_000


def require(ok, err):
    if not ok:
        raise ValueError(err)


def filename_seen(name):
    require(isinstance(name,str) and shadow.source.SNAP_FILENAME.fullmatch(name), "unexpected source or audit filename")
    t=datetime.strptime(name[:-5],"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    require(t.strftime("%Y%m%dT%H%M%SZ")+".json"==name,"noncanonical archive name")
    return shadow.now_clock(int(t.timestamp()))


def safe_dir(path):
    path=Path(path)
    require(path.is_dir() and not path.is_symlink(),"missing/unsafe immutable archive directory")
    return path


def pin(path, entry, limit):
    """Verify exact Git blob identity, byte count and independent local SHA256."""
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and 0<entry["size"]<=limit,"missing/unsafe archive blob")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        raw=f.read(limit+1)
    require(len(raw)==entry["size"],"archive blob size mismatch")
    git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(git_blob==entry["git_blob_sha1"],"archive Git blob mismatch")
    return hashlib.sha256(raw).hexdigest()


def inventory(path, expected_commit, expected_digest):
    data,digest=shadow.read(path,INVENTORY_LIMIT)
    require(type(expected_commit)is str and shadow.HEX40.fullmatch(expected_commit) and type(expected_digest)is str and shadow.HEX64.fullmatch(expected_digest),"independent inventory pins required")
    require(digest==expected_digest,"inventory digest mismatch")
    require(set(data)=={"schema_version","classification","commit_sha","tree_complete","entries"} and type(data["schema_version"])is int and data["schema_version"]==1 and data["classification"]=="RETAINED_COMPLETE_GITHUB_TREE_ARCHIVE_PATHS_METADATA_ONLY" and data["commit_sha"]==expected_commit and data["tree_complete"] is True,"inventory scope, commit or completeness mismatch")
    require(type(data["entries"])is list and 0<len(data["entries"])<=MAX_ENTRIES,"invalid inventory extent")
    out={}
    for e in data["entries"]:
        require(type(e)is dict and set(e)=={"path","git_blob_sha1","size"},"invalid inventory entry")
        p=e["path"]
        require(type(p)is str and p not in out and type(e["git_blob_sha1"])is str and shadow.HEX40.fullmatch(e["git_blob_sha1"]) and type(e["size"])is int and e["size"]>0,"duplicate or invalid inventory identity")
        if p.startswith(SOURCE):filename_seen(p[len(SOURCE):])
        elif p.startswith(AUDIT):filename_seen(p[len(AUDIT):])
        elif p.startswith(EVENTS):require(shadow.EVENT_NAME.fullmatch(p[len(EVENTS):]),"unknown cohort event path")
        else:require(p==REG,"out-of-scope inventory entry")
        out[p]=e
    require(REG in out,"registration absent from pinned inventory")
    return out,digest


def pinned_names(entries, prefix):
    return {p[len(prefix):] for p in entries if p.startswith(prefix)}


def local_names(path, registration, asof):
    found=set()
    for f in safe_dir(path).iterdir():
        seen=filename_seen(f.name)
        require(f.is_file() and not f.is_symlink(),"unsafe archive directory entry")
        require(seen<=asof,"local source or audit after restore cutoff")
        if seen>=registration:found.add(f.name)
    return found


def audit(root, src_dir, audit_dir, inventory_path, expected_commit, expected_digest, asof):
    asof=shadow.now_clock(asof)
    root=safe_dir(root);src_dir=safe_dir(src_dir);audit_dir=safe_dir(audit_dir)
    require(len({root.resolve(),src_dir.resolve(),audit_dir.resolve()})==3,"distinct cohort, source and audit directories required")
    require(not(root/".shadow.lock").exists() and not(root/".shadow.lock").is_symlink(),"interrupted or active append requires human review")
    entries,ih=inventory(inventory_path,expected_commit,expected_digest)
    pinned={REG:pin(root/"registration.json",entries[REG],16000)}
    _,reg,rh=shadow.registration(root)
    require(rh==pinned[REG] and reg["registered_at_unix"]<=asof,"registration differs from pinned blob or is after cutoff")
    regtime=reg["registered_at_unix"]
    all_sources=pinned_names(entries,SOURCE);all_audits=pinned_names(entries,AUDIT)
    require(all(filename_seen(n)<=asof for n in all_sources|all_audits),"pinned archive contains future timestamp for cutoff")
    candidates={n for n in all_sources if filename_seen(n)>=regtime}
    aud_candidates={n for n in all_audits if filename_seen(n)>=regtime}
    require(local_names(src_dir,regtime,asof)==candidates and local_names(audit_dir,regtime,asof)==aud_candidates,"local post-registration source/audit inventory mismatch")
    event_names=pinned_names(entries,EVENTS)
    event_dir=root/"events"
    local_events=set(p.name for p in safe_dir(event_dir).iterdir()) if event_dir.exists() else set()
    require(local_events==event_names,"local cohort event inventory mismatch")
    paths={REG:(root/"registration.json",16000)}
    for n in sorted(event_names):paths[EVENTS+n]=(event_dir/n,32000)
    for n in sorted(candidates):paths[SOURCE+n]=(src_dir/n,shadow.source.MAX_BYTES_PER_CAPTURE)
    for n in sorted(aud_candidates):paths[AUDIT+n]=(audit_dir/n,8_000_000)
    for p,(f,limit) in paths.items():pinned[p]=pin(f,entries[p],limit)
    # Existing frozen runtime verifies all event hashes, source/audit contents,
    # causal append times, no-fill fields, registration and chain ordering.
    coverage=elapsed.audit(root,src_dir,audit_dir,asof)
    r,rh2,events=shadow.replay(root,src_dir,audit_dir)
    require(rh==rh2 and reg==r and coverage["committed_diagnostic_slots"]==len(events) and coverage["chain_tip_sha256"]==(events[-1]["event_sha256"] if events else None),"cohort changed during read")
    problems=[];groups={};runs={};unscheduled=[];pre_eligible=[]
    for n in sorted(candidates-aud_candidates):problems.append({"kind":"RETAINED_SOURCE_WITHOUT_AUDIT","source_filename":n})
    for n in sorted(aud_candidates-candidates):problems.append({"kind":"RETAINED_AUDIT_WITHOUT_SOURCE","source_filename":n})
    for n in sorted(candidates&aud_candidates):
        rec=shadow.receipt(src_dir/n,audit_dir/n)
        require(rec["source_sha256"]==pinned[SOURCE+n] and rec["audit_sha256"]==pinned[AUDIT+n] and rec["first_seen_unix"]==filename_seen(n)<=asof,"receipt differs from pinned bytes or cutoff")
        if rec["bar_close"]<reg["first_eligible_close_unix"]:
            pre_eligible.append(n);continue
        if rec["runner_reported_event_name"]!="schedule" or type(rec["runner_reported_run_id"])is not int or rec["runner_reported_run_id"]<=0:
            unscheduled.append(n);continue
        run=rec["runner_reported_run_id"]
        if run in runs:
            problems.append({"kind":"REPEATED_SCHEDULE_RUN_ID_RETAINED_RECEIPTS","runner_reported_run_id":run,"source_filenames":[runs[run],n]})
        else:runs[run]=n
        groups.setdefault(rec["bar_start"],[]).append(rec)
    by_slot={e["bar_start"]:e for e in events}
    slot_status=[];stale_unjournaled=0;later_preserved=0
    for slot,records in sorted(groups.items()):
        records.sort(key=lambda x:x["first_seen_unix"])
        first=records[0];event=by_slot.get(slot)
        row={"bar_start_utc":shadow.iso(slot),"bar_close_utc":shadow.iso(slot+shadow.BAR),
             "earliest_retained_scheduled_source":first["source_filename"],"earliest_first_seen_utc":first["first_seen_utc"],
             "retained_scheduled_receipts":len(records),"earliest_complete_pair":first["complete_pair"],"earliest_timely_pair":first["timely_pair"],
             "journal_source_filename":event["source_filename"] if event else None}
        if event is None:
            stale=asof-first["first_seen_unix"]>shadow.MAX_APPEND_DELAY
            stale_unjournaled+=stale
            kind="STALE_EARLIEST_RETAINED_SOURCE_UNJOURNALED" if stale else "EARLIEST_RETAINED_SOURCE_UNJOURNALED_WITHIN_WINDOW"
            problems.append({"kind":kind,"source_filename":first["source_filename"],"bar_start_utc":shadow.iso(slot)})
        elif event["source_sha256"]!=first["source_sha256"] or event["audit_sha256"]!=first["audit_sha256"] or event["source_filename"]!=first["source_filename"]:
            kind="EARLIER_RETAINED_SCHEDULED_SOURCE_OMITTED"
            problems.append({"kind":kind,"earliest_source_filename":first["source_filename"],"journal_source_filename":event["source_filename"],"bar_start_utc":shadow.iso(slot)})
        else:
            kind="EARLIEST_RETAINED_SCHEDULED_SOURCE_JOURNALED"
            later_preserved+=len(records)-1
        row["status"]=kind;slot_status.append(row)
    for slot,e in sorted(by_slot.items()):
        if slot not in groups:problems.append({"kind":"JOURNAL_EVENT_WITHOUT_CORRESPONDING_ELIGIBLE_RETAINED_SCHEDULED_RECEIPT","source_filename":e["source_filename"],"bar_start_utc":shadow.iso(slot)})
    # Compare every read byte pin and all scoped names again. Run on a stable
    # immutable checkout/snapshot; this is not a mutual-exclusion mechanism.
    require(not(root/".shadow.lock").exists() and not(root/".shadow.lock").is_symlink(),"cohort changed during read")
    require(local_names(src_dir,regtime,asof)==candidates and local_names(audit_dir,regtime,asof)==aud_candidates,"archive names changed during read")
    local_events_after=set(p.name for p in safe_dir(event_dir).iterdir()) if event_dir.exists() else set()
    require(local_events_after==event_names,"event names changed during read")
    for p,(f,limit) in paths.items():require(pin(f,entries[p],limit)==pinned[p],"archive bytes changed during read")
    require(inventory(inventory_path,expected_commit,expected_digest)[1]==ih,"inventory changed during read")
    outcome=("ARCHIVE_REVIEW_REQUIRED_NO_BACKFILL" if problems else "RETAINED_ARCHIVE_RECONCILED_SOURCE_ONLY" if groups else "RETAINED_ARCHIVE_HAS_NO_ELIGIBLE_SCHEDULED_SOURCE")
    return {"schema_version":1,"classification":"READ_ONLY_PINNED_TREE_SOURCE_SHADOW_RESTORE_NOT_PAPER_OR_EXECUTION",
        "archive_integrity_outcome":outcome,"asof_utc":shadow.iso(asof),"pinned_commit":expected_commit,"inventory_sha256":ih,"inventory_tree_completeness_claim":"CALLER_SUPPLIED_COMPLETE_TREE_NOT_ATTESTED_BY_THIS_TOOL",
        "registration_sha256":rh,"registered_at_utc":reg["registered_at_utc"],"first_eligible_close_utc":reg["first_eligible_close_utc"],
        "inventory_source_count":len(all_sources),"inventory_audit_count":len(all_audits),"pre_registration_source_excluded_count":len(all_sources-candidates),"pre_registration_audit_excluded_count":len(all_audits-aud_candidates),
        "latest_source_filename_in_inventory":max(all_sources) if all_sources else None,"post_registration_sources":len(candidates),"post_registration_audits":len(aud_candidates),"verified_post_registration_source_audit_pairs":len(candidates&aud_candidates),
        "paired_pre_eligible_close_source_filenames":pre_eligible,"paired_unscheduled_or_unattested_runner_source_filenames":unscheduled,
        "eligible_retained_scheduled_slots":len(groups),"eligible_retained_scheduled_receipts":sum(len(x) for x in groups.values()),"verified_journal_events":len(events),"later_same_slot_receipts_preserved_count":later_preserved,"stale_unjournaled_eligible_slots":stale_unjournaled,
        "slot_reconciliation":slot_status,"problems":problems,"coverage":coverage,"verified_local_post_registration_blob_sha256":pinned,
        "source_only":True,"provider_publication_independently_verified":False,"runner_reported_schedule_independently_attested_by_this_tool":False,"original_publication_timing_proven":False,"continuous_runtime_or_uptime_verified":False,"qualified_account_performance":None,"backfill_or_repair_performed":False,**shadow.SAFETY}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--source-dir",type=Path,required=True);p.add_argument("--audit-dir",type=Path,required=True)
    p.add_argument("--inventory",type=Path,required=True);p.add_argument("--commit",required=True);p.add_argument("--inventory-sha256",required=True)
    p.add_argument("--asof-utc",required=True,help="Fixed actual archived observation cutoff in YYYY-MM-DDTHH:MM:SSZ; cannot be future")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();t=datetime.strptime(a.asof_utc,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    require(shadow.iso(int(t.timestamp()))==a.asof_utc and int(t.timestamp())<=int(time.time()),"future or noncanonical restore cutoff")
    out=a.output.resolve()
    require(not a.output.exists() and not a.output.is_symlink() and all(not out.is_relative_to(Path(x).resolve()) for x in (a.root,a.source_dir,a.audit_dir)),"output must be new and outside archive")
    r=audit(a.root,a.source_dir,a.audit_dir,a.inventory,a.commit,a.inventory_sha256,int(t.timestamp()))
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({"archive_integrity_outcome":r["archive_integrity_outcome"],"problem_count":len(r["problems"]),"eligible_retained_scheduled_slots":r["eligible_retained_scheduled_slots"],"verified_journal_events":r["verified_journal_events"],"financial_decision":"NO-GO"},sort_keys=True))
    if r["problems"]:raise SystemExit(2)


if __name__=="__main__":main()
