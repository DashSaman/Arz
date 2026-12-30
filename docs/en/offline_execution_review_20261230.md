# Offline review of candles, execution and returns · 30 December 2026 UTC

**Do not invest.** No strategy qualified. Capital authorized $0, live DISABLED. The favorable final-window result depends on assumed costs and four completed trades. All three strategies lost at twice those costs.

Reviewed main `39ff216eace4c6c40ccef2d9e638c7fa5c1fb60b`, one scheduled evidence commit after `ed7086a`. Code `929b6585014a486961f250920ed9852925d535bb`. [Control](../../research/control/STATE.json) ARZ-2026-10-31-CONTROL-14 still verifies 38 linked items. Earlier status documents and control counts predate the latest evidence. Keep the frozen record.

## What was observed

Base, chain 8453, Uniswap V3 WETH/USDC and cbBTC/USDC at 500 ppm. [Pool and direction](../../reports/strat01/2026-10-27-base-identity-observed.json) matter. Provider lookups 4564367 and 4705508 alone cannot establish identity. The previous closed interval uses UTC Unix seconds [open, open + 14400), requested through close minus one second.

* At `ed7086a` the [source](../../reports/strat01/forward/20261229T030337Z.json), [audit](../../reports/strat01/audits/20261229T030337Z.json) and [event](../../reports/strat01/prospective-shadow-source-only-v1/events/1798488000.json) agree. There were 276 valid files, 125 complete distinct pairs in 378 slots and a longest run of five. Both responses had the empty digest 11,017 and 11,018 seconds after close.
* [The next capture](../../reports/strat01/forward/20261230T065149Z.json) targeted 30 December 00:00–04:00 UTC. Both bodies again had empty digests at +10,309/+10,310 seconds. `MISSING_CANDLE_AMBIGUOUS` cannot distinguish inactivity, a provider problem or publication delay. Transport failures, throttling and parse errors cannot stand in for empty success. No retry, schedule change or alternate feed.
* All 277 cumulative audits matched 38,503 filename and digest entries. Three pre-registration October records lack some modern timing or runner fields. Across 554 asset responses, 359 single bars, 178 ambiguous absences and 17 unavailable (16 HTTP 500 and one timeout). Repeated requests count once per complete slot. No conflicting revisions. Of 385 slots from 27 October 00:00, 202 have no capture and 58 have no complete pair despite capture. Of 125 complete, 43 arrived within one hour. Last complete close 10 December 08:00 UTC. The longest run remains 5/194 for S0. Loss of first observation at the frozen start cannot be repaired by historical imports.
* The [source-only chain](../../reports/strat01/prospective-shadow-source-only-v1/) verifies through the last event with two observations, eleven missed slots, no paired observations, no fills, zero qualified days and unknown PnL. Historical data, a registration and passing CI provide no paper credit.

## From input to account

| Component and test | Result and boundary |
|---|---|
| `connectors.load_backtest_data`, `parse_ohlcv`, `data.parse_csv` · `test_operations` | A single CSV snapshot supplies bars and digest. Reject duplicate columns, malformed widths, duplicate forming bars, inconsistent markets, cutoffs or raw replay. CSV alone is `UNVERIFIED_CSV`. Optional sidecar reconciliation checks consistency only. |
| `strategies.Strategy.signal` → `engine.Engine.step` · `test_engine` | A completed history sets the next target. Prior liquidity and next open plus directional slippage model historical fills. Paper uses a newly observed close as a proxy. Neither establishes an executable trade. |
| `risk.Risk.update/check` and `accounting.Portfolio.buy/sell/failed_attempt` · `test_engine`, `test_review_regressions` | Simulated cash and inventory include commission and gas. Slippage is in fill price. Failed attempts debit gas once. Partial exits retain units. A stop can be exceeded. The MVP uses 3% daily loss and 10% drawdown. Separate studies use an 8% soft lock. |
| `paper.paper_step`, `record_fault`, `Engine.restore` · `test_operations` | Stale, missed, reordered, revised or late bars halt. Grace for a new 4h bar is 90 seconds. Reject duplicate journal keys before writing. Retrying the same fault now records one halt instead of three. Never backfill trades. |
| `metrics.summarize/calendar_metrics`, `validation.buy_hold`, `scripts/run_research.py` · `test_engine`, `test_review_regressions` | Synthetic equity 100 → 120 at the reference → 100 at close triggered the stop but previously reported 0% drawdown. Report and replay now give 16.6667%. Close-only DD remains separate. All 24 scenarios ran on a synthetic 120-bar grid. New runs require an empty output directory, default `runtime/backtest-rerun`. |

