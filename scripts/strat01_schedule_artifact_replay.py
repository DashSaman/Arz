#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only replay of downloaded existing STRAT-01 GitHub run artifacts.

Validate each archive against separately pinned retained Git blobs and replay
the canonical preflight at its recorded UTC clock; assess current decision
without running a collector. This tool cannot authenticate GitHub metadata by
itself and never makes a market request, appends, dispatches, or grants credit.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import time
import zipfile

from scripts import strat01_capture_slot_preflight as preflight
from scripts import strat01_shadow_archive_reconciliation as restore
from scripts import strat01_prospective_shadow_ledger as shadow

ZIP_PREFIX = "home/runner/work/Arz/Arz/"
DECISION_PATH = "tmp/arz-source-slot-decision.json"
MAX_ZIP_BYTES = 16_000_000
MAX_EXPANDED_BYTES = 128_000_000
MAX_DECISION_BYTES = 16000
NOMINAL_MINUTES = (23, 47)   # exact pinned existing workflow cron, UTC


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(xs):
        obj={}
        for k,v in xs:
            require(k not in obj, "duplicate JSON key")
            obj[k]=v
        return obj
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)


def git_sha(data):
    return hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()


def read_regular(path, max_size):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=max_size, "invalid archive file size/type")
    with path.open("rb") as f:
        data=f.read(max_size+1)
    require(0<len(data)<=max_size, "oversize file")
    return data


def materialize_archive(archive, expected_sha, pins, dest):
    """Match exact expected source/audit path set, size and Git blob ID.
    No general ZIP extraction: writes only individually validated flat JSONs
    to a private, newly created temporary directory chosen by our caller.
    """
    import io
    raw=read_regular(archive,MAX_ZIP_BYTES)
    require(shadow.HEX64.fullmatch(expected_sha) is not None and sha256(raw)==expected_sha,
            "ZIP sha256 mismatch")
    expected = {ZIP_PREFIX+p:e for p,e in pins.items()
                if p.startswith(restore.SOURCE) or p.startswith(restore.AUDIT)}
    require(bool(expected), "empty archived source/audit inventory")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        names=[x.filename for x in infos]
        require(len(names)==len(set(names)), "duplicate ZIP members")
        require(set(names)==set(expected)|{DECISION_PATH}, "archive path inventory mismatch")
        require(sum(x.file_size for x in infos)<=MAX_EXPANDED_BYTES, "expanded ZIP size budget exceeded")
        for info in infos:
            require(not info.is_dir() and not info.flag_bits&1, "unexpected ZIP dir or encryption")
            mode=(info.external_attr>>16)&0o170000
            require(mode in (0,0o100000), "nonregular ZIP member")
            if info.filename==DECISION_PATH:
                require(0<info.file_size<=MAX_DECISION_BYTES, "invalid preflight receipt size")
            else:
                require(info.file_size==expected[info.filename]["size"], "source/audit size mismatch")
        sources=Path(dest)/"forward";audits=Path(dest)/"audits"
        sources.mkdir();audits.mkdir()
        count=0
        for name,pin in sorted(expected.items()):
            data=z.read(name)
            require(len(data)==pin["size"] and git_sha(data)==pin["git_blob_sha1"], "source/audit Git blob mismatch")
            rel=name[len(ZIP_PREFIX):]
            prefix=restore.SOURCE if rel.startswith(restore.SOURCE) else restore.AUDIT
            filename=rel[len(prefix):]
            restore.filename_seen(filename)
            destdir=sources if prefix==restore.SOURCE else audits
            with (destdir/filename).open("xb") as f:
                f.write(data)
            count+=1
        decision_raw=z.read(DECISION_PATH)
    decision=strict_json(decision_raw)
    require(type(decision)is dict,"preflight receipt is not object")
    return {"sources":sources,"audits":audits,"archive_sha256":expected_sha,"source_audit_blob_count":count,
            "decision":decision,"decision_sha256":sha256(decision_raw),"archive_member_count":len(infos),"archive_bytes":len(raw)}


