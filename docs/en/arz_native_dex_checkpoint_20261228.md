# ARZ | Native DEX recovery, execution evidence and strategy robustness — 2026-12-28 UTC

**Decision: NO-GO / COST_UNVERIFIED / $0 / DISABLED.** This is a new research checkpoint, not a financial approval or production deployment. Starting main: `9843ccd2eb640a4c81c88b97903afe43bedc6c3c`. The canonical control state and live gates are unchanged.

## What was recovered and verified

- Actual provider-indexed 4-hour candles of the exact Base Uniswap V3 WETH/USDC and cbBTC/USDC pools (500 ppm), quoted in USDC, through the authorized GeckoTerminal connector. 1,998 synchronized completed pairs / 3,996 asset rows, 2026-01-29 00:00 UTC to 2026-12-28 00:00 UTC exclusive, 333 days, no gap, no fill. Drop one exact overlap and one incomplete bar for each pool. The prior 194-contiguous-bar **historical input** threshold is met; 300 days score after warmup. This does not turn retrospectively retrieved data into first-seen observations or genuine prospective paper days. All 246 missing slots in the previous 371-slot historical capture grid can be retrospectively represented, not recovered as original contemporaneous capture bytes.
- Four usable pool-candle pages, 2,000 source rows per pool before filtering; older cursor returned explicit nonretryable 502 twice (one per pool), no further retry. No paid upgrade or newly purchased credits. Existing included connector quota was consumed. Source terms/refresh limits apply; raw vendor rows and trader-level streams are not redistributed or archived in Git. Hashes, retrieval metadata, derived aggregate evidence and reproducible offline code are retained, but future exact replay requires lawful access to the matching source bytes. The local repeated run reproduced exactly; future provider revisions may differ.
- Independent compare of all 125 overlapping archived pairs: median absolute close discrepancy WETH 0.0490%, cbBTC 0.0480%; cbBTC max close discrepancy 1.6777%, low discrepancy p95 5.555%, max 7.076%. Indexed candles are suitable for bounded diagnostic replay, not an exact intrabar risk/MEV or complete on-chain log reconstruction claim.
- Offline raw Swap reconstruction and independent comparator are implemented with tests. Exact full headers and ordered raw receipts/logs are not recovered, complete coverage is not proven. The tools do not claim cryptographic receipt inclusion or event completeness.

## Execution evidence

600 recent public indexed swaps (300/pool). Correct sides by token address and signed pool deltas (provider labels invert WETH relative to research side). Prespecified near-$20 range 15–25 USDC: WETH BUY 0 / SELL 4, cbBTC BUY 5 / SELL 2. Three closest available public examples reconciled with indexed explorer tx and Swap ABI log independently of candle files. Actual indexed whole-transaction L1 plus L2 fee (wei): WETH SELL 5,002,345,939,181; cbBTC BUY 14,881,408,287,515; cbBTC SELL 997,166,767,401. Approximate USD at explorer reference $1600.61: $0.00801 / $0.02382 / $0.00160, not historical FX or exact USDC cost. WETH contains two same-pool events in the same transaction. Operator fee unknown, whole-transaction fee cannot automatically be allocated to one leg. No independent raw receipt or full wallet-paid cost proved. No $20 causal follower round trip.

275 earlier pinned capture files contain 538 quote records, 510 successful BUY-only quotes; zero qualifying signal+60 s executable BUY/SELL pairs, zero earlier actually paid fees. The read-only same-block reverse probe gaps $0.020015 WETH/$0.020629 cbBTC on $20 exclude network fees; they are not fills. L1-size/L2-base scenario median $0.001727 for arbitrary 200,000 gas and 300 bytes, not a measured total or a bound. Fee, gas, historical ETH/USDC, quote-to-inclusion slippage, MEV, operator, failed and approval costs remain unverified for the intended route. A fail-closed cost-dossier validator is supplied; positive validation is not authorization.

## Research replay and risk

Frozen variants: fast control, daily slow hysteresis, slow volatility sizing, slow dual trend/momentum volatility. All-in BUY debit capped at $20, 20% position fraction, actual model signal delayed one full four-hour bar, 8% soft research stop. Original production gate 10% unchanged. Costs are three inherited assumed scenarios, not calibrated to the unrelated three public trades. Existing strategy source left unchanged. This is retrospective, not certified untouched OOS; comparative differences include sizing, delay, stop and alpha changes together rather than isolated attribution.

540 attempts, 132 computed (48 native and 84 CEX proxy), 408 skipped, 65 positive, 67 negative; 4.56 million bootstrap replicates per run set, not independent samples. Native original 24 negative; native improved 7 positive/17 negative, all seven positive recent-window results have no closed cycles and are marked open inventory. 300-day native stress results:

| Variant | Account net total | Observed open/close DD | Closed cycles |
|---|---:|---:|---:|
| Original trend | -7.9777% | 10.339% | 5 |
| Original momentum | -8.9537% | 10.097% | 28 |
| Original mean reversion | -9.7824% | 10.160% | 40 |
| Original rotation | -8.9150% | 10.082% | 44 |
| Improved fast control | -1.2540% | 8.724% | 5 |
| Slow hysteresis | -1.6349% | 6.180% | 7 |
| Slow volatility | -1.4464% | 3.445% | 7 |
| Slow dual volatility | -1.6742% | 2.534% | 8 |

Every native variant/cost combination is negative for the 300-day window, cash outperforms them. Improved DD <=10% in 24/24 compared with 11/24 originals, but no improved native case has >=100 closed cycles, PF>=1.5 or positive adjusted confidence bound. Open/close DD is not intrabar maximum drawdown. No result passes all numerical screens. Separate CEX proxy diagnostics 58 positive/26 negative, but not a DEX signal of investment readiness. The prior CEX inputs are known and retrospective; bootstrap correction is per-report, not all prior experiment families.

## Next decision and remaining gates

The historical contiguous warmup bottleneck is relieved on indexed DEX candles only. Complete lawful raw archive and first-seen collector reliability, independently frozen untouched evaluation, full executable cost sample with matching exact route and delayed legs, independent >=100 closed cycles, PF>=1.5, max DD<=10%, positive corrected geometric lower bounds, H3>=200/H4>=180 days and 90 genuine prospective paper days remain applicable under the canonical controls. Current qualified prospective days 0/90; no paper runtime or funded pilot was launched here. Do not select profitable short windows or convert time-passed backtests into forward evidence. Discontinue or revise failing hypotheses on new data under a fixed research budget rather than tune until positive.

Evidence: [source audit and retrieval](../../reports/strat01/2026-12-28-native-dex-recovery/), [cost dossier](../../reports/strat01/2026-12-28-cost-dossier/), [strategy results and independent review](../../reports/strat01/2026-12-28-cost-aware-strategy-improvement/). Verify actual GitHub CI/merge state at the PR; local software-test success is not a profitability claim. No signing, custody, transfers, leverage, purchase, or production-risk override.
