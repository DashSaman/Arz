# Source-only paper shadow: causal archive restore audit, 2026-12-28

**NO-GO · Live DISABLED · Authorized capital $0 · Qualified paper days 0.** No market/provider access, real/paper orders, runtime modification, account activity or deployment was performed. This is a separate, read-only archive diagnostic; it must never be treated as execution or paper performance.

## Why a second diagnostic is necessary

The frozen `strat01_prospective_shadow_ledger.py` correctly replays the event chain, validating referenced source/audit bytes, registration, causal append delay and no-fill fields. `strat01_shadow_elapsed_coverage.py` additionally counts leading, internal, trailing and empty-cohort elapsed gaps. Neither enumerates every retained *nonreferenced* source/audit in a complete pinned repository archive: an earlier retained scheduled receipt can be omitted from the journal, a later same-slot receipt can appear in its place, or an archive can lose a source/audit pair without the chain referencing it. A valid chain alone cannot detect those conditions.

`strat01_shadow_archive_reconciliation.py` is an additional independent read-only check, not an update to the frozen registration or runtime. It consumes an independently retained complete commit-tree inventory (pinned commit and inventory SHA256 required), checks exact Git blob identity and byte size for registration, event records and post-registration source/audit candidates, replays the real frozen chain, reapplies actual archived observation cutoff, and reconciles each eligible bar with the earliest retained *scheduled* source+corresponding audit, regardless of pair completeness. It detects:

- Source/audit orphans, missing/extra local candidates and event files, wrong/incomplete inventory, digest/timestamp/future/byte mismatches, and active/abandoned append lock.
- Earlier retained first-seen attempt omitted in favor of a later journal record, stale unjournaled source (`>900s` after first seen; 900s remains inside the original window), and repeated runner-reported schedule ID across retained records.
- Non-scheduled/missing runner identity and post-registration observations of pre-eligible bar closes: excluded, never credited. Valid late or incomplete paired source remains diagnostic NO_FILL; a later better receipt cannot overwrite an earlier observation.

These checks bound what can be claimed about **retained** evidence. A caller-supplied tree inventory is not independently authenticated by this tool; obtain it from the exact trusted local Git commit or repository export. Provider original publication, complete global receipt history, independent runner clock/identity, host uptime, fills, fees, trading signals and settlement remain unproved. Old pre-registration source/audit metadata are counted and excluded; their contents are not revalidated by this diagnostic. Use a stable immutable checkout or archive, not a running mutable writer. The diagnostic compares inventory and exact read bytes before/after; it does not acquire a runtime lock, repair archives or create events.

## Actual PR109 archived evidence

Source: exact reviewed main `65aaf999a35f261bee59bfc3570f8a8603e7e2c6`; complete non-truncated GitHub tree output retained as metadata-only `main109-tree-inventory.json`. Registration existing bytes match the pinned Git object and frozen runtime hash. Actual archived replay cutoff `2026-12-28T11:55:10Z`:

- 275 source paths and 275 corresponding audit paths in inventory, all before registration (latest source filename `20261227T210231Z.json`); **0** post-registration source/audit candidates.
- Registered at `2026-12-28T01:18:27Z`; first eligible close `04:00Z`; **0** journal events, **0** eligible retained scheduled source slots, **2** elapsed and overdue unobserved slots (`04:00Z`, `08:00Z`), 0 complete/timely pairs.
- Outcome `RETAINED_ARCHIVE_HAS_NO_ELIGIBLE_SCHEDULED_SOURCE`. An empty problems array is not availability, prospective qualification or a successful market data day. Two independent executions of the same captured archive were byte-identical. 12 new synthetic cases + 10 original frozen ledger cases + 11 elapsed coverage cases passed (33 total, no market observations).

The retained collector had `PAIR_SOURCE_OUTAGE_COOLDOWN`; previously recorded earliest same-source recheck is Dec 28 `21:02:31Z`, not a recovery prediction. No provider retry was performed, nor is a retry authorized by this audit. Result is tied to pinned main and the fixed clock, not a fresh provider or runtime test.

## Offline restore runbook

1. Work with a stable immutable checkout/export of a reviewed commit. Preserve the original registration, runtime and every historical file. Never delete locks, alter source clocks, reconstruct a missing observation or re-register to hide a fault. If an append lock is present, stop for human review.
2. Obtain a full nontruncated tree inventory with sorted path/size/Git blob IDs for `reports/strat01/forward`, `reports/strat01/audits`, and `reports/strat01/prospective-shadow-source-only-v1`. Use ordinary local `git ls-tree -r -l --full-tree COMMIT` or a trusted archived tree result; no source endpoints are needed. Normalize to the schema in the example inventory, ensure all selected entries are regular Git blobs, and independently record SHA256 of the resulting bytes. Retain all post-registration source/audit files and all cohort files. A metadata-only pre-registration listing is enough here because those old records cannot enter this cohort.
3. Run from repository root with a real, fixed, nonfuture UTC cutoff that covers the archived tree. Write to a new path outside all three archive folders:

```bash
PYTHONPATH=. python -m scripts.strat01_shadow_archive_reconciliation \
  --root reports/strat01/prospective-shadow-source-only-v1 \
  --source-dir reports/strat01/forward \
  --audit-dir reports/strat01/audits \
  --inventory /trusted/archive-tree-inventory.json \
  --commit REVIEWED_40_HEX_COMMIT \
  --inventory-sha256 INDEPENDENT_64_HEX_SHA256 \
  --asof-utc ACTUAL_ARCHIVE_READ_UTC \
  --output /tmp/new-readonly-restore-report.json
```

4. Treat an exception/nonzero exit as a review blocker; exit 2 with a report means retained-source/journal discrepancies, not permission to repair or backfill. `RETAINED_ARCHIVE_HAS_NO_ELIGIBLE_SCHEDULED_SOURCE` means the archive contains no prospective scheduled observation. `RETAINED_ARCHIVE_RECONCILED_SOURCE_ONLY` means only that retained receipts and journal agree, never paper readiness. Examine coverage even when there are no discrepancies. Archive output and hashes; rerun with the same input and cutoff to check deterministic equality. Do not retry a throttled source or circumvent a restriction.
5. Separate unresolved qualification gates remain: lawful target venue and source authorization, independent source/run first-seen provenance, usable timely paired data and 194 consecutive paired timely warmup observations, verified signal and execution-cost qualification adapter, complete paper-account accounting with actual future evidence, and 90 genuine qualified prospective days plus ≥100 closed cycles (insufficient alone for profitability). Existing source-only cohort has no ability to fill or qualify; changing it requires separate reviewed protocol and cannot backfill this cohort. No historical test substitutes for those gates.