def utc_iso(unix):
    return datetime.fromtimestamp(unix,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def strict_receipt_clock(value):
    require(type(value)is str,"missing receipt clock")
    t=datetime.fromisoformat(value)
    require(t.utcoffset()==timezone.utc.utcoffset(None) and t.microsecond==0,
            "receipt clock not exact UTC seconds")
    return int(t.timestamp())


def next_nominal(asof, earliest_recheck):
    """Return next *nominal* UTC cron after both times, never a run guarantee."""
    require(type(asof)is int and type(earliest_recheck)is int,"invalid nominal start clocks")
    cutoff=max(asof,earliest_recheck)
    base=(cutoff//shadow.BAR)*shadow.BAR
    for bar in (base,base+shadow.BAR,base+2*shadow.BAR):
        for minute in NOMINAL_MINUTES:
            when=bar+60*minute
            if when>asof and when>=earliest_recheck:
                return {"nominal_run_utc":utc_iso(when),"nominal_target_close_utc":utc_iso(bar),
                        "nominal_not_guaranteed":True}
    raise AssertionError("nominal cron unavailable")


def audit(inventory_path,expected_commit,expected_inventory_sha,registration_path,archives,asof):
    require(type(asof)is int and asof<=int(time.time()),"future or noninteger asof")
    pins,ih=restore.inventory(inventory_path,expected_commit,expected_inventory_sha)
    # This specific comparator addresses closed, pre-registration archives.
    # An event-bearing inventory must be independently reviewed rather than
    # treated as empty by blindly recreating it from the historical ZIPs.
    require(not restore.pinned_names(pins,restore.EVENTS),"eventful cohort not supported by this archive replay")
    hashes=[s for _,s in archives]
    require(len(archives)==2 and len(set(hashes))==2,"two distinct downloaded archive digests required")
    reg_data=read_regular(registration_path,MAX_DECISION_BYTES)
    require(len(reg_data)==pins[restore.REG]["size"] and git_sha(reg_data)==pins[restore.REG]["git_blob_sha1"],
            "registration Git blob mismatch")
    with tempfile.TemporaryDirectory(prefix="arz-artifact-replay-") as tmp:
        tmp=Path(tmp);ledger=tmp/"ledger";ledger.mkdir();(ledger/"registration.json").write_bytes(reg_data)
        receipts=[]
        for i,(path,digest) in enumerate(archives):
            dest=tmp/f"archive-{i}";dest.mkdir()
            r=materialize_archive(path,digest,pins,dest)
            decision=r["decision"];ts=strict_receipt_clock(decision.get("actual_wall_clock_utc"))
            require(ts<=asof,"receipt clock after asof")
            replay=preflight.decide(r["sources"],ts)
            require(replay==decision,"canonical archived preflight replay mismatch")
            receipts.append({k:r[k] for k in ("archive_sha256","archive_bytes","archive_member_count",
                                                   "source_audit_blob_count","decision_sha256","decision")})
        require(len({x["decision"]["actual_wall_clock_utc"] for x in receipts})==2,"duplicate receipt clock")
        coverage=restore.audit(ledger,r["sources"],r["audits"],Path(inventory_path),expected_commit,ih,asof)
        now=preflight.decide(r["sources"],asof)
        require(now["financial_decision"]=="NO-GO" and now["live_trading"]=="DISABLED" and now["qualifying_paper_days"]==0,
                "unexpected financial state")
        earliest=now["source_health"]["earliest_same_source_recheck_unix"]
        nominal=next_nominal(asof,earliest) if earliest is not None else None
        return {"schema_version":1,"classification":"OFFLINE_EXISTING_GITHUB_ARTIFACT_REPLAY_NOT_SOURCE_RECOVERY_OR_PAPER",
                "asof_utc":utc_iso(asof),"prior_pinned_archive_commit":expected_commit,"inventory_sha256":ih,
                "artifact_count":len(receipts),"artifact_receipts":sorted(receipts,key=lambda x:x["decision"]["actual_wall_clock_utc"]),
                "verified_source_audit_blob_occurrences":sum(x["source_audit_blob_count"] for x in receipts),
                "all_original_preflight_receipts_replayed_exactly":True,
                "current_clock_canonical_preflight_offline":now,
                "current_target_lag_seconds":asof-now["target_bar_closed_at_unix"],
                "current_target_is_within_1h_diagnostic":asof-now["target_bar_closed_at_unix"]<=now["operational_lag_diagnostic_seconds"],
                "next_nominal_same_source_recheck_opportunity":nominal,
                "archive_reconciliation":coverage,
                "source_health_current_live_proven":False,"scheduler_future_execution_proven":False,
                "git_metadata_independently_authenticated_by_this_tool":False,
                "scope":"Two exact previously downloaded ZIPs against prior independent tree inventory; no live capture, no replacement source, no clock backfill. Caller must independently reconcile tree against current head.",
                "financial_decision":"NO-GO","live_trading":"DISABLED","real_capital_authorized_usd":0,
                "paper_qualified_days":0,"pnl_usdc":None,"market_provider_calls":0,"workflow_dispatches":0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inventory",type=Path,required=True);p.add_argument("--inventory-sha256",required=True)
    p.add_argument("--prior-commit",required=True);p.add_argument("--registration",type=Path,required=True)
    p.add_argument("--archive",nargs=2,action="append",metavar=("ZIP","SHA256"),required=True)
    p.add_argument("--asof-utc",required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    t=datetime.strptime(a.asof_utc,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    now=int(t.timestamp())
    require(utc_iso(now)==a.asof_utc,"noncanonical UTC")
    r=audit(a.inventory,a.prior_commit,a.inventory_sha256,a.registration,[(Path(x),y) for x,y in a.archive],now)
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({"verified_blob_occurrences":r["verified_source_audit_blob_occurrences"],
                      "current_offline_preflight":r["current_clock_canonical_preflight_offline"]["decision"],
                      "paper_qualified_days":0,"financial_decision":"NO-GO"},sort_keys=True))


if __name__=="__main__":main()
