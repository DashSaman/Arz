# Source outage guard — 2026-12-28

## Observed evidence (offline replay)

Base main commit: `5aad1c1480b212caa784d570675ee9e94896de21`. No new provider requests, reruns of refused requests, replacement endpoint, wallet, order, or capital action were made.

- The last complete both-market candle record was `reports/strat01/forward/20261210T085434Z.json`. Both markets were then missing in `20261211T055854Z.json` and `20261211T061116Z.json`; their recorded response digest is the SHA-256 digest of empty bytes. Subsequent 12–13 December records contain HTTP 500 responses. These observations localize the missing market input but **do not prove the provider's internal cause**.
- From 11–27 December inclusive, all 90 retained source observations had no complete pair: 164 missing-candle outcomes plus 16 HTTP 500 outcomes (180 market outcomes). Across the separate quote records, 153 read-only quote snapshots succeeded and 23 were reported as invalid RPC responses. No quote is a fill.
- All 275 original forward files were copied from the pinned main tree. Each local Git blob hash matched the pinned tree (275/275); none were edited. Strict source replay at 2026-12-27 21:03:00 UTC yielded 125 prior complete pairs, longest timely chain 5, and 52 distinct failed attempted slots after the last complete pair.
- The previous preflight would request the most recent slot again whenever no valid timely pair existed. This repeated attempts during the persistent outage without restoring market input.

## Operational policy

`strat01_capture_slot_preflight.py` now counts distinct missing-pair attempted slots after the last valid complete pair, excluding duplicate backup records and completed slots. Six failed distinct slots lead to a 24-hour cooldown based on the actual last retained observation, followed by at most one bounded same-provider observation; a further failure starts the cooldown again. This is a conservative availability policy, not a strategy parameter. If an explicit access refusal (403/429/529, provider-access-stopped, or oversize response) remains in the unresolved gap, it requires provider-access review rather than a timer retry. No endpoint rotation or circumvention is introduced.

The existing GitHub workflow and independent collector consume the preflight's capture decision. Cooldown skips have no market-data or paper-trading credit. Recovery may be detected up to 24 hours later; the gaps remain visible, and any newly recovered source needs a reviewed, newly identified prospective cohort when prior continuity was broken. A true complete pair resets the *availability diagnostic*, not any financial qualification. Data-source replacement or resumed access after explicit refusal requires separate review and explicit permission.

## Verification

- Offline targeted local suite (copied exact main modules/fixtures plus changes): `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python -m unittest tests.test_strat01_capture_slot_preflight tests.test_strat01_base_identity_forward tests.test_strat01_independent_collector tests.test_strat01_collector_provider_stop tests.test_strat01_collector_v6_integrity -q`: 89 methods, exit 0.
- The six new test methods cover persistent distinct slots, duplicate attempts, cooldown boundary, actual complete-pair reset, explicit refusal, and refusal surviving another missing observation.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python scripts/verify_research_control.py`: exit 0, STRAT-01 next, financial NO-GO, live DISABLED.
- Actual retained-source offline replay at the explicit historical clock 2026-12-27T21:03:00+00:00: `PAIR_SOURCE_OUTAGE_COOLDOWN`, `capture=false`, 275 source files, 125 distinct complete paired bars, longest timely chain 5, 52 distinct failed attempted slots, earliest same-source recheck 2026-12-28T21:02:31+00:00, paper qualification 0, capital authorization $0.

This does **not** establish provider recovery, missing historical candles, any live or paper profit, costs, or financial readiness. No new prospective observation was created. Full CI is separate from the local targeted suite. Live trading remains DISABLED; financial decision remains NO-GO.
