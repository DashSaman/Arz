# Can 10 USDT reach 18,000 in four or 24 hours? | 31 December 2026

**No under this kernel. Financial NO-GO.** A 1,800-fold increase requires +179,900%. Real funds authorized zero, live DISABLED, zero qualifying days. No funding, orders, wallet, new paper activation, USD conversion or inference about Toobit. The ordinary Arz reserve of 10 leaves no spendable cash at 10. The following uses the separate [virtual challenge](spot_session_20261231.md).

## A price-independent rejection

[Virtual.step and execute](../../scripts/strat01_spot_scalp.py) can fill at most one pending action per observation. A cycle needs a purchase of at least 6 USDT gross and a full sale of at most 25 USDT gross. Costs cannot increase proceeds in this model. Even granting every cycle a 19 USDT gain, starting flat with 10 and allowing all observations including both endpoints, terminal cash is bounded by `10 + 19 * floor((minutes + 1)/2)`. At most 120 cycles imply **2,290 USDT** in four hours and 720 imply **13,690 USDT** in 24. The target needs at least 947 cycles. This loose bound also covers earlier cash exits. Open marks cannot be counted as proceeds. The [tests](../../tests/test_strat01_scalp_horizons.py) check the same limits with an independent recursion over alternative cash and invested states. No risk setting changed.

## Historical check without trading constraints

[Plan ARZ-SPOT-SCALP-HORIZONS-20261231-V1](../../research/strat01/2026-12-31-scalp-horizons.json) at `ea7c54a` preceded the first archive request. [Inputs](../../research/strat01/2026-12-31-scalp-horizons-pins.json) and implementation `a68f201` preceded scoring. Supplemental PR #118 after `9004f75`, main `66d9c51`. The same four pairs ADA, BNB, DOGE and XLM against USDT were used on the [earlier July–December 2023 grid](scalp_transfer_20261231.md) and a separate September–November 2026 grid. These 12 new [Binance Spot monthly ZIPs](https://github.com/binance/binance-public-data#klines) were absent from local Spot archive filenames. Acquisition ran 13:09:28–13:10:26 UTC on 31 December. Verify published SHA-256, monthly UTC grid, inclusive end, OHLC and flow. The grids have 264,960 and 131,040 minute rows per pair in milliseconds and microseconds respectively. Other studies overlap the calendar. No assumption of independent samples.

The [Go verifier](../../scripts/gridbound/main.go) takes every rolling start separately with 10 USDT, unlimited full-wealth switches at observed minute closes, perfect foresight and no costs. It carries the largest possible cash and alternative units for each asset, sells first, then buys, rounding outward after each operation. A zero-trade row permits only carrying that asset. No fabricated price. The maximizing windows were complete in every case. No upper bound reached the target. Figures below round up to six decimals. A bound reaching the target would be inconclusive. These are not strategy returns. No claim applies inside minutes, to other assets, or to future prices.

| Sample | Hours | Starts | Complete | Upper USDT | End UTC |
| --- | ---: | ---: | ---: | ---: | --- |
| 2023 | 4 | 264720 | 68516 | 49.912802 | 2023-07-13 19:37 |
| 2023 | 24 | 263520 | 14699 | 394.665901 | 2023-07-14 15:21 |
| 2026 | 4 | 130800 | 59526 | 14.313931 | 2026-10-30 00:47 |
| 2026 | 24 | 129600 | 13629 | 55.650238 | 2026-09-22 06:45 |

## Frozen strategy on the 2026 sample

[Replay](../../scripts/strat01_scalp_horizons.py) uses the original [transfer](../../scripts/strat01_scalp_transfer.py) and guarded kernel. Select positive latest momentum and at least 0.30% over three steps. Execute on the next sample. Use one long, up to 90% of cash and 20 USDT, lot steps and sale headroom after a 10% fall. Exit after +1.2%, −0.7%, seven steps, risk trigger or near block end. Block new entries permanently at 3% initial loss or 8% peak drawdown. Require 0.1% of prior minute quote turnover as capacity and 50 minimum capacity for purchases. Model 2 bp half-spread and 3 bp impact in the synthetic touch, then 5 bp adverse movement and 10 bp rounded quote commission per side. Double all four in stress. Retained public filters are proxies. Actual books, latency, fee currency and settlement are unknown.

Anchor at 1 September 00:01 UTC. Four-hour challenges span 241 consecutive closes. Six consecutive blocks form each day. They share the boundary once and carry cash, peak, pending sale, inventory and lock within that day. Each independent challenge starts with 10. The two horizons overlap. Do not pool their outcomes, cycles or wins. Incomplete tails of 239 and 1,439 intervals were excluded. A zero-trade minute on any pair makes a challenge unavailable. ADA had 359 such minutes, BNB 0, DOGE 4 and XLM 1,326. The first four-hour block already had an XLM gap. The separate continuous run therefore has zero valid blocks, unknown terminal result and no valid whole-period geometric growth, Sharpe or PF.

