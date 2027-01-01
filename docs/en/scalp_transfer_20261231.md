# Can a 10 USDT multi-asset scalp sustain growth? · 31 December 2026

**No supporting evidence.** The most favorable complete, flat ordinary-cost run ended at 10.27320. Six beat cash, none did under doubled costs. The one account with no resets has no valid continuous result. Neither model qualifies.

## Design

[Plan](../../research/strat01/2026-12-31-scalp-transfer.json) `f3d4daf` and [replay](../../scripts/strat01_scalp_transfer.py) `03ca125` preceded retrieval. [Pins](../../research/strat01/2026-12-31-scalp-transfer-pins.json) `f430978` preceded scoring. Source is the [public Binance Spot archive](https://github.com/binance/binance-public-data#klines) for ADA, BNB, DOGE and XLM against USDT, July–December 2023 inclusive. Recorded 02:16:23–02:17:54 UTC on 31 December. All 24 monthly ZIPs matched the published checksums. The initial local staging limit for hourly files rejected the first larger minute ZIP. The private download used the 8 MB input limit and retained the existing checksum. No signal change. Current public lot rules only approximate older requirements. These four pairs were absent from the repository search. Survivor selection and common time regimes limit independence.

Each pair had 264,960 consecutive minute rows. Counts reporting zero trades were 704, 0, 85 and 6,613 respectively. No price from those rows was tradable in the model. Reuse the [fixed decision kernel](../../scripts/strat01_spot_scalp.py) `2353fb6` on prior trade closes as explicit price proxies. Measure three-step momentum ≥0.30% and a positive last move. Use one position and a one-minute delay. A 6 USDT minimum debit before fees, lot rounding, a 90% cash limit, a modeled capacity of 0.1% of prior minute turnover and a 50 USDT entry liquidity check apply. Before buying, check the candidate sale after a 10% reference fall. Reward, loss and time exits, 3% initial loss lock and 8% peak lock follow the [four-hour plan](../../research/strat01/2026-12-31-spot-scalp.json). A lock prevents new buys. It cannot guarantee an immediate sale.

Each side models 2 bp half-spread plus 3 bp impact in the price, a further 5 bp adverse move and 10 bp quote fee rounded upward. Stress doubles all four. This is a new historical proxy test with a safety check. It cannot replace a missing book or confirm fees. The separate Arz reserve of 10 would leave the full 10 idle.

## What happened

Each challenge uses 241 consecutive minute closes spanning four hours. Beginning at 00:01 UTC on 1 July, consecutive challenges share one boundary and no return interval. There were 1,103 scheduled blocks plus 239 unused intervals. In 819 blocks at least one pair lacked a trade in some minute. Those blocks stay unavailable. The first already contained an untraded XLM row. Under the frozen stop-on-gap rule no continuous block qualifies. Annualization and geometric daily growth are unavailable. Do not compound separate block resets.

| Cost | Complete | Flat at end | Above 10 | Median flat | Best flat | Worst flat |
|---|---:|---:|---:|---:|---:|---:|
| 1× | 284 | 283 | 6 | 9.80685 | 10.27320 | 9.50629 |
| 2× | 284 | 284 | 0 | 9.69663 | 10.00000 | 9.58377 |

One ordinary run retained 89 XLM plus 1.00193 cash, with a 9.93743 estimated net mark. Each cost case had 27 flat runs with no closed trade. Only four flat runs per case also completed all four passive controls. None beat cash and all four. Unavailable comparisons carry no positive evidence.

## Independent limit on the target

The registered decimal calculation multiplies 10 by the best of cash and each next/current close ratio every minute, rounding upward. It covered 68,516 complete rolling starts. A separate [Go audit](../../scripts/gridbound/main.go) `b9482fe` then evaluated all 264,720 rolling starts, including those with silent minutes. At each print, maximize cash by selling a prior hypothetical holding, then maximize each attainable quantity at that price. These are alternative portfolios. Never add their balances. No print means no purchase or sale in that asset, and its units may be retained. No replacement prices. The Go calculation uses exactly representable integer ticks and rounds each multiplication and division upward.

The largest upper bound was **49.912802 USDT**, ending 13 July 2023 at 19:37 UTC, also the maximum in the complete subset. Even cost-free, all-in, perfectly informed switching could not exceed 18,000 on these observed minute closes. This is neither a strategy return nor a bound on trades inside minutes, different assets or future markets. No statistical independence of overlapping windows is assumed.

## Offline reproduction

Python 3.12 and Go 1.27.4, no extra packages. The commands below returned 0 with the retained private data. All four Go tests passed, including an exact rational comparison.

```bash
set -e
export PYTHONPATH=src:.
p=../Arz-Spot-Grid-20261231
out=$(mktemp -d)
python3 scripts/strat01_scalp_transfer.py --private-inputs "$p" --index-sha256 73f3baa6c72f2fc955a685e19ecaf581c74a6eb856bf93d9aa9bacc0df6e2abc --out "$out/grid.json"
sha256sum "$out/grid.json"
cmp "$p/grid.json" "$out/grid.json"
set -e
export GO111MODULE=off GOPROXY=off GOTOOLCHAIN=local CGO_ENABLED=0
go vet ./scripts/gridbound
go test ./scripts/gridbound -count=1
go run ./scripts/gridbound ../Arz-Spot-Grid-20261231 > "$out/ceiling.json"
sha256sum "$out/ceiling.json"
```

* `grid.json` SHA-256 `18dd8c5ea7446870a8668d29bd64086dd34675326bb8043675adfd6f13115a50`
* `ceiling.json` SHA-256 `c237c004998cdab4b3a5299e7cdf74043a080fbdde2b1e823b62deda4b3a3c5d`

No new qualified days, real P&L or investment authority. See [hourly study and acceptance rules](binance_holdout_20261231.md) and [the separate observed session](spot_session_20261231.md).
