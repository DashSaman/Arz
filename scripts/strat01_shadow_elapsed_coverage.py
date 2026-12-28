#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only actual-clock coverage for the registered source-only shadow.

The original verified event-chain summary counts holes preceding or between
appended events. This separate diagnostic includes the never-observed leading
and trailing slots, even when the ledger has no events at all. It cannot grant
paper eligibility and does not change the pinned shadow runtime or any source.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

from scripts import strat01_prospective_shadow_ledger as shadow
from scripts.strat01_investment_readiness import SOURCE_LAG_DIAGNOSTIC_SEC


def _elapsed(first_close: int, cutoff: int) -> int:
    """Number of registered-grid closes no later than cutoff (inclusive)."""
    return max(0, (cutoff - first_close) // shadow.BAR + 1)


def audit(root: Path, source_dir: Path, audit_dir: Path, now_unix: int) -> dict:
    """Verify the existing ledger, then count its coverage through the actual clock.

    This is a read of one stable archived snapshot, not an independent proof of
    provider publication or continuous runtime. Slots within the original
    one-hour timeliness diagnostic remain unresolved, not observed. All
    account-performance and execution fields remain explicitly unavailable.
    """
    now=shadow.now_clock(now_unix)
    root=Path(root)
    if (root/".shadow.lock").exists() or (root/".shadow.lock").is_symlink():
        raise ValueError("unreviewed or in-progress append")
    reg,rh,events=shadow.replay(root,source_dir,audit_dir)
    if (root/".shadow.lock").exists() or (root/".shadow.lock").is_symlink():
        raise ValueError("shadow state changed during read")
    if now < reg["registered_at_unix"]:
        raise ValueError("registration is after the audit clock")
    first=reg["first_eligible_close_unix"]
    elapsed=_elapsed(first,now)
    matured=_elapsed(first,now-SOURCE_LAG_DIAGNOSTIC_SEC)
    closes=[]
    prior=first-shadow.BAR
    for e in events:
        close=e["bar_close"]
        if (type(close) is not int or (close-first)%shadow.BAR or close<first
                or close<=prior or close>now or e["first_seen_unix"]>now
                or e["appended_unix"]>now):
            raise ValueError("future, unaligned, repeated or pre-registration shadow event")
        closes.append(close)
        prior=close
    known=len(closes)
    if known>elapsed:
        raise ValueError("too many diagnostic slots")
    complete=sum(e["complete_pair"] for e in events)
    timely=sum(e["timely_pair"] for e in events)
    if not 0<=timely<=complete<=known:
        raise ValueError("inconsistent source completeness")
    mature_events=[e for e in events if e["bar_close"]<=now-SOURCE_LAG_DIAGNOSTIC_SEC]
    mature_known=len(mature_events)
    mature_timely=sum(e["timely_pair"] for e in mature_events)
    if mature_known>matured or matured>elapsed:
        raise ValueError("inconsistent elapsed coverage")
    # Partition gaps exactly once. With no events, all elapsed slots form one
    # leading/no-observation interval; do not double-count them as trailing.
    if closes:
        missing_before=(closes[0]-first)//shadow.BAR
        missing_between=sum((b-a)//shadow.BAR-1 for a,b in zip(closes,closes[1:]))
        missing_after=elapsed-_elapsed(first,closes[-1])
    else:
        missing_before,missing_between,missing_after=elapsed,0,0
    missing=elapsed-known
    if missing!=missing_before+missing_between+missing_after:
        raise ValueError("gap partition inconsistency")
    return {"schema_version":1,
            "classification":"ELAPSED_SOURCE_ONLY_SHADOW_COVERAGE_NOT_PAPER_OR_MARKET_OBSERVATION",
            "asof_utc":shadow.iso(now),"registration_sha256":rh,
            "registered_at_utc":reg["registered_at_utc"],
            "first_eligible_close_utc":reg["first_eligible_close_utc"],
            "lag_grace_seconds":SOURCE_LAG_DIAGNOSTIC_SEC,
            "last_elapsed_close_utc":shadow.iso(first+(elapsed-1)*shadow.BAR) if elapsed else None,
            "last_grace_elapsed_close_utc":shadow.iso(first+(matured-1)*shadow.BAR) if matured else None,
            "elapsed_registered_closes":elapsed,"committed_diagnostic_slots":known,
            "complete_pair_slots":complete,"timely_pair_slots":timely,
            "unobserved_elapsed_slots":missing,
            "unobserved_before_first_event_or_empty_ledger":missing_before,
            "unobserved_between_events":missing_between,
            "unobserved_after_last_event":missing_after,
            "grace_elapsed_registered_closes":matured,
            "grace_elapsed_committed_diagnostic_slots":mature_known,
            "grace_elapsed_unobserved_slots":matured-mature_known,
            "grace_elapsed_without_timely_pair_slots":matured-mature_timely,
            "within_grace_unobserved_slots":missing-(matured-mature_known),
            "chain_tip_sha256":events[-1]["event_sha256"] if events else None,
            "source_only":True,"qualified_account_performance":None,
            "provider_publication_independently_verified":False,
            "scope_limit":"Counts only the verified cohort journal, not provider uptime, network calls or qualified fills.",
            **shadow.SAFETY}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--source-dir",type=Path,required=True)
    p.add_argument("--audit-dir",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    r=audit(a.root,a.source_dir,a.audit_dir,int(time.time()))
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(r,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
    print(json.dumps({"elapsed":r["elapsed_registered_closes"],
                      "unobserved":r["unobserved_elapsed_slots"],
                      "grace_elapsed_unobserved":r["grace_elapsed_unobserved_slots"],
                      "financial_decision":"NO-GO"},sort_keys=True))


if __name__=="__main__":
    main()
