# STRAT-01 — Post-PR108 elapsed source coverage and missed slots (2026-12-28)

**Financial decision: NO-GO. Live disabled. $0 authorized capital. Zero qualified paper days.** Neither a successful scheduled Actions job nor a new audit tool is proof of profit or execution.

## Independent current repository and scheduled-run read

- Reviewed exact `main` `b7630d0b9053427a1bfed0f1b9956871a1daca79`, tree `a8ea5e68463d10c09a7a830a6522899146e3dcb2`; PR108 had merged at 01:49:12 UTC. Current tree read approximately 11:25:53 UTC was not truncated. All 275 original capture paths, sizes and Git blob SHAs exactly match the earlier independent 275-entry list at PR107; no new archive. The corresponding audit directory contains 275 blobs. The shadow directory still contains only its exact registration blob `1749850967330f82994f984d1f2e7d2408abe160` (no events).
- Scheduled Actions list totals 299 at read, two more since the preceding report. Two runs after PR108 on the reviewed main actually occurred, both completed/success, but **did not capture market data**:

| Actual run start UTC | Actions link | Preflight target bar open/close | Capture result |
|---|---|---|---|
| 06:58:37 | [52243831957](https://github.com/DashSaman/Arz/actions/runs/52243831957) | 00:00 / 04:00 | `capture=false`, `PAIR_SOURCE_OUTAGE_COOLDOWN` |
| 07:26:20 | [52247774947](https://github.com/DashSaman/Arz/actions/runs/52247774947) | 00:00 / 04:00 | `capture=false`, `PAIR_SOURCE_OUTAGE_COOLDOWN` |

Both logs independently show the 125 existing paired bars, financial NO-GO and the actual same source target (`1798416000`, the *open* of the 00:00–04:00 bar). Capture, in-run source audit, shadow append and commit steps were skipped. Artifact manifests were published. The 08:00 close had elapsed by the audit clock; no corresponding new observation exists in the reviewed tree. Neither runner's nominal cron time is treated as first-seen market data.

Earlier retained source receipt records `PAIR_SOURCE_OUTAGE_COOLDOWN`, 52 distinct failed target slots across 90 unsuccessful attempts, latest retained source at Dec 27 21:02:31 UTC, last complete close Dec 10 08:00 UTC, 125/43 complete/timely pairs and longest 5/194. The unchanged capture list means the earliest same-source recheck continues to be Dec 28 21:02:31 UTC (24h after that latest archive), **not permission or proof the provider will recover then**. Neither of the two new scheduled jobs requested the source. Root cause remains unknown; no extra provider request, workaround, replacement or live venue query was made. This does not certify Toobit data or costs.

## Material diagnostic omission fixed without changing the registered runtime

The existing prospective shadow chain correctly counts gaps preceding/between appended events, but with zero new events its `unobserved_gap_slots` can read 0 despite already elapsed eligible closes. Trailing omissions similarly remain outside that count. This is a reporting omission, **not a discovered financial-gate bypass**. An independent read-only diagnostic `scripts/strat01_shadow_elapsed_coverage.py` now uses the existing runtime-pinned registration and event replay and an actual independent wall clock to count every eligible four-hour close, including leading and trailing omissions and an entirely empty journal. It distinguishes elapsed but within the original one-hour diagnostic grace from overdue without a receipt; incomplete and late observations remain not timely. It rejects future, tampered, interrupted-lock and unaligned records and cannot append or modify a journal, trigger the collector, promote the source, or qualify a fill. Existing registered/runtime-hashed files, production workflow, strategy/risk/config and canonical control are unchanged.

Actual run of the new CLI at **11:27:51 UTC** verified the retained registration and unchanged no-event cohort:

| Registered source-only coverage | Count |
|---|---:|
| Elapsed eligible closes (04:00 and 08:00 UTC) | 2 |
| Past the original one-hour timeliness diagnostic | 2 |
| Committed diagnostic events / complete / timely | 0 / 0 / 0 |
| Unobserved elapsed closes / grace-elapsed unobserved | 2 / 2 |
| Qualified paper days / hypothetical fills / actual fills | 0 / 0 / 0 |

Results do not assume any provider publication timestamp or account performance. No later candle, historical backfill, or success of an unrelated spot source is counted. Follow-up can only be evaluated from new, permitted, genuinely first-seen and verified records. Existing paper qualification, costs and independent compound-return gates remain unmet.

[Actual elapsed audit](../../reports/strat01/2026-12-28-post108-health/elapsed-shadow-coverage.json) · [Github evidence](../../reports/strat01/2026-12-28-post108-health/schedule-tree-receipt.json) · [Verification](../../reports/strat01/2026-12-28-post108-health/verification.json).

## Local verification and reproduction

11 new synthetic methods cover all-empty cohorts, boundary/grace, leading/internal/trailing omissions, late and incomplete observations, future append, pre-registration clock, tamper, lock and no mutation. A local subset combining the new tests and exact main source/preflight/readiness/shadow/reconciliation tests had **195 methods pass**. Initial local assembly lacked some unchanged repo fixture/dependency files; after obtaining exact main blobs the same combined command passed. This is not a full repository CI claim. The existing actual registration and relevant existing dependencies matched the reviewed Git blobs. Replaying the same actual receipt time for offline verification reproduces the JSON byte-for-byte; never use retrospective replay as a fresh observation. The input snapshot contains no events so no new source receipts are required by the verified replay.

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_shadow_elapsed_coverage.py -v
PYTHONPATH=src:. python scripts/strat01_shadow_elapsed_coverage.py \
  --root reports/strat01/prospective-shadow-source-only-v1 \
  --source-dir reports/strat01/forward --audit-dir reports/strat01/audits \
  --output /tmp/unique-shadow-elapsed-coverage.json
```

The CLI refuses overwriting an existing receipt and uses actual UTC; when run at a later time, elapsed counts may change. No account data, API keys, real orders, signers or raw market rows are published or used.
