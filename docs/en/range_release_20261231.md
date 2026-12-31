# Range breakout on six Binance Spot pairs | 31 December 2026

**Reject V1 for qualification.** Of the two trades in the reserved sample, the entire gain came from TRX. The simulated account locked on day four. The uninterrupted path also locked and ended below a capped TRX holding. Every corrected lower bound is negative. Financial NO-GO, live trading DISABLED, authorized capital zero. Real net P&L and Toobit settlement costs remain unknown.

## One frozen question

Could a high after a quiet 48 hours persist when quote turnover rises, with a trailing exit? [ARZ-SPOT-RANGE-RELEASE-20261231-V1](../../research/strat01/2026-12-31-range-release.json) was registered in `bf7e277` before the first archive request. [Implementation](../../scripts/strat01_range_release.py) and [tests](../../tests/test_strat01_range_release.py) were frozen in `20f79e7` before development scoring and reserved acquisition. [Pins](../../research/strat01/2026-12-31-range-release-pins.json) in `ae65fc5` bound the development output and all inputs before reserved scoring. No fit or second selection. Supplemental work on PR #118, separate from main `66d9c51` and its later Base observation.

- [Binance Spot hourly archives](https://github.com/binance/binance-public-data#klines), January 2024 through November 2026. All 210 monthly ZIPs matched published checksums, 25,560 contiguous bars per pair, 153,360 total. Require UTC boundaries, matching close times, positive volume and trades, consistent prices and flow. Normalize milliseconds and the 2025 switch to microseconds. No gaps filled. First receipt metadata and raw inputs stay private. Current [symbol filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) approximate basic quantity and notional limits. They cannot establish historical fills or fees. No prior use of these exact pairs was found in the inspected checkout. Selection of surviving pairs and shared calendar periods still limit independence.
- January 2024 warms the indicators. Development covers February–November 2024. The reserved account starts 1 December 2024 and runs through 30 November 2026 UTC. The continuous account starts 1 February 2024 and carries risk, cash and positions across the split. All start with 100 simulated USDT. The two five-month and four six-month slices use shared daily marks with no resets. No pooling of overlapping results.
- At four-hour UTC boundaries require the prior 48-hour high/low ratio at or below the median of seven earlier disjoint ratios, then a four-hour close above that high with turnover at least 1.5 times the median of 14 prior matching slots. Rank by proportional breakout, then symbol. Enter at the open after one full hour. Exit after a close below the preceding 12-hour low or risk breach with the same delay, or at the 72-hour deadline. No forced terminal sale.
- One long, sized by prior volatility. Debit at most 20 USDT and 20% of cash. The 10 USDT reserve leaves a 10 USDT wallet entirely in cash. Check sale headroom at a 10% price drop, lot sizes, previous-hour liquidity, entry budgets and 25 USDT per fill. Retry constrained exits. Mark net liquidation at hourly high, low and close in that conservative order. Intrabar sequence and executable prices are unknown. A 3% daily loss or 8% peak drawdown permanently blocks entries. A delayed exit can lose more.
- Per leg, model 2 bp half-spread, 3 bp impact and 5 bp slippage in price once, plus a rounded-up 10 bp quote fee. Double all for stress. No DEX costs. Decompose the actual simulated fills in each row, allowing sizes to change between scenarios. Cash stays at 100. For each passive account spend at most 20 at the second open, retain cash and mark net of sale costs at the last close.

## Whole-account results

Amounts in USDT. Daily growth is `(end / 100) ** (1 / days) - 1` with no flows and all idle days. PF divides total positive net cycles by absolute total losses. Sharpe uses simple daily returns, zero risk-free rate, sample deviation and √365. Lower bounds transform daily log growth back after circular 7- and 30-day block resampling, 20,000 draws, seed 20261228, one-sided tail 0.05/280 (268 prior plus 12). The thin tail and clustered trades limit inference.

| Path | Days | End | Total | Daily growth | Wins/closed | PF | DD | Sharpe | Lower 7 | Lower 30 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Development 1× | 304 | 108.271134 | 8.271% | 0.026144% | 30/65 | 1.803 | 4.285% | 1.651 | -0.030074% | -0.024676% |
| Development 2× | 304 | 104.634643 | 4.635% | 0.014904% | 28/65 | 1.379 | 5.781% | 0.937 | -0.043453% | -0.035895% |
| Reserved 1× | 730 | 112.164465 | 12.164% | 0.015727% | 1/2 | 36.151 | 5.888% | 0.537 | -0.015617% | -0.010564% |
| Reserved 2× | 730 | 112.026804 | 12.027% | 0.015558% | 1/2 | 32.802 | 5.876% | 0.533 | -0.015715% | -0.010538% |
| Continuous 1× | 1034 | 120.435599 | 20.436% | 0.017985% | 31/67 | 2.919 | 5.501% | 0.717 | -0.009999% | -0.007363% |
| Continuous 2× | 1034 | 116.661446 | 16.661% | 0.014905% | 29/67 | 2.321 | 5.781% | 0.587 | -0.013855% | -0.011255% |

| Path | Gross move | Commission | Execution penalty | Net |
| --- | --- | --- | --- | --- |
| Development 1× | 11.87345800 | 1.80115660 | 1.801167846 | 8.271133554 |
| Development 2× | 11.80707800 | 3.58619429 | 3.586240892 | 4.634642818 |
| Reserved 1× | 12.28787000 | 0.06169631 | 0.061708570 | 12.164465120 |
| Reserved 2× | 12.27336000 | 0.12325366 | 0.123302720 | 12.026803620 |
| Continuous 1× | 24.16132800 | 1.86285291 | 1.862876416 | 20.435598674 |
| Continuous 2× | 24.08043800 | 3.70944795 | 3.709543612 | 16.661446438 |

| Hold | ATOM | AVAX | BCH | DOT | ETC | TRX |
| --- | --- | --- | --- | --- | --- | --- |
| Development 1× | 98.678 | 106.963 | 124.665 | 106.666 | 106.893 | 116.180 |
| Development 2× | 98.607 | 106.869 | 124.536 | 106.572 | 106.800 | 116.031 |
| Reserved 1× | 82.811 | 83.189 | 88.351 | 81.485 | 83.622 | 108.522 |
| Reserved 2× | 82.839 | 83.144 | 88.295 | 81.524 | 83.575 | 108.408 |
| Continuous 1× | 82.613 | 84.074 | 98.122 | 82.029 | 84.855 | 131.734 |
| Continuous 2× | 82.648 | 84.026 | 98.046 | 81.985 | 84.806 | 131.519 |

| Path | Panel returns in time order |
| --- | --- |
| Development 1× | -1.528% / 9.951% |
| Development 2× | -3.402% / 8.320% |
| Reserved 1× | 12.164% / 0.000% / 0.000% / 0.000% |
| Reserved 2× | 12.027% / 0.000% / 0.000% / 0.000% |
| Continuous 1× | -1.528% / 9.951% / 11.235% / 0.000% / 0.000% / 0.000% |
| Continuous 2× | -3.402% / 8.320% / 11.494% / 0.000% / 0.000% / 0.000% |

## Why a large PF failed

The reserved path had 260 ranked signals, five fills, two closed cycles and no residual inventory under each cost. ATOM lost 0.34606422 / 0.37817907 and TRX gained 12.51052934 / 12.40498269. With fixed fills, removing the sole winner leaves the ATOM loss. A PF based on a single loss is unstable.

At 1×, 77.4 TRX plus 83.09596945 cash marked at 116.57407267 at the start of 4 December 2024. The previous close was 0.4334. The daily floor was 113.07685049. The 00:00 UTC low of 0.3883 left 113.09031066, then the 01:00 low of 0.3687 left 111.57630322 (−4.2872%). The model recorded the breach at 01:59:59 UTC. It sold 64 and 13.4 TRX at 03:00 and 04:00 against references 0.3737 and 0.3888. At 2×, 111.43881267 also breached 112.92753331. Both accounts then held cash for 726 full days. All 253 later signals remained ineligible.

The continuous paths had 404 signals each, 135 fills, one below-minimum rejection and 67 closes. Median cycle P&L was −0.00717437 / −0.07973814. Subtracting the largest win at fixed fills leaves +7.925069334 / +4.256463748, a diagnostic only. Both paths locked on the same bar. None of these historical days qualifies prospectively.

## Reproduce without network access

From the repository under Linux with Python 3.12 and retained private directory `../Arz-Spot-Range-20261231`. The two comparisons require byte-identical output. The last four commands use local audit and display files outside Git. A separate Decimal calculation on ZIP rows checked signal selection, fills, daily marks and cycles across all six paths. The stop check independently reconstructed the threshold. The simulator also reconciles with `arz.accounting.Portfolio`.

```bash
set -e
export PYTHONPATH=src:.
p=../Arz-Spot-Range-20261231
out=$(mktemp -d)
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_range_release tests.test_strat01_binance_holdout tests.test_strat01_scalp_transfer tests.test_strat01_spot_scalp tests.test_strat01_forward_four_hours tests.test_risk_numeric_guards -q
python3 scripts/strat01_range_release.py --private-inputs "$p" --index-sha256 4f4f54abc32d0598feb615bebbdd8091990397e657b8763aa00bc517f03e94cf --out "$out/development.json"
python3 scripts/strat01_range_release.py --final --private-inputs "$p" --index-sha256 b34baa8485ee5d26d7d007b9657c7ede8546d4792c1edf2c0e3cbe9ad727349a --out "$out/final.json"
sha256sum "$out/development.json" "$out/final.json"
cmp "$out/development.json" "$p/development.json"
cmp "$out/final.json" "$p/final.json"
python3 "$p/independent.py" development
python3 "$p/independent.py" final
python3 "$p/verify_stop.py"
python3 "$p/review.py"
```

| SHA-256 | File |
| --- | --- |
| `6be10e4efc1e11c8234ec82995ad8bdf35a646315fb0e7ae0148a2cc25879cf1` | `2026-12-31-range-release.json` |
| `009f4ecb5274262eb57a9126291a31679c926d65b6b10ec1292b901d77aa693d` | `strat01_range_release.py` |
| `749c40f031d0fb9fb27c7922a303f48912112186488fc1998aeb1b96a33787dd` | `2026-12-31-range-release-pins.json` |
| `4f4f54abc32d0598feb615bebbdd8091990397e657b8763aa00bc517f03e94cf` | `first.json` |
| `b34baa8485ee5d26d7d007b9657c7ede8546d4792c1edf2c0e3cbe9ad727349a` | `reserved.json` |
| `c8667e28cd1cdc0f48bcd49359bd02c3b265998dbf4b4ad2af77a5d3e02e17a5` | `development.json` |
| `6fefb1d8e1319a81699c8376d4b7869f81b93762a4c4dccc2a2025424609ecc6` | `final.json` |

Exit 0 for control (38 evidence records), 58 focused tests, both replays, comparisons and private checks. The original missing-module test failed before implementation. The full offline suite ran 2,368 tests with 2,364 passed, zero failures and four skipped. Three skips passed separately on Windows. The remaining historical test requires its locked dependencies. The private `Arz-range-review-fa.html` passed 24 headless browser cases across four widths, including the first-week view and fill ledger. `Arz-range-fills.csv` and `Arz-range-daily.csv` retain all paths.

### Windows replay

From the checkout with the retained private files run `python ../Arz-Spot-Range-20261231/replay.py`. It creates a fresh temporary directory. On Python 3.12.10 for Windows this exited 0. Development matched Linux byte for byte. The final Windows SHA-256 was `8663fbb39a7a2a0672d51215d8439e082fcac0fef45ea0666ba6fbb058d04c1c`. Exactly four corrected daily lower bounds differed by one adjacent floating-point value from Linux 3.12.3 (continuous 7-day at both costs, reserved 7-day at 1× and 30-day at 2×). All other fields matched, including fills, balances and decisions. The local check requires a known digest and rejects additional differences. No evidence was overwritten.

## Next evidence

Retire V1. Preserve the lock, journal and spent samples. Require a distinct hypothesis, technical review and new ID before any separately authorized experiment. Reserve previously unused same-venue data and independently verify executable quotes, settlement, fees and balances. At both cost levels on both required paths demand positive growth, outperformance of cash and every hold, at least 100 closes, PF ≥1.5, drawdown ≤10%, no lock or unresolved position and positive corrected bounds for both blocks. At least 90 qualified prospective days remain necessary. No new paper or live experiment is active. A Binance result cannot be attributed to Toobit or Base.
