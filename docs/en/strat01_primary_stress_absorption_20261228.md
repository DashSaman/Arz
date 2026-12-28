# Fixed-horizon market-wide stress absorption diagnostic — 2026-12-28

**NO-GO. Real-capital authorization $0; profitability is not proved; live trading disabled.** Historical research only; no fresh untouched holdout, executed fill, verified Toobit data/cost, or prospective paper day.

## What was assessed

One economically motivated, preregistered (local pre-score hash) event rule isolates trade quality from the permanent account-risk lock that stopped prior strategies. When the preceding completed UTC day falls at least 3% in *log-return units* on both BTC and ETH, BTC finishes in the upper half of its day's range, and BTC approximate USD turnover (six-hour close × base volume) meets the preceding 30-day median, model a BTC long at the next 06 UTC opening price (one-bar delay) and exit exactly 72h later. Earliest trigger reserves a non-overlapping slot even if data later become unscorable. Same-boundary entry/exit is excluded. No parameter tuning, shorting, leverage or market/action calls. OHLC and turnover are exhaustion proxies, not observed order flow. Inputs are exact previously retained Coinbase USD spot six-hour observations, not DEX/Toobit. One absent BTC bar invalidates a day; no interpolation.

The 3,283 possible midnight decisions (2018-01-01 through exclusive 2026-12-28) include 62 unavailable signal days, 3,221 evaluated days, and exactly 8 triggers (8 scored, zero overlapping, zero missing-window and zero right-censored triggers). Three / four / one triggers by 2018–20 / 2021–23 / 2024–26. All eight scored events have both comparisons: contemporaneous ETH exposure and same-asset BTC exactly 28 calendar days earlier (same weekday, UTC time and holding length). These are descriptive paired benchmarks, not randomized counterfactuals. Assign events by signal date even if exit or prior-control time crosses an era boundary; full period includes the era observations, so it is not an additional independent sample. Every attempt retained in `all_attempts.json` with UTC disposition and modeled return units, not raw prices/volumes.

## Trade quality (fixed $20 all-in debit, not whole-account gain)

| Assumed costs per leg | BTC mean 72h net return | Same-time ETH excess (BTC−ETH) | BTC 28d-earlier excess | BTC PF | N (all paired) |
|---|---:|---:|---:|---:|---:|
| Floor sensitivity 0.10% + $0 | +4.017% | −2.889% | +2.060% | 3.458 | 8 |
| Mid 0.25% + $0.02 | +3.502% | −2.878% | +2.052% | 2.945 | 8 |
| Heavy 0.50% + $0.05 | +2.681% | −2.859% | +2.039% | 2.284 | 8 |

Mid-cost BTC mean by era: +7.308% (N=3), −0.533% (N=4), +8.223% (N=1). Five of eight mid-cost BTC cycles have positive returns. The mean is **not repeatable demonstrated yield**: the event was scarce, the 2021–23 era negative at every cost, and BTC underperformed ETH on the same dates at every full-sample cost. Full-sample paired mean returns at mid cost: BTC +3.502%; ETH +6.380%; 28-days-earlier BTC +1.450%. The control is not a new selected strategy.

Circular calendar moving-block bootstrap on sparse-event mean returns and matched excesses uses 7/30-day blocks, 20,000 draws each, adjusted tail 0.05/186 (78 planned comparisons, plus 108 from the preceding shock and primary weekly families; not an exhaustive correction of project history). All 18 full-period event adjusted lower bounds are negative. 54 of 72 planned event comparisons evaluate, 18 are unavailable because the last era has only one observation. The draws are not new trades. 1,080,000 event draws, with 22,986 empty-event replicates excluded and explicitly counted; 120,000 account draws; 1,200,000 total. Nonstationarity, sparse clustered data and selection research limit inference; a positive three-observation early-era bound does not establish a reliable edge.

## Continuous account with permanent risk lock

Separate continuous 2018-09-11 to exclusive 2026-12-28, 3,030 days, timestamp-only longest complete paired segment after 31-day warm-up. Initial $100; one spot position; min($20 all-in debit, 20% current cash, cash minus $10 reserve), min $5 nominal. Same hypothetical round-trip costs, conservatively marked net modeled liquidation costs and high-before-low envelope, permanent 8% soft lock, delayed liquidation; no hard loss guarantee. Inactive days included. All candidate paths retain exactly 8 closed cycles: none hits lock; all fail both the 100-cycle floor and positive adjusted-bound gates. Same-time cash and separate capped passive benchmarks retained at all costs.

| Cost | Whole-account net gain (3,030 days) | Geometric daily | PF | Max conservative DD | Closed cycles |
|---|---:|---:|---:|---:|---:|
| Floor sensitivity | +6.428% | +0.002056% | 3.458 | 4.700% | 8 |
| Mid | +5.603% | +0.001799% | 2.945 | 4.887% | 8 |
| Heavy | +4.289% | +0.001386% | 2.284 | 5.189% | 8 |

All six account adjusted lower daily bounds negative, 0/3 cost cases pass all numeric criteria. The capped BTC and ETH passive benchmark accounts returned +134.772% and +141.697% at mid cost, with 56.688% and 70.608% conservative envelope drawdowns: only $20 invested initially, not asset yields or candidate approvals. No candidate beats both passive accounts. Cash returns 0%. All 12 event era/cost summaries and 12 account rows retained. All execution costs, fills, settlement, spread/slippage and permissions remain unverified. No account or investment action; do not activate strategy.