| Hours | Cost | Scheduled | Flat | Wins / losses / ties | Best | Median | Worst | Closes | Locks | Rejections |
| ---: | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 1× | 545 | 248 | 7 / 189 / 52 | 10.129602 | 9.916576 | 9.613328 | 708 | 28 | 488 |
| 4 | 2× | 545 | 248 | 0 / 196 / 52 | 10.000000 | 9.833236 | 9.597517 | 624 | 85 | 382 |
| 24 | 1× | 90 | 9 | 0 / 9 / 0 | 9.868531 | 9.697663 | 9.658814 | 77 | 8 | 65 |
| 24 | 2× | 90 | 9 | 0 / 9 / 0 | 9.696495 | 9.659003 | 9.636316 | 41 | 9 | 28 |

All available trials finished flat. All 52 ties at each cost had no closed trade. The best ordinary four-hour trial started 3 September at 12:01 UTC and closed eight cycles. The best ordinary 24-hour trial started 1 October at 00:01 UTC. No challenge beat cash and all four executed passive controls together. All four passive controls closed together in only three four-hour windows per cost and zero days, so broad relative performance is unresolved. Preserve the unavailable observations, rejected fills and failures. Retire this claim under the fixed rules. No further tuning of these samples or loosening the reserve. A separate hypothesis still needs preregistration, technical review, unused venue-specific evidence, verified costs, at least 90 genuine prospective days, 100 closed trades and all applicable risk and statistical gates.

## Reproduce offline

From the checkout with both retained archive directories, Python 3.12 and Go 1.27.4. The local Windows shortcut `python ../Arz-Spot-Horizons-20261231/replay.py` also checks exact hashes and calls the private independent audit. CSV exports `trials.csv` and `orders.csv` retain unavailable rows and attempted actions.

```bash
set -e
export PYTHONPATH=src:. GO111MODULE=off GOPROXY=off GOTOOLCHAIN=local
p=../Arz-Spot-Horizons-20261231
out=$(mktemp -d)
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_scalp_horizons tests.test_strat01_scalp_transfer tests.test_strat01_spot_scalp tests.test_strat01_forward_four_hours tests.test_risk_numeric_guards -q
python3 scripts/strat01_scalp_horizons.py --private-inputs "$p" --out "$out/study.json"
go vet ./scripts/gridbound
go test ./scripts/gridbound -count=1
go run ./scripts/gridbound --both-2023 ../Arz-Spot-Grid-20261231 > "$out/go-2023.json"
go run ./scripts/gridbound --both-2026 "$p" > "$out/go-2026.json"
sha256sum "$out"/*.json
```

| SHA-256 | File |
| --- | --- |
| `1be397a56093b6708f7694d9d29c5ec526e4ece91f2309d655ee8a0f4089e43e` | `2026-12-31-scalp-horizons.json` |
| `719bd933afc2583c5e1db4aa2a379fc55ab184ecfbf7a7415a7a0536f1705778` | `2026-12-31-scalp-horizons-pins.json` |
| `ad6220012c29ecc4e6743b26bc01103283e90a11e5624538d1e8614735fb1b81` | `receipts.json` |
| `8f66ed4877f902d4f7b5f444a850813b50c0df392ad1c279f2ec5c2d22bcc41e` | `strat01_scalp_horizons.py` |
| `9c29718b6567f3adeadda18d9ca31e64411e8737c2ea128ad5eb594797416a5c` | `scripts/gridbound/main.go` |
| `769d172f5a15005376485579fc438909dbe624b067cfb4ec118e723d9ae38c94` | `study.json` |
| `30a0c0c1cebef1b85b9606cfa46b5b11bc27a41a751d18f57adf6781ed051573` | `go-2023.json` |
| `6d16d86374a7cd013b260a2538b421bb32319f4e4d3ba7e30d53ca8570d58213` | `go-2026.json` |

Before implementation, the focused runs failed on missing Python and Go functions. Afterward control, 39 focused Python tests, six Go tests, Go vet and both replays exited 0. All three JSON results matched byte for byte. Exact rational calculations from ZIPs verified all four maximizing windows. A separate Decimal ledger reproduced all available balances and fees in each cost and horizon. Full offline suite 2,396 tests, 2,392 passed, zero failed and four skipped. Three skips passed separately on Windows. The remaining historical test requires the locked PR #17 dependencies.