The engine and paper runtime fingerprints change. Preserve old journals, registrations and faults. Require technical review and a new experiment ID before any new run. The separate source-only protocol stays unchanged. No activation.

**Spot settlement.** `scripts/strat01_spot_settlement_cost_intake.py` (`leg` and `analyze`) checks multi-fill quantities, base/quote fees and account balances. Deduct fees in their own asset. Compare spread and signed execution differences against reference prices without charging either twice. Keep unsold inventory and unverified ancillary costs explicit. The synthetic checks in `test_strat01_spot_settlement_cost_intake` and `test_toobit_spot_evidence` cannot establish a full population of rejections, cancellations, partial fills, latency or actual costs. No verified Toobit statement, account eligibility, quotes or attempt ledger was found. Base network costs and Coinbase signals cannot fill those gaps.

## Historical accounts

The [manifest](../../reports/backtests/manifest.json) covers 999 Base WETH/USDC four-hour bars from 29 April 12:00 to 13 October 00:00 UTC exclusive. The pinned input CSV is absent. Reproduced saved ledger arithmetic, without regenerating signals from unavailable prices. 75 pinned inputs, 104 checks, zero failures. Eight of 24 overlapping original cases gained, at most 20 closes. Six of 18 separate stateful accounts gained. Sixteen native selections are summary comparisons only. Do not pool accounts.

[Fixed parameters](../../configs/preregistered_strategies.json) are SMA 12/48, momentum 12 with 2% entry and 0% exit, and 24-bar reversion at z = −1.5 with exit at zero. Expanding folds start at 399, 599 and 799. The last 200 bars are reused for cost tests. Assumptions per fill are 5 bps commission, 10 bps slippage and $0.01 gas at 1×. The table shows whole-account totals starting 9 September 16:00 UTC, archived close-only DD and 33 full UTC days from 10 September to 13 October exclusive.

| Strategy / راهبرد | Case / هزینه | Net % | Geom. %/day | DD % | PF | Sharpe | Closed / بسته |
|---|---|---:|---:|---:|---:|---:|---:|
| Trend | 1× | −2.444309 | −0.068021 | 2.4443 | 0.0883 | −4.2395 | 6 |
| Momentum | 1× | −1.846313 | −0.056456 | 2.6857 | 0.5150 | −3.5238 | 6 |
| Mean reversion | 1× | +0.142732 | +0.004789 | 1.4295 | 1.1802 | 0.3572 | 4 |
| Trend | 2× | −2.918325 | −0.081563 | 2.9183 | 0.0508 | −4.9509 | 6 |
| Momentum | 2× | −2.362915 | −0.072437 | 3.0039 | 0.4079 | −4.4406 | 6 |
| Mean reversion | 2× | −0.177705 | −0.003711 | 1.5941 | 0.8130 | −0.2346 | 4 |

Cash returned 0%. The $20 buy-and-hold allocation marked open after entry cost returned −0.404795% and −0.444371%. Missing pre-fill and intrabar marks leave those drawdowns unknown. Net daily growth is `(end/start)^(1/N) − 1` on contiguous midnight marks, with idle days and marked inventory, without external flows or resets. Partial days are excluded. Gaps and observed paper paths yield no historical daily estimate. Sharpe uses simple daily mean divided by sample SD times √365 with zero risk-free rate and at least 30 days. Independent decimal endpoint and daily calculations agreed across 24 paths within 1e−10 percentage points for growth and 1e−9 for defined Sharpe.

