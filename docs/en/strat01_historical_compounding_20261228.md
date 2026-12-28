# Historical compounding replay — 2026-12-28

**Research only / financial NO-GO / live disabled / authorized capital $0.**
This is a new independent offline diagnostic, not a promotion of old holdouts.
It uses four fixed candle-only rules: three baseline thresholds registered October 13
and the positive 12-bar rotation described in the November 8 draft. The rules
are adapted to one shared account (never simultaneous separate $100 accounts).
No optimization, model selection, training or claimed unseen holdout was performed.

## Inputs and causal protocol
The frozen specification is
`research/strat01/2026-12-28-historical-compounding-protocol.json`.
Accept CSV `asset,ts,open,high,low,close` with integer UTC seconds at 4h
bar opens, ordered independently per market; exact SHA256 is checked against
a strict manifest. In CEX_PROXY mode, WETH/cbBTC names are aliases for
ETHUSDT/BTCUSDT, not the actual wrapped assets. Missing/duplicate/nonfinite,
misaligned or uncompleted bars are never imputed. Each scoring window
requires 194 contiguous synchronized warmup bars plus every scoring bar.
Report every fixed window and every failure/skip. The LONGEST window is chosen
solely from timestamps (longest shared uninterrupted grid, earliest tie,
discard warmup then round to complete UTC days). The fixed early period and
timestamp rule were registered after coverage inspection only, before
strategy-performance results. Overlap does not generate independent evidence.

Signals consume preceding completed closes only. The next open is a
**price proxy** at the same timestamp boundary, not a verified executable quote
after 60 seconds. No same-open buy and sell; exit before any subsequent entry.
Marks include hypothetical exit costs while holding, not fictitious sell fills.
No intrabar stop fills. The account is initially $100, with up to 25% of cash
and a $25 all-in maximum per buy, and $10 cash floor. The $25 cap is the earlier
research limit, not a verified current $20 route quote or funding authorization.
The position fraction/limit mean gains and losses affect subsequent sizing,
but absolute exposure is capped rather than extrapolated indefinitely.
A 10% observed open/close drawdown triggers permanent no-reentry and
next-open risk exit; gaps/intrabar prices can produce losses beyond 10%.
No leverage, martingale, auto funding or wallet/network writes.

All cost models are reused **assumptions**, charged to each buy and sell:
0.15% + $0.01; 0.30% + $0.02; 0.30% + $0.05. They do not authenticate DEX
L1/L2/operator gas, failed approvals, spread, price impact, route MEV,
latency or any size-specific quote. Separate delay/outage replay using
actual quotes and verified fees is still missing.
Cash is a zero-return benchmark; underlying price changes classify regimes
descriptively, not as a risk/cost-matched buy-and-hold benchmark.

For n UTC days, whole-account geometric net growth is
`(final_exit_cost_adjusted_equity/100)^(1/n)-1`. Every complete UTC day,
including all no-trade days, counts. Realized closed-cycle PF is total winning
net PnL divided by absolute losing net PnL (null if no losses); open ending
position is not counted as closed. A deterministic 7-day circular block
bootstrap (20,000 draws) reports descriptive nominal and Bonferroni-adjusted
lower-tail percentiles across 180 prespecified comparisons including skips.
This is not a valid prospective-significance guarantee: extreme-tail
precision is limited, regimes are nonstationary, and windows overlap.
No claim of independent cycles is made, even when count exceeds 100.

## Reproducibility
```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_historical_compounding.py
python scripts/strat01_historical_compounding.py --csv PATH_TO_PAIRED_4H_CSV \
  --manifest PATH_TO_STRICT_MANIFEST --out NEW_REPORT.json
```
The report contains implementation and manifest hashes, all outcomes including
skips, and a hash of each accounting path's daily marks. Input source bytes
and detailed per-trade price ledgers need not be redistributed. Existing
reports are not overwritten. Test fixtures are engineered solely for software
regression checks and never evidence of profit. See the run report and pinned
source provenance for actual data integrity, coverage and methodological limits.

A positive historical result cannot qualify funding. Verified executable
quotes/full costs, an independently locked untouched OOS cohort,
independence-aware evidence, and 90 real prospective paper days are still
necessary. The tool has no authority to approve deployment.

## Actual pinned-mirror result

Input: 18,371 synchronized 4h BTCUSDT and ETHUSDT pairs from a public
third-party source labeled Binance OHLCV, with Git blobs and SHA256
checked; naive timestamps were interpreted as UTC. Upstream venue
authenticity and timestamp convention are not attested by that archive.
No raw prices redistributed. Shared gaps and the truncated 2026 endpoint
mean only 7 of 15 predeclared windows are eligible: 84 completed,
96 explicitly skipped. Full years 2018, 2019, 2020 and the complete 2026
windows were not backtested under the frozen coverage rule.

Longest complete timestamp-only score: **2020-03-23 to 2026-01-06,
2,115 calendar days**, simulated total account net return and daily
geometric return (each percentage after modeled costs):

| Frozen candidate | Mid total | 2x mid total | Stress total | Mid daily | Stress daily |
|---|---:|---:|---:|---:|---:|
| Trend | +67.15% | +62.38% | +59.18% | +0.02429% | +0.02198% |
| Momentum | +33.38% | +23.29% | +16.40% | +0.01362% | +0.00718% |
| Mean reversion | +2.04% | -2.12% | -3.96% | +0.00096% | -0.00191% |
| Rotation | +30.98% | -1.67% | -8.08% | +0.01276% | -0.00399% |

These positive and negative examples are **not a strategy ranking or
selection**. All 12 longest-period modeled cases exceeded the 10% observed
drawdown threshold; the long-history trend mid/stress had 79/71 closed
cycles, drawdown 10.04%/10.18%, and adjusted descriptive daily lower
bounds -0.00914%/-0.01077%. 2022 bear-year returns for all four candidates
and both mid/stress are negative (approximately -9.65% to -10.77% total).
Across 84 completed cases: 34 positive total/daily geometric returns,
13 with >=100 closed cycles (not independently established), 11 with
PF >=1.5, 11 with observed drawdown <=10%, and **zero** with positive
Bonferroni-adjusted descriptive lower bound or all numeric thresholds
passed. Of the 28 window-strategy pairs, only 7 are positive in both
mid and stress models. Consequently **NO-GO** remains correct.
The 12 synthetic method tests passed; the actual run completed in
17.697 seconds. See `cex_summary.json` and `cex_attempts.json` for hashes and all runs.
