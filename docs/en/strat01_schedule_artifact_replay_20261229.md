# STRAT-01: an actual scheduled artifact replay, not an investment go-ahead

Snapshot: 2026-12-28 23:08:26 UTC (2026-12-29 02:38:26 Tehran).
Current main inspected: `568ec15c61d77c38a5850591876e6036bd9a869e`.
Keep the existing source-only cohort and workflow unchanged.

| Evidence | Verified result |
|---|---|
| Prior tree inventory to current main | 2 commits ahead, 31 changed paths; none in retained source/audit/cohort ledger directories |
| Scheduled run [337](https://github.com/DashSaman/Arz/actions/runs/52366347036) | 19:14:45 UTC actual preflight; cooldown; collector, audit, shadow event and commit skipped |
| Scheduled run [338](https://github.com/DashSaman/Arz/actions/runs/52368540132) | 19:27:14 UTC actual preflight; same; no capture |
| Authentic artifact contents | Two ZIPs, 551 entries each, 275 retained source JSONs and 275 retained audit JSONs each plus preflight receipt |
| Artifact precision | Both archive SHA-256 values match GitHub metadata; all 1,100 source/audit blob occurrences match prior independently pinned Git blob IDs and sizes; both receipt objects exactly reproduced at their original clocks |
| Existing historical pairs | 125; pre-registration, not a prospective paper sample |
| Prospective clock | 5 elapsed and overdue unobserved four-hour closes (04:00, 08:00, 12:00, 16:00, 20:00 UTC on Dec 28); no committed cohort event or timely pair |
| Earliest same-source recheck, canonical policy | Dec 28 21:02:31 UTC (Dec 29 00:32:31 Tehran); both completed scheduled runners were earlier |
| Offline decision at snapshot | `CAPTURE_ONCE_AFTER_SOURCE_OUTAGE_COOLDOWN`; Dec 28 20:00 close already 11,306 seconds late |
| Next nominal same-source scheduled opportunity | Dec 29 00:23 UTC (03:53 Tehran), backup at 00:47 UTC (04:17 Tehran), target close 00:00 UTC; not a guarantee of runner execution or healthy market data |
| Investment | NO-GO; zero qualified days; no fills, realized P&L or independently verified execution cost |

Both actual runners returned a successful job status after deliberately skipping capture. A green check is not a collected observation. The target logged as epoch 1798459200 is the bar **start** at 12:00 UTC; its close was 16:00 UTC. At snapshot no nominal post-cooldown schedule had yet passed; absence of a later runner is not proof of a missed post-cooldown schedule. All five one-hour prospective windows expired before cooldown ended.

## Reproduction without live endpoint access

The archive verifier consumes **already downloaded** authenticated GitHub ZIPs from existing jobs, not replacement datasets. Retrieve authorized existing artifact IDs 18077614927 and 18078579540 before expiry 2027-01-27 19:14:46 UTC and 19:27:15 UTC (check exact metadata receipt), respectively. Verify digest independently from GitHub metadata. Artifact download requires authorized repository access; do not share signed artifact URLs or publish raw private source records. Keep extracts temporary.

From the repo root, with the original canonical scripts:
```bash
python -m scripts.strat01_schedule_artifact_replay \
  --inventory reports/strat01/2026-12-28-paper-archive-restore/main109-tree-inventory.json \
  --inventory-sha256 1668f31a6b6612cf92d9437d29e49400290f7bac7e6f0c598c5acb2c430606fc \
  --prior-commit 65aaf999a35f261bee59bfc3570f8a8603e7e2c6 \
  --registration reports/strat01/prospective-shadow-source-only-v1/registration.json \
  --archive /private/schedule-337.zip 6f373ef5ce55814ba5f5dfe11c5bf74c9be8a793b234d7b3abb9880af7fcf53e \
  --archive /private/schedule-338.zip 1338cf97b424b3f5910969e42e635ab6381046684ebaf5c6ed6670730969f91e \
  --asof-utc 2026-12-28T23:08:26Z \
  --output /private/replay-20261229.json
python -m unittest tests.test_strat01_schedule_artifact_replay -q
```

The script verifies exact member set, ZIP digest, bounded size, regular members, Git blob identity, archived receipt JSON at actual runner UTC, independent prior reconciliation and current canonical offline decision. The tool does not independently authenticate supplied Git metadata; current-tree comparison and run metadata are in `schedule-tree-receipt.json`. The output is append-refusing; use a new report filename. It refuses to treat an event-bearing prior pinned inventory as empty. It is intentionally tailored to the two exact immutable ZIPs, not a general live monitor.

## Next operations (not executed here)

1. Retain the immutable schedule and existing registration. Do not dispatch extra runs, alter cooldown, choose replacement providers or manufacture missed bars. Preserve failed attempts and original clocks.
2. After the next nominal recheck has passed, inspect the actual scheduled job at then-current head and use its actual UTC receipt, capture/audit step condition, commit and immutable archive. If delayed, evaluate actual close and actual grace; never assign nominal time to actual capture.
3. Require both expected assets and independent publication/validation evidence; distinguish one timely source shadow observation from qualification of realistic fills. A source outage/recovery remains source health only. If genuinely healthy, retain the first real observation in the frozen cohort and recompute coverage from the journal, without backfilling.
4. Before financial qualification: obtain confirmed authorized exchange execution-data access (user previously stated it was absent), verify realistic fee/spread/slippage/partial-fill behavior, independently evaluate frozen out-of-sample and genuinely forward results, and complete the existing qualified paper protocol. Do not count this archive replay or five missed slots toward its required days.

No new provider request, workflow dispatch, deployment, runtime or strategy change, order, credential use, or transfer was performed as part of this verification. This is a bounded offline audit utility; it cannot prove future execution, supplier health or compound profitability.
