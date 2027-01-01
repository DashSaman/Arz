# Does stronger asset-specific volatility help? 31 December 2026

[فارسی](../fa/residual_rotation_20261231.md) · [Protocol](../../research/strat01/2026-12-31-residual-rotation.json) · [Receipts and exit diagnostic](../../research/strat01/2026-12-31-residual-rotation-pins.json)

**Reject.** The largest expansion beat the smallest on the continuous ordinary quote account, but lost 3.3531% of equity and locked. It also lost to the control in the newly obtained earlier sample. All 30 paths failed. Real costs and profit remain unknown. Zero qualified days, no authorized capital, live DISABLED, financial NO-GO.

## Design and scope

- `ARZ-SPOT-RESIDUAL-ROTATION-20261231-V1`, unmerged PR #118, reference main `66d9c51`. Plan `47114eb` preceded acquisition. Code and input pin `cf179f4` preceded scoring. Results and post hoc diagnostic plan `b9f759c` preceded review code `2f0f34a`. No change to previous experiments or limits.
- The [Binance Spot monthly files](https://github.com/binance/binance-public-data#klines) cover AAVE, ALGO, FIL, GRT, ICP and VET against USDT. Verified 48 new 1h ZIPs and checksums received 2026-12-31 20:03:40–20:05:23 UTC. Added 210 [previously examined archives](../../research/strat01/2026-12-31-participation-pins.json) and the retained filter snapshot. 188,640 contiguous traded hours across six pairs, no substitution or gap filling.
- May 2023 is warm-up. June–December 2023 (214 days) is earlier history unseen in the local archive inventory, subject to survivor selection and overlapping calendar regimes. January 2024–November 2026 (1,065 days) is reused context. The separate 1,279-day continuous account carries positions, costs and locks across the boundary. Do not pool these overlapping paths. This is exploratory.
- Every six hours subtract the six-pair median hourly return from each asset's simple return. Compare mean squared residuals in the last 24 completed hours with the preceding 168. Require expansion, positive own daily change and positive residual energy over twice the negative. With at least two distinct qualifying scores, compare the largest (Fast) and smallest (Slow) on identical decision timestamps. Subsequent fills differ with inventory and stops. This tests expansion after common moves are removed.
- Enter at the next hour's open proxy, hold 12 hours unless a risk exit comes first, retry constrained sales. Start at 100 virtual USDT with 10 reserved, buy at most 20 and 20% of cash subject to volatility. A 10 USDT account has no spendable balance at this reserve. Daily loss and peak drawdown lock at 3% and 8%. Intrabar high, low, close ordering is assumed. Overshoot is possible.
- Per leg assume 10 bp commission and price costs of 2 bp half-spread, 3 bp impact, 5 bp slippage. Double all in stress. Buy commission is in USDT (Q) or the purchased token (B), sales in USDT. No DEX fees or Toobit inference. Real fills, book depth, historical filters and settlement are unavailable. Untradable fractions receive no liquidation credit. Only Slow B1 in 2023 exceeds cash if gross residuals are added (101.8359), before liquidation costs and without redoing the risk path.

## Results from 100 simulated USDT

Q1/Q2 and B1/B2 give end equity under ordinary/doubled assumptions. Other columns use Q1. Return in percent equals end minus 100. Daily growth uses `(end/100)**(1/days)-1` including idle days. PF uses closed net cycles. Sharpe uses daily simple returns with sample standard deviation, zero risk-free rate and √365.

| Model / years | Q1 | Q2 | B1 | B2 | Closed | PF | Max DD % | Sharpe | Daily % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Fast / 2023 | 97.4110 | 93.4915 | 92.2998 | 92.8270 | 83 | 0.785 | 4.670 | -1.238 | -0.012257 |
| Slow / 2023 | 98.3533 | 92.3245 | 93.3382 | 92.0709 | 83 | 0.867 | 5.154 | -0.582 | -0.007759 |
| Fast / 2024–26 | 98.2988 | 94.3395 | 93.6141 | 92.9976 | 243 | 0.953 | 8.867 | -0.143 | -0.001611 |
| Slow / 2024–26 | 93.0619 | 93.0417 | 92.7688 | 92.9580 | 198 | 0.758 | 8.259 | -0.777 | -0.006751 |
| Fast / 2023–26 | 96.6469 | 92.3394 | 92.2998 | 92.8270 | 327 | 0.930 | 8.138 | -0.248 | -0.002667 |
| Slow / 2023–26 | 93.8196 | 92.3245 | 92.3123 | 92.0709 | 137 | 0.695 | 8.564 | -0.747 | -0.004988 |

Fast continuous earned 11.0022862 from price moves before 7.17766856 commission and 7.177676323 price costs. Locked 2026-04-29 13:59:59 UTC. Best individual capped passive was AAVE at 109.9538, selected retrospectively as a hurdle. Fast Q1 in 2023 ended with 89.6071 cash plus a 7.8040 net FIL mark. Across all paths 21 locked and seven ended with positions.

Require Fast above Slow in each primary case and above cash and all six capped holds, positive growth, ≥100 closes, PF ≥1.5, DD ≤10%, no lock, flat and both adjusted bounds positive. Diagnostics can veto. Circular bootstrap of daily logs uses 20,000 draws, 7/30-day blocks and 0.05/994 including 934 previous comparisons. The corrected bounds use the sample minimum and are coarse. Continuous Fast Q1 lower daily bounds were −0.023577% and −0.024408%. No path passed both.

## Why constrained sales looked profitable

Continuous Fast Q1 ended at 94.7734 with a two-hour delay. Limiting each order to one millionth of prior hourly turnover instead of one thousandth produced 107.4305 at one hour and 100.0102 at two hours. These had just 17 and 16 closes. Passive is a price reference without the thin constraint. Earlier Fast ended at 97.1965, 105.7221 and 96.8695 in those same cases, all with open FIL.

At one hour, 1,858 sell attempts hit the liquidity cap on the continuous path. AAVE bought 2023-10-22 07:00 UTC stayed open 1,602 hours and earned 5.74429, or 77.3% of the gain. An isolated post hoc replay allowed the largest sale leaving a valid lot and minimum at each attempt. AAVE exited in two parts after 43 hours for 0.91726. Across the 17 matched purchases the net sum fell from 7.43054 to 4.21632. With two-hour delay, a partial sale left 0.83 FIL unsold. Do not count it as closed. These are isolated sales with fixed entries. Changing exits can change later purchases and risk. No new account return follows from this comparison.

## Offline reproduction

Windows Python 3.12.10, exit 0. Use fresh output paths. With the sealed result present, skip the first strategy run and point the review at a new directory. Keep both input directories outside Git.

```powershell
$env:PYTHONPATH = 'src;.'
$known = '../Arz-Spot-Participation-20261231'
$early = '../Arz-Spot-Rotation-20261231'
python scripts/verify_research_control.py
python scripts/strat01_residual_rotation.py --known $known --early $early --index-sha256 46226b145d1d3357679bb493fd726358f679c8846ed5abdb7440852d376b0a6d --out "$early/result.json"
python scripts/strat01_rotation_review.py --known $known --early $early --output-dir "$early/final"
python -m unittest tests.test_strat01_rotation_review tests.test_strat01_residual_rotation tests.test_strat01_participation tests.test_strat01_btc_ten -q
```

| File | SHA-256 |
|---|---|
| `2026-12-31-residual-rotation.json` | `c36383f5e3716817b3597c4105dfc9d3de7f1f733190cd2759feb18b9380aaa0` |
| `2026-12-31-residual-rotation-pins.json` | `a4ef94ab62a5c2519065f88b30298689966f4da882b2227fad803bf52b537def` |
| `reserved.json` | `f074608a6ddff30834762bd6769a26d32c8e126932b4e21888a6678c372bcaec` |
| `spot-rules.json` | `64d232b7d6611789953857cb88ec1c8f7e2f7af8154d01c1f5a975a79d2249d9` |
| `result.json` | `9f3bc3a3b7010cbbdc8eab01759e673e6b49483cacbb5a1d688b05786c7ca47c` |
| `final/exits.json` | `92f90dc981989176746f67482336fe1aee5e1ee72f69cf6c34c3b518c056b97b` |
| `final/accounts.csv` | `ec74cdd0d963887a59233b937fa8c88ffc58ced92cd6e170f48f7932e448c736` |
| `final/Arz-Rotation.html` | `70a3f0dfb3788e4818df85553e2b2c9af47d89d3b8930b0c0ca296a7a53c714c` |

The strategy replay matched byte for byte. Independent Decimal calculations from raw ZIPs reconciled 805 paired decision times, 5,667 simulated fills, daily equity, cash, fees, quantities, residuals and growth. An initial implementation failed its plan digest check before scoring. Correcting the code's reference left the plan unchanged. The first exit review incorrectly required a sale attempt before the cutoff for two late purchases. A regression test now preserves both pending positions and rejects missing attempts after maturity. Headless Chromium checked all 30 selections, languages and mobile layout offline.

At `2f0f34a`, 43 targeted tests passed. Ubuntu 24.04 `PYTHONPATH=src python -m unittest discover -s tests -v` ran 2,431, passed 2,427, failed zero and skipped four for dependencies. Three passed separately on Windows. One needs the pinned research engine. Research control, pip check and `PYTHONPATH=src python scripts/verify_repository.py --output-dir receipt` exited 0. Next require independent venue-specific execution evidence and a new reviewed protocol before a full account test of partial exits. Preserve earlier journals. The ≥90-day prospective requirement remains unmet.
