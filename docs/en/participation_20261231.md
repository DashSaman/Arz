# Three six-hour Spot hypotheses | 31 December 2026

**Financial NO-GO. Reject all three rules.** Only three of the 24 reserved and continuous cases beat cash. Seventeen locked. All 36 cases including development had both corrected bounds below zero and PF below 1.5. No actual return, verified trading cost or qualified prospective day was established. Live DISABLED and authorized capital zero.

The small-trade rule had 112 closed cycles in the reserved sample at ordinary quote costs. It won 57 and grew 100 simulated USDT to 105.346924. The four six-month returns were −0.446%, +1.981%, +0.562% and +3.183%. The net gain decomposes into 10.4180365 from price moves less 2.53555158 commission and 2.5355608635 price penalty. At twice the modeled costs, 100.235578 remained. On the unbroken path covering both samples, 147 closes produced 106.410696 or 99.623721 under stress. Daily geometric growth fell from +0.006009% to −0.000365%. Both runs were unlocked, with 15 rejected below-minimum attempts, four sale-headroom vetoes and four liquidity rejections each.

For that reserved account at doubled quote costs, 0.235578 USDT net divided by the sum of absolute reference notionals leaves only 0.932 basis points per leg before break-even at unchanged fills. Subtracting the largest winner at those fills leaves −1.405499. At ordinary quote costs the corresponding result without the largest winner was +3.667637. These are accounting diagnostics. They cannot justify excluding trades or dropping pairs.

When the buy fee was paid in base, the same reserved rule at ordinary costs ended at 98.215098 with residual units marked separately at 3.075154 before sale costs. Even with the full gross mark the stressed continuous result is only 91.866337 + 1.863016 = 93.729353. A true reconciliation would need actual fee assets, minimums, liquidity and a tested policy for accumulating and selling leftovers. No retroactive credit or resetting risk stops. Retire the tested rules and mark all 210 archives consumed. For future work, verify the fee and residual ledger against independent same-venue settlement evidence before spending another holdout.

## Experiment and data

The branch continued from `88bd349` on PR #118. Main was `66d9c51`. This is a new offline study unrelated to the locked TRX path or the Base collector. [ARZ-SPOT-PARTICIPATION-20261231-V1](../../research/strat01/2026-12-31-participation.json) was committed as `84d9c97` before acquisition. [Implementation](../../scripts/strat01_participation.py) and [tests](../../tests/test_strat01_participation.py) were frozen at `8c2b0c2` before scoring. Development output was committed in `a2f6f10` before the reserved request. All three rules ran unchanged regardless of the development result.