The [separate geometric check](../../scripts/strat01_geometric_robustness.py) passed 0/9. Mean reversion lower bounds were −0.090569% and −0.096088% per day (7-day circular blocks, 20,000 draws, one-sided 0.05/9). Archived partial-day bootstrap figures stay labeled. The [wider research inventory](mission03_quant_research_20261108.md) includes S0/ATR, clocks, wallet, payoff and rotation families. [PR #111](../../reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json) scored 471 Coinbase events. Risk-locked accounts closed only 20/19/18 cycles at low/mid/heavy modeled cost.

**Next validation.** No independent holdout remains verified. Before seeing a new window, freeze venue, candidate, parameters, observation deadline, feasible delayed execution, rolling splits, excluded gaps and comparison count. Reserve a final untouched period. Reject if either ordinary or stressed net growth or its dependence- and multiplicity-adjusted lower bound is nonpositive. Compare cash and matched holding throughout. Require actual all-in costs, PF ≥1.5, DD ≤10%, ≥100 independent closed cycles (H3 ≥200) and ≥90 qualified prospective days (H4 ≥180). H1 needs wallet basis and timing. H2 may confirm or veto frozen S0. No daily quota or guaranteed return.

## Reproduction

The commands below exited 0 on Linux Python 3.12. The previous verifier failed with exit 1 when `python` was missing despite `python3`. It now reuses the active interpreter. Focused 65 passed. Full suite 2,255 passed, zero failed, four skipped. Three skipped family tests passed on Windows. The frozen period integration still lacks the pinned external research engine. The timestamped receipt requires a fresh path.

Separate local compatibility check with open PRs [#112](https://github.com/DashSaman/Arz/pull/112) `7661e2e`, [#113](https://github.com/DashSaman/Arz/pull/113) `c733e02`, [#114](https://github.com/DashSaman/Arz/pull/114) `2e363f3` and [#115](https://github.com/DashSaman/Arz/pull/115) `5b6cd59` used their disjoint files except restart notes. 2,292 passed, zero failed, four skipped. This includes duplicate fee receipt rejection and the gap inventory from #112. These changes remain outside the standalone branch and reviewed main.

| SHA-256 | Input / ورودی |
|---|---|
| `98940d7c82787ea0afb283b73677507c6d45ad20ad786e1e12de4552ca1937d4` | `reports/strat01/forward` (canonical filename + digest) |
| `283346087387fac0d312971e8c408c16d184212efe1458e06b692d0daf351e30` | `reports/backtests/manifest.json` → 999 × 4h CSV (absent / غایب) |
| `8cfb8c9549c1be7a84e6fc282c14af7c02d6ea21986d5f1b5faeb750ac548fb4` | `configs/research.json` |
| `3e8b078dcceeb291480623bb5a0b3fb137fc7e52f2e74643b7213af320607a39` | `configs/preregistered_strategies.json` |
| `25d5ccf029171ba16b7b87ce697110cabd53d4cb3fa8d43c3edf8ada9a2f502c` | `reports/backtests/summary.csv` |
| `85d3e7bd9941ccdcf58cba8391dd482296421485ec494b7e9cd3452156d83af7` | `reports/strat01/2026-11-01-stateful-causal/stateful-historical-ledgers.zip` |
| `c1e403d46a8271c03956528078b4489396b36e929cfb057de78d468159c9fbdc` | `scripts/verify_strat01_saved_quant.py` |

```sh
export PYTHONPATH=src:.
out=$(mktemp -d)
echo "$out"
python3 scripts/verify_research_control.py
python3 scripts/strat01_retained_archive_coverage.py > "$out/coverage.json"
python3 scripts/strat01_prospective_shadow_ledger.py verify --root reports/strat01/prospective-shadow-source-only-v1 --source-dir reports/strat01/forward --audit-dir reports/strat01/audits
python3 scripts/verify_strat01_saved_quant.py --output "$out/accounts.json"
python3 scripts/strat01_geometric_robustness.py --output "$out/growth.json"
python3 scripts/compound_audit.py --csv data/SYNTHETIC_example_daily_returns.csv --initial 100
python3 -m unittest tests.test_engine tests.test_operations tests.test_core tests.test_review_regressions tests.test_verify_strat01_saved_quant -q
PYTHONPATH=src python3 -m unittest discover -s tests -q
```
