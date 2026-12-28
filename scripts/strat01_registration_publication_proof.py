#!/usr/bin/env python3
"""Replay reviewed GitHub source-only registration publication evidence. No network or authorization."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

REVIEWED_RECEIPT_SHA256 = "4b828017b503865cd2d4a5df52968121c090837ac3fda82e4de83aa8519301b5"
REVIEWED_MAIN = "568ec15c61d77c38a5850591876e6036bd9a869e"
REPOSITORY = "DashSaman/Arz"
RECEIPT = "reports/strat01/2026-12-29-publication-proof/github-publication-receipt.json"
REGISTRATION = "reports/strat01/prospective-shadow-source-only-v1/registration.json"
RUNTIME = (
    "scripts/strat01_prospective_shadow_ledger.py",
    "scripts/strat01_investment_readiness.py",
    "scripts/strat01_base_identity_forward.py",
)
WORKFLOW = ".github/workflows/strat01-base-forward.yml"
PROTECTED = (REGISTRATION, *RUNTIME, WORKFLOW)
REGISTRATION_KIND = "ARZ_DIAGNOSTIC_SHADOW_REGISTRATION_V1"
PROTOCOL = "ARZ-PROSPECTIVE-SOURCE-ONLY-NO-FILL-20261228-V1"
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
UTC_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
LOG_TIME = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{1,9}Z) (.*)\Z")
MAX_RECEIPT = 128_000
MAX_FILE = 2_000_000


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def strict_json(data):
    def pairs(xs):
        result = {}
        for k, v in xs:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result

    def reject(_):
        raise ValueError("nonfinite JSON")
    result = json.loads(data, object_pairs_hook=pairs, parse_constant=reject)
    need(type(result) is dict, "JSON object required")
    return result


def utc(value):
    need(type(value) is str and UTC_TEXT.fullmatch(value), "strict UTC timestamp required")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def safe_read(root, rel, cap):
    root = Path(root)
    need(root.is_dir() and not root.is_symlink(), "unsafe repository root")
    current = root
    for part in Path(rel).parts:
        need(part not in ("", ".", "..", "/"), "invalid fixed relative path")
        current /= part
        need(not current.is_symlink(), "symlink refused")
    need(current.is_file() and 0 < current.stat().st_size <= cap, "unsafe or missing file")
    with current.open("rb") as f:
        data = f.read(cap + 1)
    need(0 < len(data) <= cap, "input size exceeds cap")
    return data


def oid(value):
    return type(value) is str and SHA40.fullmatch(value) is not None


def valid_positive_int(n):
    return type(n) is int and n > 0


def _check_registration(packet, data):
    need(type(packet.get("registration_byte_size")) is int
         and packet["registration_byte_size"] == len(data), "registration size mismatch")
    need(packet.get("registration_git_blob_sha1") == git_blob(data)
         and packet.get("registration_sha256") == sha256(data), "registration bytes mismatch")
    r = strict_json(data)
    local = utc(r["registered_at_utc"])
    target = utc(r["first_eligible_close_utc"])
    need(type(r["registered_at_unix"]) is int and r["registered_at_unix"] == int(local.timestamp())
         and type(r["first_eligible_close_unix"]) is int and r["first_eligible_close_unix"] == int(target.timestamp())
         and r["first_eligible_close_unix"] == (r["registered_at_unix"] // 14400 + 1) * 14400,
         "registration clock/target mismatch")
    need(r["kind"] == REGISTRATION_KIND and r["protocol"] == PROTOCOL
         and r["classification"] == "LOCAL_CLOCK_REGISTRATION_PENDING_INDEPENDENT_PUBLICATION_ATTESTATION"
         and r["source_only"] is True and r["allow_fill_or_qualification"] is False
         and r["financial_decision"] == "NO-GO" and r["live_trading"] == "DISABLED"
         and r["pnl_usdc"] is None and r["execution_costs_verified"] is False
         and all(type(r[k]) is int and r[k] == 0 for k in (
             "actual_fills", "hypothetical_fills", "paper_qualified_days", "real_capital_authorized_usd")),
         "registration safety or protocol changed")
    need(type(r["runtime_sha256"]) is str and SHA64.fullmatch(r["runtime_sha256"]),
         "invalid runtime digest")
    return r, local, target


def _check_prs(packet, r, local, target):
    prs = packet["pr_metadata"]
    need(type(prs) is list and len(prs) == 4, "incomplete PR chain")
    assembled = utc(packet["assembled_at_utc"])
    expected = r["reviewed_baseline_main"]
    refs = []
    prior = local
    for number, p in zip(range(107, 111), prs):
        need(type(p["number"]) is int and p["number"] == number and p["state"] == "closed"
             and p["merged"] is True and p["base"] == "main" and p["head_repo_full_name"] == REPOSITORY
             and p["url"] == f"https://github.com/{REPOSITORY}/pull/{number}"
             and p["base_sha"] == expected
             and all(oid(p[k]) for k in ("base_sha", "head_sha", "merge_commit_sha"))
             and valid_positive_int(p["changed_files"]), "invalid PR chain identity")
        created = utc(p["created_at"])
        merged = utc(p["merged_at"])
        need(prior <= created <= merged <= assembled, "invalid server-reported PR chronology")
        if number == 107:
            need(merged < target, "publication was not before first eligible close")
        expected = p["merge_commit_sha"]
        prior = merged
        refs.extend([p["head_sha"], p["merge_commit_sha"]])
    need(len(set(refs)) == 8 and expected == packet["reviewed_main"], "invalid final ancestry")
    return prs, refs


def _check_comparisons(packet, prs, data):
    first = prs[0]
    lookup = packet["pre_registration_content_lookup"]
    need(lookup == {"ref": first["base_sha"], "path": REGISTRATION,
                    "error_code": "NOT_FOUND", "status": "404"}, "missing base lookup evidence")
    added = packet["first_pr_added_registration"]
    line_count = len(data.decode("utf-8").splitlines())
    need(added == {"filename": REGISTRATION, "status": "added", "additions": line_count,
                   "deletions": 0, "changes": line_count, "previous_filename": None},
         "registration addition not verified")
    patch = packet["first_pr_registration_patch"]
    need(patch["filename"] == REGISTRATION and patch["patch"].splitlines() ==
         [f"@@ -0,0 +1,{line_count} @@"] + ["+" + s for s in data.decode("utf-8").splitlines()],
         "PR patch differs from exact registration")
    need(packet["first_pr_changed_paths_count"] == first["changed_files"]
         and packet["first_pr_changed_paths_includes_registration"] is True, "PR changed path evidence absent")
    links = packet["adjacent_comparisons"]
    need(type(links) is list and len(links) == 8, "incomplete adjacent comparisons")
    for i, p in enumerate(prs):
        for j, (base, head) in enumerate(((p["base_sha"], p["head_sha"]),
                                          (p["head_sha"], p["merge_commit_sha"]))):
            c = links[2*i+j]
            need(c["base"] == c["base_commit_sha"] == c["merge_base_commit_sha"] == base
                 and c["head"] == head and c["status"] == "ahead"
                 and type(c["ahead_by"]) is int and c["ahead_by"] == 1
                 and type(c["behind_by"]) is int and c["behind_by"] == 0
                 and type(c["total_commits"]) is int and c["total_commits"] == 1,
                 "adjacent ancestry comparison failed")
            if j == 1:
                need(c["returned_changed_files_count"] == 0 and c["protected_path_changes"] == [],
                     "PR head and merged content differ")
            else:
                need(c["returned_changed_files_count"] == p["changed_files"], "truncated adjacent changed files")
                if i == 0:
                    need(sum(x["filename"] == REGISTRATION and x["status"] == "added"
                             for x in c["protected_path_changes"]) == 1, "wrong initial comparison")
                else:
                    need(c["protected_path_changes"] == [], "protected path was changed")
    c = packet["overall_first_merge_to_current_comparison"]
    need(c["base"] == c["base_commit_sha"] == c["merge_base_commit_sha"] == first["merge_commit_sha"]
         and c["head"] == packet["reviewed_main"] and c["status"] == "ahead"
         and c["ahead_by"] == c["total_commits"] == 6 and c["behind_by"] == 0,
         "overall ancestry mismatch")
    # The overall compare file inventory is capped; never infer path continuity from it.


def _check_blobs(packet, refs, raw_files, r):
    need(set(raw_files) == set(PROTECTED), "exact local file set required")
    expected = {p: git_blob(raw_files[p]) for p in PROTECTED}
    matrix = packet["file_blob_matrix"]
    need(type(matrix) is list and len(matrix) == len(refs), "incomplete protected blob matrix")
    for row, ref in zip(matrix, refs):
        need(row["ref"] == ref, "wrong matrix commit")
        files = row["files"]
        need(type(files) is list and len(files) == len(PROTECTED), "incomplete matrix row")
        for value, path in zip(files, PROTECTED):
            need(value["path"] == path and value["git_blob_sha1"] == expected[path]
                 and oid(value["git_blob_sha1"]), "protected file drift or invalid blob id")
    runtime = {Path(p).name: sha256(raw_files[p]) for p in RUNTIME}
    runtime_digest = sha256(json.dumps(runtime, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())
    need(runtime_digest == r["runtime_sha256"], "registration runtime byte fingerprint mismatch")
    return expected, runtime_digest


def _check_ci(packet, prs, target):
    ci = packet["post_merge_ci"]
    first = prs[0]
    merged_at = utc(first["merged_at"])
    run = ci["workflow_run"]
    job = ci["job"]
    need(ci["queried_exact_commit"] == first["merge_commit_sha"] and ci["queried_event"] == "push"
         and run["name"] == "Arz offline-only tests" and run["status"] == "completed" and run["conclusion"] == "success"
         and valid_positive_int(run["id"]) and valid_positive_int(run["workflow_id"])
         and job["name"] == "Python offline accounting tests" and job["status"] == "completed"
         and job["conclusion"] == "success" and valid_positive_int(job["id"]) and job["run_id"] == run["id"],
         "post-merge exact workflow identity mismatch")
    steps = job["steps"]
    need(type(steps) is list and all(x["status"] == "completed" and x["conclusion"] == "success" for x in steps)
         and sum("checkout@" in x["name"] and x["name"].startswith("Run ") for x in steps) == 1,
         "CI completion/checkout unavailable")
    lines = ci["selected_log_lines"]
    need(type(lines) is list and len(lines) == 7, "selected checkout/test lines missing")
    times = []
    messages = []
    for line in lines:
        match = LOG_TIME.fullmatch(line)
        need(match is not None, "invalid log timestamp")
        stamp = datetime.fromisoformat(match.group(1).replace("Z", "+00:00"))
        need(merged_at <= stamp < target, "selected log time outside published/target interval")
        times.append(stamp)
        messages.append(match.group(2))
    need(times == sorted(times) and first["merge_commit_sha"] in messages[0] and "origin/main" in messages[0]
         and first["merge_commit_sha"] in messages[1] and "refs/remotes/origin/main" in messages[2]
         and messages[3] == "[command]/usr/bin/git log -1 --format=%H"
         and messages[4] == first["merge_commit_sha"]
         and re.fullmatch(r"Ran [1-9][0-9]* tests in [0-9.]+s", messages[5])
         and re.fullmatch(r"OK \(skipped=[0-9]+\)", messages[6]),
         "exact post-merge checkout/test evidence mismatch")
    pre = packet["first_pr_ci"]
    need(pre["queried_exact_commit"] == first["head_sha"] and pre["queried_event"] == "pull_request"
         and type(pre["runs"]) is list and len(pre["runs"]) == 4
         and all(x["status"] == "completed" and x["conclusion"] == "success" for x in pre["runs"])
         and pre["strat01_future_capture_job"]["name"] == "future_capture"
         and pre["strat01_future_capture_job"]["status"] == "completed"
         and pre["strat01_future_capture_job"]["conclusion"] == "skipped",
         "PR workflow or future-capture skip evidence mismatch")
    return {"workflow_run_id": run["id"], "job_id": job["id"],
            "checkout_commit_log_utc": lines[4].split(" ", 1)[0],
            "tests_log_utc": lines[5].split(" ", 1)[0], "tests_log_line": messages[5],
            "test_conclusion_log_line": messages[6]}


def _structural_checks(packet, raw_files):
    """Internal diagnostics only; never grant a trust pin for arbitrary input."""
    need(packet.get("schema_version") == 1 and type(packet.get("schema_version")) is int
         and packet.get("classification") ==
         "GITHUB_REPOSITORY_PUBLICATION_EVIDENCE_RETROSPECTIVELY_RETRIEVED_NOT_MARKET_AUTHENTICATION"
         and packet.get("repository") == REPOSITORY and packet.get("reviewed_main") == REVIEWED_MAIN
         and packet.get("registration_path") == REGISTRATION, "unexpected reviewed packet")
    data = raw_files[REGISTRATION]
    r, local, target = _check_registration(packet, data)
    prs, refs = _check_prs(packet, r, local, target)
    _check_comparisons(packet, prs, data)
    blobs, runtime = _check_blobs(packet, refs, raw_files, r)
    ci = _check_ci(packet, prs, target)
    first = prs[0]
    return {"reviewed_main": REVIEWED_MAIN,
            "registration_sha256": sha256(data), "registration_git_blob_sha1": git_blob(data),
            "registration_local_clock_utc": r["registered_at_utc"],
            "first_pr_created_at_utc": first["created_at"],
            "first_pr_merged_at_utc": first["merged_at"],
            "first_eligible_close_utc": r["first_eligible_close_utc"],
            "seconds_publication_before_first_target": int((target-utc(first["merged_at"])).total_seconds()),
            "protected_git_blob_identities": blobs, "registration_runtime_sha256": runtime,
            "exact_chain_commits_with_identical_protected_blobs": len(refs),
            "exact_protected_blob_checks": len(refs) * len(PROTECTED),
            "first_post_merge_ci_checkout": ci,
            "overall_compare_file_inventory_used_as_continuity_proof": False}


def verify(repository_root):
    root = Path(repository_root)
    raw = safe_read(root, RECEIPT, MAX_RECEIPT)
    # This fixed pin represents a separately reviewed GitHub connector read.
    # No CLI argument or self-authored receipt can select its own trust anchor.
    need(sha256(raw) == REVIEWED_RECEIPT_SHA256, "unreviewed or modified GitHub receipt")
    packet = strict_json(raw)
    details = _structural_checks(packet, {p: safe_read(root, p, MAX_FILE) for p in PROTECTED})
    return {"schema_version": 1,
            "classification": "REVIEWED_GITHUB_REPOSITORY_PUBLICATION_CHRONOLOGY_ONLY",
            "reviewed_receipt_sha256": REVIEWED_RECEIPT_SHA256,
            "repository_registration_publication_before_target_verified": True,
            "publication_clock_scope": "GitHub-reported PR merge timestamp and matching checkout log; not a cryptographic external timestamp authority",
            "market_source_authenticity_verified": False,
            "independent_market_clock_verified": False,
            "source_original_publication_proven": False,
            "execution_quote_or_fill_verified": False,
            "actual_execution_costs_verified": False,
            "positive_stage_adapter_implemented": False,
            "qualified_prospective_days_credit": 0,
            "hypothetical_fills": 0, "actual_fills": 0, "pnl_usdc": None,
            "capital_authorization": False, "real_capital_authorized_usd": 0,
            "financial_decision": "NO-GO", "live_trading": "DISABLED",
            "details": details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.repository_root)
    except (ValueError, KeyError, TypeError, OSError, UnicodeError) as error:
        # Never emit a success-shaped report on invalid or unreviewed inputs.
        parser.exit(2, f"publication evidence rejected: {type(error).__name__}\n")
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