The six Binance Spot markets AAVE, ALGO, FIL, GRT, ICP and VET against USDT were absent from prior symbol searches in the inspected research tree and local Spot archive filenames. This is a reserved sample within the experiment. Overlapping calendar regimes, correlated assets and selection of surviving markets limit independence. [Published hourly ZIPs](https://github.com/binance/binance-public-data#klines) and their checksums covered January 2024 through November 2026, 210 monthly files and 25,560 bars per pair, 153,360 in total. All exact UTC boundaries, inclusive close times, positive activity, prices and buy/sell flows were checked, with microseconds from January 2025. No missing bars were imputed. Public [market filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) are current approximations. The [commission documentation](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md) describes possible fee assets. Neither source verifies order eligibility, depth, realized fees or fills in these historical accounts.

## How to read the results

The first letter is the model. At 00, 06, 12 and 18 UTC only completed hours enter the decision. Ties resolve alphabetically. No fitting, parameter search or replacement of rejected variants.

- **B** tests a breadth transition from at most one rising pair to at least five across consecutive six-hour blocks. Select the smallest positive return in the latest block.
- **S** tests a higher count of smaller transactions with majority taker-buy quote flow in each of two three-hour halves. Require at least 1.5 times the median count and at most 0.8 times the median turnover per trade over 14 previous matching UTC slots. Rank by relative count. These data cannot identify traders.
- **U** tests persistence at the same UTC slot using delayed 12-hour gross returns over the last 28 days. Require at least 19 wins and median above 0.41%. Rank by median. Recompute the rolling window strictly from the past.

The second letter gives the path. January 2024 is warmup. **D** is February–November 2024 (304 days). **R** starts fresh on 1 December 2024 through 30 November 2026 (730 days). **C** spans both without resetting (1,034 days). The two five-month and four six-month panels share boundary equity. Never sum overlapping samples. A whole-account daily return includes idle days after permanent stops.

Each simulated account starts at 100 USDT with no external flows. One long, no averaging. Open one hour after the decision, close 12 hours after entry or one hour after a completed risk trigger if earlier. Rejected sales retry hourly. Apply original volatility sizing, maximum debit 20 USDT and 20% of cash, 10 cash reserve, lot steps, sale headroom after a 10% fall, minimum 5 or venue floor, 25 per fill, 0.1% prior-hour turnover and entry budgets of four fills and two USDT fees daily. A 10 USDT account stays in cash. Mark net liquidation high then low then close, a conservative intrabar assumption. Lock **D** means 3% daily loss, **P** means 8% peak drawdown. Permanent locks prevent entries and allow reductions. No artificial terminal closure.

**Q** charges quote fees on both sides. **B** in the fee position charges base on purchase and quote on sale. **1** assumes 2 bp half-spread, 3 bp impact and 5 bp slippage in price plus 10 bp commission per side. **2** doubles all four. Round commissions up and sellable units down. Charge base fees once at modeled buy price. Segregate each unsellable fraction by symbol with zero liquidation credit. Aggregated remnants may have value. The final gross mark is a separate sensitivity at the last close without sale costs, does not feed back into sizing or risk and is not an executable balance. The amount paid for residuals is separate from commission. For a flat account the gross move on salable units minus price penalty, fees and residual cost equals the net change. No DEX gas. Unknown real order delays, partial liquidity, failed orders, fees, rebates and actual settlement preclude an all-in realized profit claim.

Cash ends at 100. Each separate passive control buys up to 20 at the second open, retains residual cash and marks the position net of modeled exit costs at the last close. Daily growth is `(end/100)**(1/days)-1`. PF divides positive net cycles by absolute losses. Sharpe uses simple daily returns, zero risk-free rate, sample standard deviation and √365. Lower daily growth bounds use log returns transformed back after circular 7- and 30-day block resampling, 20,000 draws, seed 20261228, one-sided 0.05/352 (280 past comparisons plus 36 cases times two blocks). The small tail and serial dependence limit inference. Missing metrics cannot pass.

Each model must clear both R and C in every fee case with positive growth, outperformance of cash and all six holds, at least 100 closes, PF ≥1.5, DD ≤10%, no lock, no open trade and two strictly positive corrected bounds. Historical evidence adds zero qualifying days. Independent technical review, a new identifier, verified same-venue settlement including balances, at least 90 qualifying prospective days and separate authorization remain necessary. Preserve the old journals. No new paper or live activity was started.

## All account outcomes in USDT

| Case | End | Total | Daily | Wins/closed | PF | DD | Sharpe | Lower 7 | Lower 30 | Lock |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BDQ1 | 92.46587 | -7.534% | -0.02576% | 34/83 | 0.451 | 8.530% | -2.968 | -0.06467% | -0.07245% | P |
| BDQ2 | 92.18695 | -7.813% | -0.02676% | 28/72 | 0.374 | 8.010% | -3.222 | -0.06224% | -0.06782% | P |
| BDB1 | 92.78969 | -7.210% | -0.02461% | 21/54 | 0.287 | 8.242% | -3.320 | -0.06099% | -0.06640% | P |
| BDB2 | 92.10017 | -7.900% | -0.02707% | 11/42 | 0.138 | 8.080% | -3.895 | -0.06180% | -0.08128% | P |
| SDQ1 | 101.06181 | 1.062% | 0.00347% | 17/35 | 1.249 | 1.619% | 0.552 | -0.02096% | -0.01804% | — |
| SDQ2 | 99.39490 | -0.605% | -0.00200% | 16/35 | 0.883 | 2.014% | -0.295 | -0.02757% | -0.02518% | — |
| SDB1 | 98.38194 | -1.618% | -0.00537% | 15/35 | 0.718 | 3.062% | -0.758 | -0.03393% | -0.03317% | — |
| SDB2 | 96.97887 | -3.021% | -0.01009% | 13/35 | 0.540 | 3.951% | -1.405 | -0.03942% | -0.03794% | — |
| UDQ1 | 97.68879 | -2.311% | -0.00769% | 43/108 | 0.798 | 5.102% | -0.713 | -0.04499% | -0.03876% | — |
| UDQ2 | 92.60032 | -7.400% | -0.02529% | 26/76 | 0.457 | 8.007% | -2.663 | -0.05919% | -0.05565% | P |
| UDB1 | 91.84760 | -8.152% | -0.02797% | 11/40 | 0.196 | 8.437% | -3.754 | -0.06921% | -0.07304% | P |
| UDB2 | 92.21067 | -7.789% | -0.02667% | 10/37 | 0.182 | 8.084% | -3.611 | -0.07133% | -0.07492% | P |
| BRQ1 | 94.98991 | -5.010% | -0.00704% | 83/176 | 0.792 | 8.058% | -0.801 | -0.02819% | -0.03195% | P |
| BRQ2 | 93.23172 | -6.768% | -0.00960% | 64/138 | 0.673 | 8.063% | -1.170 | -0.03037% | -0.03353% | P |
| BRB1 | 92.43218 | -7.568% | -0.01078% | 22/60 | 0.329 | 8.079% | -1.743 | -0.03081% | -0.03749% | P |
| BRB2 | 92.39827 | -7.602% | -0.01083% | 17/54 | 0.246 | 8.164% | -1.942 | -0.03116% | -0.04055% | P |
| SRQ1 | 105.34692 | 5.347% | 0.00714% | 57/112 | 1.389 | 4.575% | 0.840 | -0.01761% | -0.01492% | — |
| SRQ2 | 100.23558 | 0.236% | 0.00032% | 54/112 | 1.014 | 6.456% | 0.053 | -0.02547% | -0.02405% | — |
| SRB1 | 98.21510 | -1.785% | -0.00247% | 46/111 | 0.896 | 6.630% | -0.256 | -0.02842% | -0.02933% | — |
| SRB2 | 92.06717 | -7.933% | -0.01132% | 21/74 | 0.470 | 8.045% | -1.551 | -0.03162% | -0.03479% | P |
| URQ1 | 96.13945 | -3.861% | -0.00539% | 61/138 | 0.798 | 5.647% | -0.713 | -0.02305% | -0.02152% | — |
| URQ2 | 93.24161 | -6.758% | -0.00959% | 32/82 | 0.511 | 8.021% | -1.707 | -0.02570% | -0.02681% | P |
| URB1 | 92.75822 | -7.242% | -0.01030% | 8/33 | 0.234 | 8.017% | -2.125 | -0.02822% | -0.03579% | P |
| URB2 | 92.79359 | -7.206% | -0.01025% | 4/24 | 0.099 | 8.023% | -2.418 | -0.02927% | -0.03792% | P |
| BCQ1 | 92.46587 | -7.534% | -0.00758% | 34/83 | 0.451 | 8.530% | -1.598 | -0.02047% | -0.02425% | P |
| BCQ2 | 92.18695 | -7.813% | -0.00787% | 28/72 | 0.374 | 8.010% | -1.732 | -0.02014% | -0.02557% | P |
| BCB1 | 92.78969 | -7.210% | -0.00724% | 21/54 | 0.287 | 8.242% | -1.783 | -0.01849% | -0.02421% | P |
| BCB2 | 92.10017 | -7.900% | -0.00796% | 11/42 | 0.138 | 8.080% | -2.084 | -0.02054% | -0.02942% | P |
| SCQ1 | 106.41070 | 6.411% | 0.00601% | 74/147 | 1.356 | 4.530% | 0.767 | -0.00942% | -0.01019% | — |
| SCQ2 | 99.62372 | -0.376% | -0.00036% | 70/147 | 0.983 | 6.490% | -0.030 | -0.01653% | -0.01827% | — |
| SCB1 | 91.95537 | -8.045% | -0.00811% | 43/121 | 0.618 | 8.071% | -1.055 | -0.02595% | -0.02640% | P |
| SCB2 | 91.86634 | -8.134% | -0.00820% | 18/56 | 0.357 | 8.182% | -1.564 | -0.02163% | -0.02607% | P |
| UCQ1 | 93.65979 | -6.340% | -0.00633% | 105/247 | 0.813 | 7.664% | -0.724 | -0.02307% | -0.02099% | — |
| UCQ2 | 92.60032 | -7.400% | -0.00743% | 26/76 | 0.457 | 8.007% | -1.436 | -0.01917% | -0.02099% | P |
| UCB1 | 91.84760 | -8.152% | -0.00822% | 11/40 | 0.196 | 8.437% | -2.011 | -0.02212% | -0.02811% | P |
| UCB2 | 92.21067 | -7.789% | -0.00784% | 10/37 | 0.182 | 8.084% | -1.936 | -0.02177% | -0.02681% | P |

### Costs, fills and best capped holding

| Case | Signals | Fills | Rejected | Gross move | Fees | Price penalty | Residual cost | Residual mark | Hold |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BDQ1 | 175 | 166 | 11 | -3.8754 | 1.8294 | 1.8294 | 0.0000 | 0.0000 | ALGO 135.362 |
| BDQ2 | 175 | 144 | 11 | -1.4914 | 3.1608 | 3.1608 | 0.0000 | 0.0000 | ALGO 134.929 |
| BDB1 | 175 | 108 | 12 | 0.0960 | 1.1984 | 1.1929 | 4.9150 | 7.7115 | ALGO 134.939 |
| BDB2 | 175 | 84 | 12 | -0.5557 | 1.7284 | 1.7189 | 3.8968 | 6.2137 | ALGO 134.809 |
| SDQ1 | 50 | 70 | 4 | 2.7359 | 0.8371 | 0.8371 | 0.0000 | 0.0000 | ALGO 135.362 |
| SDQ2 | 50 | 70 | 4 | 2.7343 | 1.6697 | 1.6697 | 0.0000 | 0.0000 | ALGO 134.929 |
| SDB1 | 50 | 70 | 4 | 2.7188 | 0.8347 | 0.8316 | 2.6706 | 5.2079 | ALGO 134.939 |
| SDB2 | 50 | 70 | 4 | 2.7161 | 1.6676 | 1.6611 | 2.4085 | 4.6585 | ALGO 134.809 |
| UDQ1 | 146 | 217 | 23 | — | 2.3251 | 2.3250 | 0.0000 | 0.0000 | ALGO 135.362 |
| UDQ2 | 146 | 152 | 17 | -1.2674 | 3.0662 | 3.0662 | 0.0000 | 0.0000 | ALGO 134.929 |
| UDB1 | 146 | 80 | 16 | -1.9228 | 0.7840 | 0.7789 | 4.6667 | 9.5288 | ALGO 134.939 |
| UDB2 | 146 | 74 | 17 | -0.9100 | 1.4315 | 1.4220 | 4.0259 | 8.1453 | ALGO 134.809 |
| BRQ1 | 454 | 352 | 15 | 2.5605 | 3.7853 | 3.7853 | 0.0000 | 0.0000 | AAVE 89.130 |
| BRQ2 | 454 | 276 | 13 | 4.2993 | 5.5338 | 5.5338 | 0.0000 | 0.0000 | AAVE 89.072 |
| BRB1 | 454 | 120 | 13 | 1.3061 | 1.0340 | 1.0266 | 6.8133 | 1.6646 | AAVE 89.054 |
| BRB2 | 454 | 108 | 13 | 1.9214 | 1.7527 | 1.7389 | 6.0316 | 1.4080 | AAVE 89.017 |
| SRQ1 | 173 | 224 | 19 | 10.4180 | 2.5356 | 2.5356 | 0.0000 | 0.0000 | AAVE 89.130 |
| SRQ2 | 173 | 224 | 19 | 10.3456 | 5.0550 | 5.0550 | 0.0000 | 0.0000 | AAVE 89.072 |
| SRB1 | 173 | 222 | 20 | 10.0606 | 2.5115 | 2.5034 | 6.8307 | 3.0752 | AAVE 89.054 |
| SRB2 | 173 | 148 | 14 | 3.7379 | 3.1848 | 3.1710 | 5.3149 | 2.0245 | AAVE 89.017 |
| URQ1 | 215 | 276 | 26 | 1.7216 | 2.7911 | 2.7911 | 0.0000 | 0.0000 | AAVE 89.130 |
| URQ2 | 215 | 164 | 25 | 0.0943 | 3.4264 | 3.4264 | 0.0000 | 0.0000 | AAVE 89.072 |
| URB1 | 215 | 66 | 30 | -1.4601 | 0.6113 | 0.6064 | 4.5640 | 1.3424 | AAVE 89.054 |
| URB2 | 215 | 48 | 30 | -2.0261 | 0.8756 | 0.8679 | 3.4369 | 0.9851 | AAVE 89.017 |
| BCQ1 | 629 | 166 | 11 | -3.8754 | 1.8294 | 1.8294 | 0.0000 | 0.0000 | AAVE 102.463 |
| BCQ2 | 629 | 144 | 11 | -1.4914 | 3.1608 | 3.1608 | 0.0000 | 0.0000 | AAVE 102.368 |
| BCB1 | 629 | 108 | 12 | 0.0960 | 1.1984 | 1.1929 | 4.9150 | 1.8770 | AAVE 102.387 |
| BCB2 | 629 | 84 | 12 | -0.5557 | 1.7284 | 1.7189 | 3.8968 | 1.4535 | AAVE 102.322 |
| SCQ1 | 223 | 294 | 23 | 13.1564 | 3.3729 | 3.3729 | 0.0000 | 0.0000 | AAVE 102.463 |
| SCQ2 | 223 | 294 | 23 | 13.0694 | 6.7228 | 6.7229 | 0.0000 | 0.0000 | AAVE 102.368 |
| SCB1 | 223 | 242 | 19 | 6.0947 | 2.8069 | 2.7970 | 8.5354 | 3.3886 | AAVE 102.387 |
| SCB2 | 223 | 112 | 11 | 1.9145 | 2.3394 | 2.3262 | 5.3826 | 1.8630 | AAVE 102.322 |
| UCQ1 | 361 | 494 | 48 | 3.9054 | 5.1228 | 5.1228 | 0.0000 | 0.0000 | AAVE 102.463 |
| UCQ2 | 361 | 152 | 17 | -1.2674 | 3.0662 | 3.0662 | 0.0000 | 0.0000 | AAVE 102.368 |
| UCB1 | 361 | 80 | 16 | -1.9228 | 0.7840 | 0.7789 | 4.6667 | 2.3753 | AAVE 102.387 |
| UCB2 | 361 | 74 | 17 | -0.9100 | 1.4315 | 1.4220 | 4.0259 | 2.0205 | AAVE 102.322 |

### Successive panel returns without resets

| Case | Returns in time order | Lock UTC |
| --- | --- | --- |
| BDQ1 | -3.68% / -4.00% | 2024-08-05T01:59:59Z |
| BDQ2 | -6.55% / -1.35% | 2024-07-18T16:59:59Z |
| BDB1 | -7.21% / 0.00% | 2024-06-07T18:59:59Z |
| BDB2 | -7.90% / 0.00% | 2024-05-08T20:59:59Z |
| SDQ1 | -1.19% / 2.28% | — |
| SDQ2 | -1.71% / 1.13% | — |
| SDB1 | -2.82% / 1.23% | — |
| SDB2 | -3.20% / 0.19% | — |
| UDQ1 | -1.20% / -1.12% | — |
| UDQ2 | -2.32% / -5.20% | 2024-10-05T21:59:59Z |
| UDB1 | -5.05% / -3.26% | 2024-08-02T13:59:59Z |
| UDB2 | -5.70% / -2.21% | 2024-07-16T06:59:59Z |
| BRQ1 | 1.54% / -6.45% / 0.00% / 0.00% | 2025-10-27T22:59:59Z |
| BRQ2 | -1.80% / -5.06% / 0.00% / 0.00% | 2025-08-19T03:59:59Z |
| BRB1 | -7.57% / 0.00% / 0.00% / 0.00% | 2025-04-02T22:59:59Z |
| BRB2 | -7.60% / 0.00% / 0.00% / 0.00% | 2025-03-24T01:59:59Z |
| SRQ1 | -0.45% / 1.98% / 0.56% / 3.18% | — |
| SRQ2 | -1.36% / 1.33% / -0.86% / 1.16% | — |
| SRB1 | -4.27% / 0.87% / -0.11% / 1.82% | — |
| SRB2 | -4.93% / 0.26% / -1.54% / -1.89% | 2026-06-29T14:59:59Z |
| URQ1 | -1.22% / -2.82% / 0.09% / 0.05% | — |
| URQ2 | -2.41% / -4.46% / 0.00% / 0.00% | 2025-09-24T04:59:59Z |
| URB1 | -5.68% / -1.65% / 0.00% / 0.00% | 2025-07-01T05:59:59Z |
| URB2 | -7.21% / 0.00% / 0.00% / 0.00% | 2025-05-17T16:59:59Z |
| BCQ1 | -3.68% / -4.00% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-08-05T01:59:59Z |
| BCQ2 | -6.55% / -1.35% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-07-18T16:59:59Z |
| BCB1 | -7.21% / 0.00% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-06-07T18:59:59Z |
| BCB2 | -7.90% / 0.00% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-05-08T20:59:59Z |
| SCQ1 | -1.19% / 2.28% / -0.44% / 1.96% / 0.56% / 3.15% | — |
| SCQ2 | -1.71% / 1.13% / -1.37% / 1.34% / -0.86% / 1.16% | — |
| SCB1 | -2.82% / 1.23% / -4.34% / 0.89% / -0.11% / -3.05% | 2026-08-12T07:59:59Z |
| SCB2 | -3.20% / 0.19% / -5.27% / 0.00% / 0.00% / 0.00% | 2025-04-25T01:59:59Z |
| UCQ1 | -1.20% / -1.12% / -1.42% / -2.89% / 0.09% / 0.05% | — |
| UCQ2 | -2.32% / -5.20% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-10-05T21:59:59Z |
| UCB1 | -5.05% / -3.26% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-08-02T13:59:59Z |
| UCB2 | -5.70% / -2.21% / 0.00% / 0.00% / 0.00% / 0.00% | 2024-07-16T06:59:59Z |

## Offline replay

[Input hashes](../../research/strat01/2026-12-31-participation-pins.json) were committed in `250c634` before final scoring. Run from the checkout on Windows with Python 3.12.10 and the retained private folder. The last command alone runs control, focused tests, both replays in another temporary directory, digest comparisons, independent audit and export checks. Raw inputs, HTML and simulation ledgers stay local.

```powershell
$env:PYTHONPATH="src;."
python scripts/verify_research_control.py
python -m unittest tests.test_strat01_participation tests.test_strat01_range_release tests.test_strat01_binance_holdout tests.test_strat01_spot_scalp tests.test_risk_numeric_guards -q
$p="../Arz-Spot-Participation-20261231"
$out=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
python scripts/strat01_participation.py --private-inputs ../Arz-Spot-Participation-20261231 --index-sha256 817d9f6d0bd3e552f5f7610172034099ecbb47277261b62507799c2069f103e7 --out "$out/development.json"
python scripts/strat01_participation.py --final --private-inputs ../Arz-Spot-Participation-20261231 --index-sha256 f074608a6ddff30834762bd6769a26d32c8e126932b4e21888a6678c372bcaec --out "$out/final.json"
python "$p/replay.py"
```

| SHA-256 | File |
| --- | --- |
| `cfb06f619cb08ccbbb41e668f9357557415a9612217454cf9d2a2c58fc973a4e` | `2026-12-31-participation.json` |
| `204d75019389d8d41e7ea3680a27434be0f422c31edd9064eb79e883b21b1ff9` | `scripts/strat01_participation.py` |
| `e50701152ee4363e2811de8d8af03974edf01f137b930f22928ac917fc598e5b` | `2026-12-31-participation-pins.json` |
| `817d9f6d0bd3e552f5f7610172034099ecbb47277261b62507799c2069f103e7` | `first.json` |
| `f074608a6ddff30834762bd6769a26d32c8e126932b4e21888a6678c372bcaec` | `reserved.json` |
| `cd01cef36b7359b8b559b538f87c5e1588a0ce9d8596d545a0fb4d30baece3b3` | `development.json` |
| `689827e21c127182ae495c0356fad3fac5946c9c06efacc23ca7bf5af66de6f5` | `final.json` |
| `ef82a78c11d9433804aec8fa6220a9c2167d1b89d6e9c97d608846b08b804c9a` | `summary.csv` |

Before implementation the test failed on a missing module. Exit 0 for control with 38 records, 59 focused tests including 18 new tests, both byte-identical replays, and independent Decimal checks from ZIP rows of signals, fills, daily equity, growth and PF in 36 cases. The full offline suite ran 2,386 tests with 2,382 passed, zero failures and four skipped. Three of the skips passed separately on Windows. The historical period test needs the locked PR #17 environment. Repository verification and Go tests passed. The private `Arz-participation-fa.html` passed 108 browser cases without outbound requests. `summary.csv`, `fills.csv` and `daily.csv` contain the summary, simulated trades and daily balances.
