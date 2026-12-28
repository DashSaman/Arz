# STRAT-01 prospective source-only shadow registration and operational audit — 2026-12-28

**NO-GO · no hypothetical or actual orders · real capital $0 · qualified paper days 0.** The current task cannot truthfully complete 90 genuinely prospective days today. A source-capture calendar, replay tests, historical native OHLCV and a locally registered source-only shadow are not a trading track record.

## Actual independent operational evidence

Exact observed main `429bb3a35756bba2351cad7a3222f56450e59b8c`. Read-only GitHub workflow metadata, five schedule-run pages and existing job logs were retrieved directly. The pre-existing `strat01-base-forward.yml` workflow (ID 397678963) was ACTIVE, with two nominal minutes per four-hour close (23,47). All 297 scheduled runs from the returned repository history were reconciled: 296 success, one cancelled. The current tree's 275 retained source files have identical Git blob SHAs and sizes to the prior independently pinned list at `9843ccd2eb640a4c81c88b97903afe43bedc6c3c`. The latest in-run audit is exact Git blob `101a47f34cbbb98ad4331a8ead7278b53858d0b0`, SHA256 `0ab1b69f56f82bc7ef4b3f6b8df0c80d33ebe1316660b57e491bc8242dbfd4f7`; its 275-entry source manifest also matches the earlier independently validated archive. 266 files match unique scheduled run IDs and in-run first-seen clocks (including one cancelled run with a retained source); nine are unlinked; 31 scheduled runs have no retained file. Scheduler status and market data are different.

| Actual source coverage | From original 27 Oct UTC through 28 Dec 00:00 UTC, with one hour grace | Last seven UTC bar-open days (Dec 21–27) |
|---|---:|---:|
| Elapsed 4h slots | 372 | 42 |
| Distinct requested slots | 181 | 29 |
| Complete paired slots | 125 | 0 |
| Paired within one-hour diagnostic | 43 | 0 |
| Missing complete slots | 247 | 42 |
| Schedule jobs created (full returned scope / seven days) | 297 | 44 |
| Source attempts | 275 | 44 |

Longest complete/timely run = 5 vs 194 needed, current timely tail = 0. Latest complete and timely pair closed Dec 10 at 08:00 UTC. Not even one complete six-bar UTC data day, much less a qualified paper-account day. The elapsed grid differs from the earlier **requested-only** 371-slot grid because the last unrequested close on Dec 28 at 00:00 is included after its grace period; no historical paper backfill was made.

- [Latest schedule run](https://github.com/DashSaman/Arz/actions/runs/52170995005), Dec 27 at 21:02 UTC: both candles `MISSING_CANDLE_AMBIGUOUS` (0 bars), both quote requests unavailable with `INVALID_RPC_RESPONSE`, no broadcast; successful in-run NO-GO audit.
- [Prior schedule run](https://github.com/DashSaman/Arz/actions/runs/52169252878), 20:47 UTC: both candles missing, both read-only quote snapshots explicitly NOT orders. Successful run still had no complete pair.
- [Actual offline CI](https://github.com/DashSaman/Arz/actions/runs/52191637600), both paper infrastructure jobs passed (18 methods); actual isolated-container output `COLLECTOR_UNHEALTHY` and `ISOLATED_CONTAINER_SAFE_NO_FILL:PASS`. This is a safe refusal, not independent host uptime.

No market requests were added during this audit. Actual job evidence and normalized schedule/tree metadata are retained in the dated report. No claim of provider original publication time or full cost proof. The actual existing `strat01_paper_runtime.require_follower_proof` remains unimplemented and intentionally throws; neither the approval digest nor cost proof is bypassed.

## Forward diagnostic-only registration

The separate source-only shadow cohort is locally registered at actual UTC **2026-12-28 01:18:27**, first eligible complete-slot close **2026-12-28 04:00 UTC**, runtime SHA256 `64a2d4ba8fbd34c2165c3295b2ca286bacb859a59b4e841336509c4b027beb31`, registration SHA256 `be014960590a246cc6b6a21b44d8e4c39f5b2be0241018fc27dc20f66a1764a2`. Local registration is **pending independent repository publication timestamp attestation**. If publication is later than the supposed first close, do not claim independent timing proof for that earlier close. It is not an executed paper service or live order. The verified initial ledger contains **zero observed slots and zero fills**. The latest actual missing-source sample was replayed as *retrospective inspection only*, never entered into the new ledger.

The source-only ledger accepts only a new exact audited paired/failure source receipt reporting a scheduled GitHub run. It validates existing strict source rules and compares exact receipt SHA and metadata with its matching in-run NO-GO audit. Each event binds the original source and audit bytes, the registered code/dependency SHA, the previous event SHA, actual local append time, and explicit reason. A receipt must refer to the current completed 4h slot, after registration and first eligible close, with append no more than 900 seconds after first-seen. Missed slots are gap counts, never recreated. An exact same receipt is idempotent; a later same-slot receipt cannot rewrite the original failure. Future, stale, reordered, wrong-source, corrupted journal or changed runtime inputs fail closed. Even a timely paired source always records `NO_FILL_COST_SIGNAL_PROOF_ADAPTER_UNIMPLEMENTED`, never selects a strategy or produces PnL. Verification re-reads every stored source/audit and reconstructs the chain rather than trusting summary fields. Hash chaining alone is not protection against wholesale adversarial replacement of all records and their external anchors; independent GitHub verification remains necessary.

The proposed wiring extends the **existing** `future_capture` job after its original capture audit and before its original source/audit commit, adds only local read/validation/hash work and a small diagnostic artifact. Cron schedule, job count, runtime timeout, app permissions, market request budget, source hosts and trading controls are unchanged. Where the source capture is absent/pre-registration, no event is invented. If shadow processing fails, preserve original validated source/audit and mark the run failed after committing that evidence; never stage an incomplete shadow event. The existing `workflow_dispatch` remains available to a suitably authorized user, but no manual dispatch or old failed probe retry has been made. There is no available connector dispatch capability in this task, and repeating known failed requests is not warranted. The next actual run must still be observed/verified; no 24-hour or 90-day claim.

## Commands

From reviewed repository root:

```bash
python -m unittest discover -s tests -p 'test_strat01_prospective_*.py' -v
python scripts/strat01_prospective_operational_audit.py \
  --snapshot reports/strat01/2026-12-28-prospective-paper/schedule_tree_snapshot.json \
  --capture-audit reports/strat01/audits/20261227T210231Z.json \
  --pinned-captures reports/strat01/2026-12-28-cost-dossier/pinned-capture-git-blobs.json \
  --asof-utc 2026-12-28T01:00:00Z --out /tmp/arz-source-operational-audit.json
python -m scripts.strat01_prospective_shadow_ledger verify \
  --root reports/strat01/prospective-shadow-source-only-v1 \
  --source-dir reports/strat01/forward --audit-dir reports/strat01/audits
```

All 16 synthetic methods pass; archived operational report is reproduced from exact input hashes. Workflow YAML parsed with unchanged existing schedules/jobs/permissions, embedded Python compiled, and pre-registration branch executed against the real Dec27 missing-source sample with no event staged. This is local structural proof, not a future scheduled-run success. No host deployment, purchased provider, billing-setting updates, secrets, wallet or order API; approved actual collector deployment, follower-cost/causal quote proof, and a qualified candidate remain absent. Never reset this cohort to hide failures; changed runtime requires independently reviewed new registration. Paper gate remains blocked, even if source availability improves.
