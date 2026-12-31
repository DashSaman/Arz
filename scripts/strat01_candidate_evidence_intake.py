#!/usr/bin/env python3
"""Candidate-bound offline evidence intake. No authority, account, provider or order access.

Strict shape/hash, chronology and arithmetic validation are diagnostics only.
A self-authored artifact or receipt can NEVER establish an independent observation.
There is no positive-stage adapter, trust override, funding or execution interface.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import random
import re
import stat

MAIN = "65aaf999a35f261bee59bfc3570f8a8603e7e2c6"
TREE = "f086c81b48b54a395e5863224ab0c5ff69d467c7"
MAX_BYTES = 8_000_000
MAX_DAYS = 4000
ROOT = Path(__file__).resolve().parents[1]
# This is deliberately hardcoded and empty. No submitted receipt or CLI argument
# can nominate its own trust anchor. Source-specific reviewed adapters are absent.
INDEPENDENT_REVIEW_DIGESTS = frozenset()
BASELINE_PINS = {
    "control": ("research/control/STATE.json", 78402, "d1dc8bcfb33dc4cb67170c6f86043ba3d3c41156",
                "5e7980780467862295a2571490bcd120190560d3be30907a115ff53b99cc49aa"),
    "matrix": ("reports/strat01/2026-12-28-cross-venue-readiness/matrix.json", 20703, "6cb10dd15f1ba36250bf3013738bc5b180177000",
               "4abd81cc293f637cf4d28e2c37253ea1a141aa615fb94d687135a571efa1264a"),
    "elapsed": ("reports/strat01/2026-12-28-post108-health/elapsed-shadow-coverage.json", 1479, "42f7cdf6171cc4a072717bfa419b01d9756ef803",
                "08a3353dafa4f98e5d62d159ccff921f3c29628c92fc3d7ef8fe32b619880c5f"),
    "shock": ("reports/strat01/2026-12-28-primary-six-hour-shock/all_attempts.json", 190923, "bc940701abf77348a54158f26edbede2cfbe5d2e",
              "4df7b72b6d9e87f4004a1f7334191f9607a79dae4057f2d18659287df19b2f4f"),
    "weekly": ("reports/strat01/2026-12-28-primary-sixhour-weekly/summary.json", 88592, "fe40f02e72cf3cc702069917d0d7d83a2a84e0c9",
               "03e6f5ac7070e6875368fd15748cc4f0b626be58f5cf546c021b0957c04f65d0"),
    "registration": ("reports/strat01/2026-12-28-prospective-paper/registration_status.json", 779, "8916ca2f9d1caf202cbc47fe3cc8f85975a1ea85",
                     "bd73be3631c35e01b802dd2c0dc47b6a109a1f381c1e71f7bf5bb894451f63f2"),
}
# Scope is intentionally narrower than universal qualification. The prospective
# submission path only accepts same-venue single-position spot cohort evidence.
VENUES = {
    "BASE_DEX": ("USDC", {"WETH/USDC", "cbBTC/USDC"}),
    "TOOBIT_SPOT": ("USDT", {"BTC/USDT", "ETH/USDT"}),
}
ROLES = ("protocol", "runtime", "native_source", "oos_ledger", "paper_journal", "independent_review")
COSTS = ("trade_fee", "spread", "price_impact", "delay_slippage", "l1", "l2",
         "operator", "mev", "failed_attempt", "approval", "conversion", "transfer")
REPS, BLOCKS, SEED = 20_000, (7, 30), 20261228
ZERO, INITIAL, CAP, RESERVE = Decimal(0), Decimal(100), Decimal(25), Decimal(10)
DAY = timedelta(days=1)
ID = re.compile(r"[A-Za-z0-9_.:-]{1,96}")
HASH = re.compile(r"[0-9a-f]{64}")
NUMBER = re.compile(r"(?:0|[1-9][0-9]{0,9})(?:\.[0-9]{1,12})?")


class IntakeViolation(ValueError):
    pass


def req(ok, code):
    if not ok:
        raise IntakeViolation(code)


def obj(x, keys, code):
    req(type(x) is dict and set(x) == set(keys), code)
    return x


def ident(x, code):
    req(type(x) is str and ID.fullmatch(x) is not None, code)
    return x


def digest(x):
    req(type(x) is str and HASH.fullmatch(x) is not None, "INVALID_DIGEST")
    return x


def amount(x):
    # Decimal strings only; booleans, Infinity, negative, exponent, null and
    # ambiguous unit conversions cannot pass.
    req(type(x) is str and NUMBER.fullmatch(x) is not None, "UNKNOWN_OR_INVALID_AMOUNT")
    return Decimal(x)


def utc(x):
    req(type(x) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", x) is not None,
        "INVALID_CANONICAL_UTC")
    return datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def midnight(x):
    t = utc(x)
    req(t.hour == t.minute == t.second == 0, "NON_UTC_DAY_BOUNDARY")
    return t


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    req(type(raw) is bytes and len(raw) <= MAX_BYTES, "INVALID_JSON_BYTES")
    def pairs(xs):
        out = {}
        for k, v in xs:
            req(k not in out, "DUPLICATE_JSON_KEY")
            out[k] = v
        return out
    def reject(_):
        raise ValueError("NONFINITE_JSON")
    def finite(x):
        f = float(x)
        req(math.isfinite(f), "NONFINITE_JSON")
        return f
    x = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject, parse_float=finite)
    req(type(x) is dict, "JSON_OBJECT_REQUIRED")
    return x


def safe_read(root, rel):
    root = Path(root).resolve(strict=True)
    p = Path(rel)
    req(not p.is_absolute() and ".." not in p.parts, "PATH_ESCAPE")
    path = root
    for part in p.parts:
        path = path / part
        req(not path.is_symlink(), "SYMLINK_FORBIDDEN")
    req(path.resolve(strict=True).is_relative_to(root) and stat.S_ISREG(path.stat().st_mode), "NOT_LOCAL_REGULAR_FILE")
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    req(len(raw) <= MAX_BYTES, "ARTIFACT_TOO_LARGE")
    return raw


def deny(state, errors, **extra):
    return {"schema_version": 1, "classification": "OFFLINE_EVIDENCE_INTAKE_NOT_QUALIFICATION",
            "intake_state": state, "errors": errors, "financial_decision": "NO-GO",
            "capital_authorization": False, "real_capital_authorized_usd": 0, "live_trading": "DISABLED",
            "cost_status": "COST_UNVERIFIED", "independent_closed_cycles_verified": 0,
            "qualified_prospective_days": 0, "positive_stage_adapter_implemented": False,
            "profitability_proved": False, "independent_review_authenticated": False,
            "actual_execution_authenticated": False, **extra}


def baseline(root=ROOT):
    """Actual exact current-main retained reports, not a network-health claim."""
    docs, evidence, errors = {}, [], []
    for key, (path, size, git, expected) in BASELINE_PINS.items():
        try:
            raw = safe_read(root, path)
            req(len(raw) == size and sha(raw) == expected
                and hashlib.sha1(("blob " + str(size) + "\0").encode() + raw).hexdigest() == git,
                "BASELINE_HASH_MISMATCH")
            docs[key] = strict_json(raw)
            evidence.append({"path": path, "sha256": expected, "git_blob_sha1": git, "bytes": size})
        except (OSError, ValueError, UnicodeError, RecursionError, OverflowError):
            errors.append(key + ":MISSING_OR_INVALID_PIN")
    if errors:
        return deny("BASELINE_INSUFFICIENT_EVIDENCE", errors, reviewed_main=MAIN, reviewed_tree=TREE,
                    pinned_artifacts=evidence, retained_status=None)
    try:
        s = docs["control"]; m = docs["matrix"]; e = docs["elapsed"]
        w = docs["weekly"]; h = docs["shock"]; r = docs["registration"]
        req(s["safety"]["financial_decision"] == "NO-GO" and s["safety"]["live_trading"] == "DISABLED"
            and s["safety"]["initial_real_capital_authorized_usd"] == 0
            and s["performance"]["prospective_paper_calendar_days"] == 0, "CONTROL_MISMATCH")
        req(m["financial_decision"] == "NO-GO" and m["capital_authorization"] is False
            and m["positive_stage_adapter_implemented"] is False
            and m["saved_intraday_diagnostics"]["counts"]["all_numeric_diagnostic_pass"] == 0,
            "MATRIX_SCOPE_MISMATCH")
        req(e["source_only"] is True and e["paper_qualified_days"] == r["paper_qualified_days"] == 0
            and e["actual_fills"] == r["actual_fills"] == 0 and e["pnl_usdc"] is r["pnl_usdc"] is None
            and e["registration_sha256"] == r["registration_sha256"], "SHADOW_SCOPE_MISMATCH")
        req(w["candidate_individual_all_numeric_pass_count"] == 0 and w["profitability_proved"] is False
            and w["verified_execution_costs"] is False and h["summary"]["all_numeric_gate_passes"] == 0,
            "SUPPLEMENTAL_SCOPE_MISMATCH")
        req(h["financial_decision"] == e["financial_decision"] == "NO-GO"
            and h["qualified_prospective_days"] == w["qualified_prospective_days"] == 0, "SUPPLEMENTAL_SCOPE_MISMATCH")
        retained = {"canonical_qualified_candidates": s["performance"]["qualified_H1_H2_H3_H4"],
                    "historical_matrix_intraday": m["saved_intraday_diagnostics"]["counts"],
                    "supplemental_weekly_candidates": w["candidate_rows"],
                    "supplemental_weekly_positive": w["candidate_positive"],
                    "supplemental_weekly_negative": w["candidate_negative"],
                    "supplemental_weekly_numeric_passes": w["candidate_individual_all_numeric_pass_count"],
                    "supplemental_shock": h["summary"],
                    "shadow_asof_utc": e["asof_utc"], "elapsed_source_slots": e["elapsed_registered_closes"],
                    "unobserved_source_slots": e["unobserved_elapsed_slots"], "actual_pnl_usdc": None,
                    "actual_qualified_days": e["paper_qualified_days"], "toobit_eligibility_verified": False}
    except (ValueError, KeyError, TypeError):
        return deny("BASELINE_INSUFFICIENT_EVIDENCE", ["BASELINE_SEMANTIC_MISMATCH"], reviewed_main=MAIN,
                    reviewed_tree=TREE, pinned_artifacts=evidence, retained_status=None)
    return deny("PINNED_MAIN_NEGATIVE_BASELINE", [], reviewed_main=MAIN, reviewed_tree=TREE,
                pinned_artifacts=evidence, retained_status=retained, current_live_source_health_proven=False)


def candidate(c):
    obj(c, ("id","family","venue","market","quote_unit"), "INVALID_CANDIDATE_SCHEMA")
    ident(c["id"], "INVALID_CANDIDATE_ID")
    req(c["family"] in ("H1","H2","H3","H4"), "UNSUPPORTED_RESEARCH_FAMILY")
    req(c["venue"] in VENUES, "UNSUPPORTED_OR_PROXY_VENUE")
    unit, markets = VENUES[c["venue"]]
    req(c["quote_unit"] == unit and c["market"] in markets, "MARKET_OR_UNIT_MISMATCH")
    return c


def load_bundle(root):
    b = strict_json(safe_read(root, "manifest.json"))
    obj(b, ("schema_version","candidate","artifacts"), "INVALID_MANIFEST_SCHEMA")
    req(type(b["schema_version"]) is int and b["schema_version"] == 1, "UNSUPPORTED_SCHEMA")
    c = candidate(b["candidate"])
    obj(b["artifacts"], ROLES, "MISSING_ARTIFACT_ROLE")
    payloads, hashes = {}, {}
    for role in ROLES:
        ref = obj(b["artifacts"][role], ("file","sha256"), "INVALID_ARTIFACT_REFERENCE")
        # No arbitrary paths, filesystem access outside the chosen bundle, or
        # reused artifact filenames. Data returned only as aggregate diagnostics.
        req(ref["file"] == role + ".json", "ARTIFACT_ROLE_FILENAME_MISMATCH")
        raw = safe_read(root, "artifacts/" + ref["file"])
        req(sha(raw) == digest(ref["sha256"]), "ARTIFACT_HASH_MISMATCH")
        a = obj(strict_json(raw), ("role","candidate","payload"), "INVALID_ARTIFACT_SCHEMA")
        req(a["role"] == role and a["candidate"] == c, "CANDIDATE_OR_VENUE_MISMATCH")
        req(type(a["payload"]) is dict, "INVALID_ARTIFACT_PAYLOAD")
        payloads[role] = a["payload"]
        hashes[role] = sha(raw)
    req(len(set(hashes.values())) == len(ROLES), "REUSED_ARTIFACT")
    return c, payloads, hashes


def bindings(p, h, roles):
    for role in roles:
        req(p[role + "_sha256"] == h[role], "UNBOUND_ARTIFACT:" + role)


def cost_components(d):
    obj(d, COSTS, "MISSING_OR_EXTRA_COST_COMPONENT")
    total = ZERO
    for name in COSTS:
        item = obj(d[name], ("state","amount","provenance_sha256"), "INVALID_COST_COMPONENT")
        req(item["state"] in ("MEASURED","NOT_APPLICABLE_VERIFIED"), "UNKNOWN_OR_ASSUMED_COST")
        v = amount(item["amount"])
        digest(item["provenance_sha256"])
        req(item["state"] != "NOT_APPLICABLE_VERIFIED" or v == 0, "NONZERO_NOT_APPLICABLE")
        total += v
    return total


def source_quotes(p, h, c):
    obj(p, ("protocol_sha256","runtime_sha256","source_scope","permission_sha256","clock_sha256","records"),
        "INVALID_SOURCE_SCHEMA")
    bindings(p,h,("protocol","runtime"))
    req(p["source_scope"] == "NATIVE_SAME_VENUE_OBSERVATION", "PROXY_OR_SYNTHETIC_SOURCE_FORBIDDEN")
    digest(p["permission_sha256"]); digest(p["clock_sha256"])
    req(type(p["records"]) is list and len(p["records"]) <= 20000, "INVALID_SOURCE_RECORDS")
    out = {}
    quote_digests = set()
    for row in p["records"]:
        obj(row, ("id","phase","cycle_id","side","signal_utc","observed_utc","notional","quantity",
                  "source_sha256","costs"), "INVALID_QUOTE_RECORD")
        q = ident(row["id"], "INVALID_QUOTE_ID")
        req(q not in out and row["phase"] in ("OOS","PAPER") and row["side"] in ("BUY","SELL"), "DUPLICATE_OR_INVALID_QUOTE")
        ident(row["cycle_id"], "INVALID_CYCLE_ID")
        signal, observation = utc(row["signal_utc"]), utc(row["observed_utc"])
        req(observation == signal + timedelta(seconds=60), "NOT_CAUSAL_EXACT_SIGNAL_PLUS_60")
        n, quantity = amount(row["notional"]), amount(row["quantity"])
        req(n > 0 and quantity > 0, "NONPOSITIVE_QUOTE")
        source_digest = digest(row["source_sha256"])
        req(source_digest not in quote_digests, "REUSED_SOURCE_QUOTE_PROOF")
        quote_digests.add(source_digest)
        out[q] = (row, signal, observation, n, quantity, cost_components(row["costs"]))
    return out


def bootstrap(logs, comparisons, block, *, reps=REPS):
    if len(logs) < 4*block:
        return None
    n = len(logs)
    q, rem = divmod(n, block)
    wrapped = logs + logs[:block-1]
    chunks = [sum(wrapped[i:i+block]) for i in range(n)]
    tails = [sum(wrapped[i:i+rem]) for i in range(n)] if rem else []
    rng = random.Random(SEED)
    values = [sum(rng.choices(chunks,k=q)) + (rng.choice(tails) if rem else 0.) for _ in range(reps)]
    values.sort()
    # Bonferroni across the preregistered family; finite sample order statistic
    # is rounded down conservatively. Diagnostics, not a valid trading guarantee.
    idx = math.floor((.05/comparisons)*(reps+1))-1
    if idx < 0:
        return None
    return math.expm1(values[idx]/n)


def ledger(p,h,quotes,phase,start,end,minimum_cycles,comparisons,used,cycle_ids,seen_receipts):
    roles=("protocol","runtime","native_source")
    extra = ("paper_registration",) if phase=="PAPER" else ()
    obj(p, tuple(r+"_sha256" for r in roles)+("phase","start_utc","end_utc","cycles","days")+extra, "INVALID_LEDGER_SCHEMA")
    bindings(p,h,roles)
    req(p["phase"] == phase and midnight(p["start_utc"]) == start and midnight(p["end_utc"]) == end,
        "LEDGER_WINDOW_OR_PHASE_MISMATCH")
    n=(end-start).days
    req(0<n<=MAX_DAYS and type(p["days"]) is list and len(p["days"]) == n
        and type(p["cycles"]) is list and len(p["cycles"]) <= 10000, "MISSING_OR_INVALID_LEDGER_DAYS")
    cycles=[]
    prev_end=start
    cash=[INITIAL, INITIAL]
    for cycle in p["cycles"]:
        obj(cycle, ("id","buy_quote_id","sell_quote_id"), "INVALID_CYCLE_SCHEMA")
        cid=ident(cycle["id"],"INVALID_CYCLE_ID")
        req(cid not in cycle_ids, "DUPLICATE_CYCLE")
        cycle_ids.add(cid)
        buy,sell=(ident(cycle[k], "INVALID_QUOTE_REFERENCE") for k in ("buy_quote_id","sell_quote_id"))
        req(buy!=sell and buy not in used and sell not in used and buy in quotes and sell in quotes, "REUSED_OR_MISSING_QUOTE")
        b,bs,bt,bn,bq,bc=quotes[buy]; s,ss,st,sn,sq,sc=quotes[sell]
        req(b["phase"] == s["phase"] == phase and b["cycle_id"] == s["cycle_id"] == cid
            and b["side"]=="BUY" and s["side"]=="SELL" and bq==sq,
            "CYCLE_QUOTE_IDENTITY_OR_QUANTITY_MISMATCH")
        req(start<=bs and prev_end<=bs<bt<=ss<st<end, "CYCLE_OVERLAP_OR_OUT_OF_WINDOW")
        req(bn>0 and sn>0, "NONPOSITIVE_CYCLE")
        net=[]
        held_cash=[]
        for i,k in enumerate((1,2)):
            debit=bn+bc*k
            proceeds=sn-sc*k
            req(debit<=CAP and cash[i]-debit>=RESERVE and proceeds>0, "ACCOUNT_CAP_RESERVE_OR_PROCEEDS")
            held_cash.append(cash[i]-debit)
            pnl=proceeds-debit
            cash[i]+=pnl
            net.append(pnl)
        cycles.append((bt,st,net,held_cash,bq))
        prev_end=st
        used.update((buy,sell))
    prior=[INITIAL,INITIAL]; peak=[INITIAL,INITIAL]; dd=[ZERO,ZERO]; logs=[[],[]]
    # One chronological pass. An exit at midnight belongs to the new day:
    # the preceding close must still account for the open inventory.
    settled=[INITIAL,INITIAL]
    cursor=held_days=idle_days=0
    for i,d in enumerate(p["days"]):
        day=start+i*DAY
        close=day+DAY
        exits=[]
        while cursor<len(cycles) and cycles[cursor][1]<close:
            for j in (0,1):
                settled[j]+=cycles[cursor][2][j]
            exits.append(tuple(settled))
            cursor+=1
        held=cursor<len(cycles) and cycles[cursor][0]<close
        idle=not held and not exits
        held_days+=int(held)
        idle_days+=int(idle)
        req(type(d) is dict and ("inventory_mark" in d)==held, "MISSING_OR_UNEXPECTED_INVENTORY_MARK")
        keys=("day_utc","first_seen_utc","source_receipt_sha256","base","stress")
        obj(d, keys+(("inventory_mark",) if held else ()), "INVALID_DAILY_MARK_SCHEMA")
        req(midnight(d["day_utc"])==day, "GAP_OR_DUPLICATED_CALENDAR_DAY")
        observed=utc(d["first_seen_utc"])
        # The clock is alleged until independently authenticated. A retroactive
        # journal with today's timestamp cannot pass chronology for old days.
        req(day+DAY<=observed<=day+DAY+timedelta(hours=1), "LATE_OR_BACKDATED_DAILY_RECEIPT")
        ds=digest(d["source_receipt_sha256"])
        req(ds not in seen_receipts, "REUSED_DAILY_RECEIPT")
        seen_receipts.add(ds)
        if held:
            item=obj(d["inventory_mark"], ("observed_utc","price_quote_per_base","source_sha256"),
                     "INVALID_INVENTORY_MARK")
            req(utc(item["observed_utc"])==close, "INVALID_INVENTORY_MARK_CLOCK")
            proof=digest(item["source_sha256"])
            req(proof not in seen_receipts, "REUSED_INVENTORY_RECEIPT")
            seen_receipts.add(proof)
            price=amount(item["price_quote_per_base"])
            req(price>0,"INVALID_INVENTORY_PRICE")
            _,_,_,held_cash,quantity=cycles[cursor]
        for j,k in enumerate(("base","stress")):
            mark=obj(d[k], ("low","high","close"), "INVALID_WHOLE_ACCOUNT_MARK")
            lo,hi,cl=(amount(mark[a]) for a in ("low","high","close"))
            req(lo>0 and lo<=min(prior[j],cl)<=max(prior[j],cl)<=hi, "INVALID_ACCOUNT_MARK_ENVELOPE")
            peak[j]=max(peak[j],hi)
            dd[j]=max(dd[j],1-lo/peak[j])
            if held:
                # Both stresses share one observed asset price. Exit costs
                # are posted on sale only. Receipt bytes do not establish trust.
                with localcontext() as ctx:
                    ctx.prec=60
                    req(cl==held_cash[j]+quantity*price, "INVENTORY_MARK_RECONCILIATION")
            else:
                req(cl==settled[j], "FLAT_ACCOUNT_MARK_RECONCILIATION")
            req(not idle or lo==hi==cl, "UNEXPLAINED_FLAT_DAY_RANGE")
            req(all(lo<=cash_at_exit[j]<=hi for cash_at_exit in exits), "REALIZED_EQUITY_OUTSIDE_DAILY_ENVELOPE")
            logs[j].append(math.log(float(cl/prior[j])))
            prior[j]=cl
    req(prior==cash, "TERMINAL_CASH_RECONCILIATION")
    out={}
    for i,k in enumerate(("base","stress")):
        pnl=[cycle[2][i] for cycle in cycles]
        gain=sum((x for x in pnl if x>0),ZERO)
        loss=-sum((x for x in pnl if x<0),ZERO)
        pf=gain/loss if loss>0 else None  # Zero losses is not infinite PF proof.
        geo=math.expm1(sum(logs[i])/n)
        bounds={str(b):bootstrap(logs[i],comparisons,b) for b in BLOCKS}
        passed=(len(cycles)>=minimum_cycles and pf is not None and pf>=Decimal("1.5")
                and dd[i]<=Decimal(".10") and geo>0 and all(v is not None and v>0 for v in bounds.values()))
        out[k]={"unique_structural_cycles":len(cycles),"ending_marked_equity":str(prior[i]),
                "marked_inventory_days":held_days,"flat_inactive_days":idle_days,
                "net_geometric_daily":geo,"closed_cycle_profit_factor":None if pf is None else str(pf),
                "conservative_possible_drawdown":str(dd[i]),"corrected_lower_bounds":bounds,
                "numeric_diagnostics_pass":passed}
    return out



def referenced_bytes(root,p,h):
    """Check all submitted proof bytes without granting trust to any local digest.

    The exact bytes of source, runtime, clock, registration, cost and review
    receipts must be locally available; a string assertion alone is insufficient.
    Content-addressed paths are fixed and bytes never emitted in the report.
    """
    refs=set()
    def visit(x):
        if type(x) is dict:
            for k,v in x.items():
                if k.endswith("_sha256"):
                    d=digest(v)
                    if k not in tuple(r+"_sha256" for r in ROLES):
                        refs.add(d)
                else:
                    visit(v)
        elif type(x) is list:
            for v in x:
                visit(v)
    visit(p)
    req(len(refs)<=30000, "TOO_MANY_PROVENANCE_REFERENCES")
    total=0
    for d in sorted(refs):
        try:
            raw=safe_read(root,"evidence/"+d+".blob")
        except OSError as exc:
            raise IntakeViolation("PROVENANCE_RECEIPT_BYTES_MISSING") from exc
        total+=len(raw)
        req(total<=64_000_000, "PROVENANCE_BYTES_BUDGET")
        req(sha(raw)==d, "PROVENANCE_RECEIPT_HASH_MISMATCH")
    return len(refs)


def validate(root):
    c,p,h=load_bundle(root)
    protocol=obj(p["protocol"], ("registered_utc","oos_start","oos_end","paper_registered_utc","paper_start","paper_end",
                "initial_equity","stress_factor","block_days","bootstrap_reps","comparison_denominator",
                "planned_candidate_count","planned_windows","registration_receipt_sha256"), "INVALID_PROTOCOL_SCHEMA")
    registration,start,end=utc(protocol["registered_utc"]),midnight(protocol["oos_start"]),midnight(protocol["oos_end"])
    paper_reg,paper_start,paper_end=utc(protocol["paper_registered_utc"]),midnight(protocol["paper_start"]),midnight(protocol["paper_end"])
    req(registration<start<end<=paper_reg<paper_start<paper_end, "OOS_OR_PROSPECTIVE_CHRONOLOGY")
    # Explicit reference to externally time-bound pre-registration. Not proof.
    digest(protocol["registration_receipt_sha256"])
    req(protocol["initial_equity"]=="100" and type(protocol["stress_factor"]) is int and protocol["stress_factor"]==2
        and protocol["block_days"]==list(BLOCKS) and protocol["bootstrap_reps"]==REPS, "UNSUPPORTED_OR_WEAKENED_PROTOCOL")
    comparisons=protocol["comparison_denominator"]
    # Two cost scenarios and two block lengths per candidate/window and phase.
    req(all(type(protocol[k]) is int and 1<=protocol[k]<=1000 for k in ("planned_candidate_count","planned_windows"))
        and type(comparisons) is int and comparisons>=8*protocol["planned_candidate_count"]*protocol["planned_windows"]
        and comparisons<=10000, "UNJUSTIFIED_MULTIPLICITY")
    min_days=180 if c["family"]=="H4" else 90
    min_cycles=200 if c["family"]=="H3" else 100
    req((paper_end-paper_start).days>=min_days, "INSUFFICIENT_ELAPSED_PAPER_DAYS")
    runtime=obj(p["runtime"], ("protocol_sha256","code_sha256","config_sha256","review_receipt_sha256"), "INVALID_RUNTIME_SCHEMA")
    bindings(runtime,h,("protocol",))
    for k in ("code_sha256","config_sha256","review_receipt_sha256"):
        digest(runtime[k])
    quotes=source_quotes(p["native_source"],h,c)
    used,ids=set(),set()
    seen_receipts={q[0]["source_sha256"] for q in quotes.values()}
    oos=ledger(p["oos_ledger"],h,quotes,"OOS",start,end,min_cycles,comparisons,used,ids,seen_receipts)
    preg=obj(p["paper_journal"]["paper_registration"], ("registered_utc","historical_reviewed_utc","oos_ledger_sha256",
             "historical_review_receipt_sha256","paper_registration_receipt_sha256"), "INVALID_PAPER_REGISTRATION")
    bindings(preg,h,("oos_ledger",))
    last_seen=utc(p["oos_ledger"]["days"][-1]["first_seen_utc"])
    req(utc(preg["registered_utc"])==paper_reg and last_seen<=utc(preg["historical_reviewed_utc"])<=paper_reg,
        "PAPER_PREREQUISITE_REVIEW_CHRONOLOGY")
    digest(preg["historical_review_receipt_sha256"]); digest(preg["paper_registration_receipt_sha256"])
    paper=ledger(p["paper_journal"],h,quotes,"PAPER",paper_start,paper_end,min_cycles,comparisons,used,ids,seen_receipts)
    req(used==set(quotes), "UNALLOCATED_SOURCE_QUOTE_OR_FAILED_ATTEMPT")
    review_roles=ROLES[:-1]
    review=obj(p["independent_review"], tuple(r+"_sha256" for r in review_roles)+
               ("reviewer_id","reviewed_utc","review_receipt_sha256","source_clock_receipt_sha256","operational_receipt_sha256"),
               "INVALID_REVIEW_SCHEMA")
    bindings(review,h,review_roles)
    ident(review["reviewer_id"],"INVALID_REVIEWER")
    req(utc(review["reviewed_utc"])>=max(paper_end,utc(p["paper_journal"]["days"][-1]["first_seen_utc"])),
        "REVIEW_PRECEDES_EVIDENCE")
    for k in ("review_receipt_sha256","source_clock_receipt_sha256","operational_receipt_sha256"):
        digest(review[k])
    # Crucial: local shape/hash coherence is not independent source authenticity,
    # selection provenance, real calendar occurrence, fills or review. Never
    # treat submitted hashes/identities/claimed clocks as trust anchors.
    req(not INDEPENDENT_REVIEW_DIGESTS, "AUTHENTICATION_ADAPTER_NOT_IMPLEMENTED")
    verified_refs = referenced_bytes(root,p,h)
    return deny("STRUCTURE_RECONCILED_BUT_INDEPENDENT_AUTHENTICATION_MISSING",
                ["UNTRUSTED_SOURCE_CLOCK_REGISTRATION_REVIEW_AND_EXECUTION",
                 "RAW_PRICE_AND_FULL_LEDGER_REPLAY_NOT_AUTHENTICATED",
                 "POSITIVE_STAGE_ADAPTER_UNIMPLEMENTED"],
                candidate={k:c[k] for k in ("id","family","venue","market","quote_unit")}, artifact_hashes=h,
                local_provenance_receipt_bytes_verified=verified_refs,
                historical_numeric_conjunction=all(row["numeric_diagnostics_pass"] for row in oos.values()),
                structural_oos_days=(end-start).days, structural_paper_days=(paper_end-paper_start).days,
                **{"oos_diagnostics":oos,"paper_diagnostics":paper})


def intake(root):
    try:
        return validate(root)
    except IntakeViolation as exc:
        return deny("REJECTED_MALFORMED_OR_UNSUPPORTED_EVIDENCE", [str(exc)],
                    oos_diagnostics=None,paper_diagnostics=None)
    except (ValueError, OSError, TypeError, KeyError, UnicodeError, RecursionError, OverflowError, ArithmeticError):
        # Do not expose attacker-controlled exception excerpts or paths.
        return deny("REJECTED_MALFORMED_OR_UNSUPPORTED_EVIDENCE", ["INTAKE_VALIDATION_FAILED"],
                    oos_diagnostics=None,paper_diagnostics=None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--baseline-root",type=Path)
    group.add_argument("--bundle-root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    out=baseline(args.baseline_root) if args.baseline_root else intake(args.bundle_root)
    # Exclusive: never overwrite prior evidence/receipt.
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(out,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
    return 0 if out["intake_state"]=="PINNED_MAIN_NEGATIVE_BASELINE" else 2


if __name__=="__main__":
    raise SystemExit(main())
