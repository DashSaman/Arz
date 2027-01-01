# Does selling in stages improve returns on liquid pairs?

1 January 2027 Tehran · STRAT-01 · [فارسی](../fa/liquidity_rotation_20270101.md) · PR #118, separate from main `66d9c51`.

**Reject the strategy.** No account passed among 84 historical comparisons or 14 later safety diagnostics. Fifteen of the 84 ended above cash, including duplicate paths. None had both corrected lower bounds above zero. Live trading DISABLED, zero authorized capital, zero valid prospective days. Actual profit and execution costs remain unknown.

## What was tested

[Plan](../../research/strat01/2027-01-01-liquidity-rotation.json) `7fcbcc3` preceded acquisition. We froze the engine at `235cf97`, [sealed the original scores](../../research/strat01/2027-01-01-liquidity-rotation-pins.json) at `efc05fc` and then scored the second group once. All seven fast/whole controls matched the earlier account histories including fills, fees, signals, daily marks and locks.

- Original group AAVE, ALGO, FIL, GRT, ICP and VET against USDT. June 2023 through November 2026, 1,279 days. With May warm-up, 188,640 hourly bars.
- Transfer group ARB, HBAR, INJ, NEAR, SUI and UNI against USDT. December 2024 through November 2026, 730 days. With November 2024 warm-up, 109,440 bars from 150 newly retrieved [Binance Spot archives with checksums](https://github.com/binance/binance-public-data#checksum). No gaps, duplicates, untraded hours or substitutions. Overlapping dates, prior views at other frequencies, related assets and current survivor filters limit inference. This is exploratory evidence.

Every six hours the original residual-volatility filter requires at least two distinct qualifying scores. Fast selects the strongest expansion. Liquid ranks by the smaller of last closed hourly turnover and median turnover at the corresponding pre-exit hour over 14 prior days. It changed 425/805 and 245/456 selections. Turnover cannot establish book depth.

Each selector runs with whole exit at 12 hours, capacity-limited reductions from 12 hours, or staged exit. Staged attempts up to half at hour six once, leaves room for a 10% price fall on the remainder and uses reductions from hour 12. Minimum order, lot, fee rounding and prior-hour volume limits apply. A partial sale never closes a cycle. No overlapping purchases or forced final fill.

One continuous 100 USDT account per path reserves 10 and deploys at most 20 USDT and 20% of cash. A 10 USDT account has no spendable balance under this rule. Net marks include open positions and idle days. Hourly high, low and close are evaluated in that assumed order. Daily loss of 3% or peak drawdown of 8% stops purchases permanently and accelerates exit. The original ordinary account stopped on 23 June 2026 UTC.

Each side models 10 bp commission plus 2 bp half-spread, 3 bp impact and 5 bp slippage in price once. Q charges USDT, B charges base on buys and USDT on sales. Base dust gets no sale credit. 1 and 2 mean normal and doubled costs. Three Q1 diagnostics change the one-hour delay to two hours, the turnover cap from 1,000 to 1 ppm, or both. Rejected orders incur no modeled fill fee. Historical rules, actual fees, failed-order charges, latency and fills remain unverified. No Base gas or Toobit inference.

## Whole-account results

| Liquid/staged | Original | Transfer |
|---|---:|---:|
| Final USDT Q1 / Q2 | 94.3088 / 92.3236 | 96.7778 / 92.8696 |
| Final USDT B1 / B2 | 92.6526 / 92.1969 | 91.9580 / 91.8615 |
| Delay / thin / both | 93.9870 / 99.7496 / 95.2541 | 93.1523 / 97.8917 / 100.4342 |
| Q1 total / geometric daily | −5.6912% / −0.004581% | −3.2222% / −0.004487% |
| Closed / staged sales / skipped stages | 341 / 161 / 180 | 214 / 79 / 135 |
| PF / max drawdown / Sharpe | 0.870 / 8.02% / −0.495 | 0.895 / 6.65% / −0.396 |
| Gross − commission − adverse price, USDT | 9.23491 − 7.46304 − 7.46305 | 5.32866 − 4.27543 − 4.27543 |
| Lower daily growth, 7 / 30 days | −0.02268% / −0.02612% | −0.03722% / −0.03158% |
| Cash / best passive, capped at 20 with no volume cap | 100 / AAVE 109.9538 | 100 / NEAR 89.2306 |
| Fast/whole, fast/staged, liquid/whole | 96.6469, 96.7488, 93.8314 | 105.4659, 103.0260, 97.6324 |

Unless specified, metrics use Q1. Staging added 0.4775 USDT to liquid on the first group and lost 0.8546 on the second. Transfer Q1 half-year returns without resets were −0.677%, +0.242%, −0.982% and −1.834%. Even fast/whole at 105.4659 had PF 1.174, negative lower bounds and only 96.8313 under Q2.

Growth uses (end/100)^(1/calendar days) − 1. Sharpe uses daily simple mean divided by sample standard deviation times √365 at zero risk-free rate. Daily log returns use 7- and 30-day circular block bootstrap, 50,000 draws, seed 20261228 and one-sided 0.05/1162 (994 prior plus 168 new comparisons). The tail has only two draws of resolution. Every case must beat cash and all passive controls, with positive growth and both lower bounds, ≥100 closes, PF ≥1.5, drawdown ≤10%, no lock and no open position. Q1/Q2 must also beat the three attribution controls in both groups.

## Stranded inventory

Four original paths ended open. Under thin trading and two-hour delay, a partial exit stranded 0.83 FIL in liquid/staged. Of 16,639 later hours, seven met the order minimum and 1,795 met the volume cap. None met both. The final 95.2541 includes 0.4358 of inventory. The [post hoc check](../../research/strat01/2027-01-01-liquidity-exit-safety.json) was registered at `b0bc72b` and implemented at `6efafd7`. It shrinks or defers any reduction that would breach the 10% remainder buffer. All 1.70 FIL sold after 38 hours. That path closed 18 cycles instead of 14 and ended at 99.8049. No open positions remained in 14 diagnostics, with unchanged Q1/Q2 balances and no passes (denominator 1190). This cannot guarantee future exits. Preserve both results. Before any new experiment require technical review, a new identifier, independent venue-specific depth, fees and timestamped execution evidence. At least 90 qualifying prospective days remain necessary. Nothing was activated.

## Reproduction and SHA-256

From the repository with retained sibling inputs and Python 3.12, use a fresh output directory. The four runs and report exited 0. The current engine reproduces the first two ledgers with only the implementation hash changed (replay hashes below). The separate Decimal checker reads the four original receipts and reconciled 26,223 simulated fills across 98 accounts, including daily marks and compounding. The bilingual report at `7b530ef` reads only sealed files. The browser check covered 98 views and a 390 px layout offline. Repository-only tests ran on Ubuntu 24.04 with exit 0. Targeted 55 passed. Full suite 2,448 passed, zero failures, four upstream dependency skips. Three of these passed separately on Windows. Research control and repository checks passed.

~~~powershell
$env:PYTHONPATH = 'src;.'
$dir = '../Arz-Spot-Liquidity-20270101'
New-Item -ItemType Directory "$dir/new"
python scripts/strat01_liquidity_rotation.py --workers 5 --known ../Arz-Spot-Participation-20261231 --early ../Arz-Spot-Rotation-20261231 --out ../Arz-Spot-Liquidity-20270101/new/legacy.json
python scripts/strat01_liquidity_rotation.py --workers 5 --transfer ../Arz-Spot-Liquidity-20270101 --index-sha256 0fb3d23c0cc95cbabd82930da19d3cd433e9e10721b8284a5b9985949f824847 --out ../Arz-Spot-Liquidity-20270101/new/transfer-result.json
python scripts/strat01_liquidity_rotation.py --workers 5 --known ../Arz-Spot-Participation-20261231 --early ../Arz-Spot-Rotation-20261231 --exit-safety --out ../Arz-Spot-Liquidity-20270101/new/guard-legacy.json
python scripts/strat01_liquidity_rotation.py --workers 5 --transfer ../Arz-Spot-Liquidity-20270101 --index-sha256 0fb3d23c0cc95cbabd82930da19d3cd433e9e10721b8284a5b9985949f824847 --exit-safety --out ../Arz-Spot-Liquidity-20270101/new/guard-transfer.json
python scripts/strat01_liquidity_report.py --results "$dir/new" --out "$dir/new/review"
python "$dir/verify_accounts.py" legacy
python "$dir/verify_accounts.py" transfer
python "$dir/verify_accounts.py" legacy guard
python "$dir/verify_accounts.py" transfer guard
~~~

~~~bash
export PYTHONPATH=src:.
python scripts/verify_research_control.py
python -m unittest tests.test_strat01_liquidity_report tests.test_strat01_liquidity_rotation tests.test_strat01_rotation_review tests.test_strat01_residual_rotation tests.test_strat01_participation -q
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python scripts/verify_repository.py --output-dir ../liquidity-receipt
~~~

~~~text
2027-01-01-liquidity-rotation.json        a15d54ae9165b7fa17f7239680a023eda6c3bee488233393036dd8c65d653497
2027-01-01-liquidity-exit-safety.json     1fb9a9795fa538184cd97c1db7c590406756315f7a226ef0991197d3a76d6836
early.json                               46226b145d1d3357679bb493fd726358f679c8846ed5abdb7440852d376b0a6d
reserved.json                            f074608a6ddff30834762bd6769a26d32c8e126932b4e21888a6678c372bcaec
transfer.json                            0fb3d23c0cc95cbabd82930da19d3cd433e9e10721b8284a5b9985949f824847
filters.json                             dfd56e52ebba2a0f7e98c066fbf47ef33de8cba6695a8bd2d7580678d0964c5a
legacy.json                              888412ce64523c50b6945c63751f6d445f65a9bee3368e0520755a2131e05bf3
transfer-result.json                     1f55501cf00763b60073960e3b01108abb9c67417d2f32938a294459dc56ae12
guard-legacy.json                        4120a834ea0bd3fb256e343d524032e7d913eb585d0952b4d4db035c857dbb2a
guard-transfer.json                      8158557f6f88fcd9ba56e51c1cac29366ed187c07ff80ba975ef8d908f64b0e7
replay-legacy.json                       a88b3bd91226f34eaf37bee71c15287e36e187c72e0dce41266654689cde62a2
replay-transfer.json                     1fb88d4a28ae65710097bdbbde9632aeaa9e4fd0e51d8f0153dbb5e8dfd15ef4
verify_accounts.py                       add6d680e74665df2bebb873eb3c606a34090724ac6064b0ce2bcfbc3f34b15c
Arz-Liquidity.html                       0b9e60678bcb51cbdb87c23cc4c26f2a8e5e0b8255c099c99f56893d005af2f4
accounts.csv                             a05b43967360e119096509d66d606ddc94a432d372a0e4149768edc8aba0874c
fills.csv                                6cb14d53d4c9c82af21569b15e3a12bbe1b277055070468caa9454570b958d1a
~~~
