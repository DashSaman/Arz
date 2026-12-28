# Weekly cross-asset regime family — 28 December 2026

**NO-GO. Research only; live disabled, authorized capital $0.**
A distinct economic hypothesis was frozen before these new outcomes
([protocol](../../research/strat01/2026-12-28-weekly-cross-asset-protocol.json),
SHA256 784e17b9ef10af44c5bbaee6e8cf37f7ca783683ddfd1fbe284f3d9db47b7dcc).
It is not a retuned SMA strategy. Both input histories were previously
available and examined; no untouched OOS or future prediction claim.

Weekly ranking uses positive absolute 28-day log return and strongest
relative momentum across two assets; broad risk-on version requires both
positive. Two further hypotheses use past 28-day volatility-adjusted rank
and size, with and without the breadth gate. Equal maximum 20% all-in BUY
at entry, $20 cap, one position, no leverage, no resizing an incumbent.
Absolute and volatility-scaled variants retain cash if no eligible asset.
Monday UTC signal only, completed closes only, SELL or BUY at the next
four-hour opening boundary. A rotation SELL must succeed in the model
before a distinct BUY at the subsequent boundary using the frozen signal;
never two transactions at one boundary. 8% soft lock, unchanged 10% hard
diagnostic; delayed exit and gap can breach it. All costs remain assumed
per-leg: 0.15%+$0.01; 0.30%+$0.02; 0.30%+$0.05. No executable price or verified
+60s quote. Capped entry debit does not cap later appreciated sale proceeds.

Benchmarks: exact cash (zero return), same $20 entry with soft stop for each
pool/asset, and unmanaged passive buy-and-hold for each (no stop, explicitly
not candidate/risk authority). No final artificial trade; remaining
position marked after hypothetical exit costs. Whole-account geometric
growth includes all days. No reset in a dataset; longest contiguous window
selected by timestamps and mandatory 194 bars, then complete-day rounding.
Results split into nonoverlapping calendar quarters (native) and calendar
years (CEX proxy) along *one continuous account* with carry of equity,
holdings and risk lock. Partial edge folds explicit. No statistical
independence claim, repeat overlapping simulations or walk-forward training.

## New modeled native results

Authentic historical pool candles from GeckoTerminal connector (not
complete independently reconstructed swaps or wallet fills): 1,998 paired
completed bars from Jan 29 to Dec 28 00:00 UTC exclusive. Score Mar 3 to
Dec 28 exclusive, 300 calendar days after warmup. No gaps in this selected
historical source. All 27 model/benchmark/cost combinations executed.

| Native, stress hypothetical costs | Net account return | Geometric daily | Observed DD | Closed model cycles |
|---|---:|---:|---:|---:|
| Weekly relative + absolute | +7.2565% | +0.02335% | 3.460% | 4 |
| Weekly breadth + absolute | -1.7802% | -0.00599% | 3.314% | 8 |
| Weekly relative + risk-adjusted | +4.7926% | +0.01561% | 2.664% | 6 |
| Weekly breadth + risk-adjusted | -1.7295% | -0.00582% | 3.500% | 8 |
| Cash | 0% | 0% | 0% | 0 |
| WETH buy/stop | -4.4995% | -0.01535% | 8.241% | 1 |
| cbBTC buy/stop | -3.2924% | -0.01116% | 8.283% | 1 |
| WETH passive | -4.4626% | -0.01522% | 13.688% | 0 |
| cbBTC passive | -5.7806% | -0.01985% | 12.246% | 0 |

All six positive native candidate/cost rows finish flat after modeled
closed cycles: relative/absolute net return +7.8551/+7.5080/+7.2565% under
base/double/stress, four cycles; relative/risk-adjusted +5.6291/+5.1695/
+4.7926%, six cycles. These are *modeled* completed cycles, not executed or
observed wallet profit. Both relative variants outperform the passive,
risk-matched holds and cash in this span; the two breadth variants lose.
No claim of a reliably profitable candidate.

**Important falsification evidence:** native relative/absolute stress gives
partial Q1 -1.385%, Q2 +1.618%, Q3 +9.837%, partial Q4 -2.555%, all on one
carried account. Positive outcome is concentrated in one quarter.
The adjusted daily 7/30-day lower bounds are -0.04228% / -0.03415% for
relative/absolute and -0.03197% / -0.02731% for relative/risk-adjusted.
PF 4.38/3.09 does not overcome only 4/6 cycles. No native candidate row
has >=100 closed cycles or positive adjusted lower bounds.

A separate **post-outcome descriptive** audit, applied to all 24 candidate
rows, finds native relative/absolute stress 2 winning / 2 losing cycles,
largest win 88.196% of gross winning PnL. Net closed PnL excluding the best
cycle arithmetically is -$1.037. Relative/risk-adjusted 4 winning / 2 losing,
largest win 83.708%, arithmetic exclusion -$1.135. This is not a replay or
preregistered significance test: excluding a past cycle would alter cash
and later allocations. It is an additional warning about concentration.
No per-cycle prices, timestamps or individual PnL published.

## Separate known CEX-proxy results

2,115 calendar days of the previously used 18,371 paired mirror records,
not native DEX. All 27 combinations run continuously. Under stress:

| CEX proxy | Net account return | DD | Closed cycles |
|---|---:|---:|---:|
| Weekly relative + absolute | +11.1768% | 8.512% | 5 |
| Weekly breadth + absolute | +1.3585% | 8.777% | 6 |
| Weekly relative + risk-adjusted | +7.7661% | 9.610% | 5 |
| Weekly breadth + risk-adjusted | +44.4803% | 6.526% | 57 |
| Cash | 0% | 0% | 0 |
| WETH buy/stop | +40.3576% | 10.197% | 1 |
| cbBTC buy/stop | +94.4085% | 10.589% | 1 |
| WETH passive | +490.8029% | 73.469% | 0 |
| cbBTC passive | +292.4998% | 57.047% | 0 |

Three weekly variants permanently stop in 2020; all later yearly partitions
zero, not continuing profits. Breadth+risk continues across years but 2022
stress -1.622%, only 57 cycles and adjusted 7/30-day daily lower bounds
-0.00382% / -0.00340%. Passive holds expose much larger risk and are not
eligible. Do not compare overlapping histories as independent evidence.
The strategy profitable on the older proxy (breadth+risk) loses on the
native 300 days. The native-positive variants stop earlier on the old
proxy and do not demonstrate persistent opportunity.

## Delivery and gates

[All 54 model/benchmark rows](../../reports/strat01/2026-12-28-weekly-cross-asset/weekly_attempts.json),
[summary](../../reports/strat01/2026-12-28-weekly-cross-asset/summary.json),
and [exploratory concentration audit](../../reports/strat01/2026-12-28-weekly-cross-asset/cycle_concentration_exploratory.json).
24 candidate rows: 18 positive, six negative; 30 benchmark rows separate.
Zero passes of all numeric conditions; all four candidates rejected under
both-datasets/every-cost conjunction. 960,000 bootstraps across 48 descriptive
fixed comparisons (7 and 30-day blocks, multiplicity correction). No
adjusted positive lower bounds and no >=100 cycles. Both report and
exploratory audit reruns byte-identical. 20 local synthetic tests pass.
The data are historical, costs assumed, no certified untouched holdout,
no confirmed native executable round-trip quote or qualified prospective
paper days; no investment authorization.
