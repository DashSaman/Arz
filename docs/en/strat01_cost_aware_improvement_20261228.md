# Cost-aware strategy comparison — 28 December 2026

**Financial decision NO-GO. Live disabled. Real capital authorized: $0.**
The work uses two distinct inputs: authentic historical Base pool OHLC from
an authorized read-only GeckoTerminal connector (not independently reconstructed
from complete swap logs or authenticated +60-second execution quotes), and the
previously used third-party CEX mirror. The latter is not DEX data and neither
input is certified untouched OOS. No source prices or per-trade price ledgers
are redistributed. No exchange/wallet transactions or provider restriction
bypass.

## Frozen design

[Protocol](../../research/strat01/2026-12-28-cost-aware-strategy-improvement-protocol.json)
SHA256 `0c7cd222eaadfca23af150775e16527a98877798787283b74040d2fcc92c8f34`
was fixed before the new variants' performance was computed. The
[native source receipt](../../research/strat01/2026-12-28-cost-aware-native-candle-receipt.json)
SHA256 `86dc6592f4e383a25259ad1dc118768600afa8ed5d69c5db8ffbb431f3d3ea87`
binds the native input CSV and manifest before either new native replay.
This is chronological prospective-in-code replay on known historical data,
not a new prospective observation or claimed untouched test.

Prior proxy trend had attractive full-history raw return but not confidence,
risk or trade-count proof; rotation was cost-sensitive and mean reversion
negative under stress. Therefore freeze a small matched comparison, not a
parameter search or optimization:

* Fast SMA12/48 control, four-hour signal cadence.
* 30/120-bar SMA with 1% entry hysteresis, prior completed UTC closes, daily
  decisions only; incumbent held until spread becomes nonpositive.
* Same slow rule with a past-30-day volatility-based entry budget. The
  fraction is at most 20%, or 0.4% divided by the greater of 1% and the
  standard deviation of past daily log returns. No rebalancing.
* Same volatility sizing plus fixed 20-day return confirmation (entry >2%;
  hold >0%).

One position, no leverage, $100 initial research account, cash benchmark zero,
$20 maximum all-in BUY debit, $10 cash reserve, $5 minimum buy notional;
appreciating sales may exceed $20. The explicit earlier 8% soft risk lock
never increases the 10% hard diagnostic gate. Open and completed-close
equity marks include estimated exit fee; gap or missed intrabar low may be
worse. Orders are queued one additional four-hour boundary after signal,
never filled on signal boundary, so still *model assumptions*, not
verified +60-second DEX execution. Exit infeasibility remains valued;
no synthetic terminal sale. The lock is permanent in each simulation and
cannot retroactively force a newly observed gap sale.

Same previous assumed positive costs (buy and sell each), base 0.15%+$0.01,
double 0.30%+$0.02, stress 0.30%+$0.05. Actual network, pool, spread, price
impact, MEV, reverted transactions and route fees remain unverified. Daily
geometric return counts all calendar days including inactivity; the $20
fixed cap limits incremental redeployment. Cash and cycle conservation
checked. The earlier baseline's $25 cap, stop, and ideal boundary fill
differ; do not make a matched attribution from original to new. Matched
control in the new family uses same size/risk/delay/cost framework.

All 15 prior fixed windows including timestamp-only longest common grid
with 194 preceding synchronized bars; no missing-data imputation. Annual
windows are separate retrospective resets, not independent samples or
walk-forward training folds. 7- and 30-day circular blocks, 20,000 each;
adjust over 360 predeclared tests, including skips. The 30-day estimate is
unavailable for the 62-day window (minimum four blocks). Descriptive bounds
with sparse extreme-tail resolution do not prove future profitability.

## Native results

1,998 synchronized four-hour pool pairs (3,996 asset records), continuous
from 29 January 00:00 UTC through 28 December 00:00 UTC exclusive, no gaps.
After warmup and day rounding, longest evaluated scoring span 3 March to
28 December, 300 complete calendar days. Oct 27–Dec 28 is 62 days and
overlaps the longest window; the other 13 windows have insufficient
coverage and remain skips. Each family predeclares 180 rows, computes 24
and skips 156. The restored historical candles satisfy warmup for this
research, but do not create qualified prospective paper days.

| 300-day, stress assumed cost | Total net account return | Geometric daily | Observed drawdown | Closed cycles |
|---|---:|---:|---:|---:|
| Original trend | -7.978% | -0.02771% | 10.339% | 5 |
| Original momentum | -8.954% | -0.03126% | 10.097% | 28 |
| Original mean reversion | -9.782% | -0.03431% | 10.160% | 40 |
| Original rotation | -8.915% | -0.03112% | 10.082% | 44 |
| **New matched fast control** | -1.254% | -0.00421% | 8.724% | 5 |
| Slow daily hysteresis | -1.635% | -0.00549% | 6.180% | 7 |
| Slow daily volatility | -1.446% | -0.00486% | 3.445% | 7 |
| Slow dual daily volatility | -1.674% | -0.00563% | 2.534% | 8 |

**All 24 original native rows lost money. All 12 new rows in the longest
native span also lost money.** In the new family 7 of 24 total rows are
positive, but all seven are in the overlapping 62-day window and have zero
closed cycles: valuation of a remaining open position, not realized income.
For example under stress slow daily hysteresis +0.7167%, slow daily vol
+0.3166%, each zero closed cycles; adjusted 7-day lower bounds negative,
30-day block lower unavailable. All 24 new observed drawdowns <=10%
(vs 11/24 original), but zero cases have >=100 cycles, PF>=1.5 or positive
adjusted bound. New 300-day slow volatility improves risk versus the matched
fast control, not profit or turnover uniformly: because matched fast
stopped early, native slow variants have 7–8 cycles vs fast 5 and greater
modeled paid costs. Cash remains superior on this native 300-day window.

## Separate known CEX-proxy diagnostics

The 18,371 synchronized proxy pairs from prior research are not native data.
84 of 180 new scenario rows run, 96 coverage skips, 58 positive and 26
negative. Zero >=100 independently unqualified cycles and zero adjusted
positive 7/30-day lower bounds; 84/84 observed DD <=10% and 49/84 PF>=1.5.

| 2,115 days, stress assumed cost | Net return | Geometric daily | DD | Closed cycles | Modeled paid cost |
|---|---:|---:|---:|---:|---:|
| Matched fast control | +49.625% | +0.01905% | 8.280% | 71 | $15.7695 |
| Slow daily hysteresis | +10.996% | +0.00493% | 8.201% | 5 | $1.1331 |
| Slow daily volatility | +24.712% | +0.01044% | 8.586% | 13 | $2.2983 |
| Slow dual daily volatility | +26.338% | +0.01105% | 8.587% | 13 | $2.3325 |

Risk/turnover improvements trade off against gross opportunity; the slow
rules cut modeled paid cost here but cannot be selected based on reused
history. All 2021–2025 annual stress folds: matched fast positive 2/5, each
slow variant 3/5. Not independent folds; no training or selection.

## Reproduction and decision

See [summary](../../reports/strat01/2026-12-28-cost-aware-strategy-improvement/summary.json)
and all three complete attempts files in the same report folder. Total
540 planned rows, 132 computed (48 native and 84 CEX proxy), 408 skipped,
65 positive and 67 negative; none pass the full conjunction. The 4.56
million actual bootstrap draws per execution set are resampling exercises,
not independent trades. All three report files have an identical SHA256 on
a second execution. Fourteen new synthetic regression methods succeeded
locally. Existing prior legacy report's generic "proxy diagnostic" status
string is retained when running its unmodified engine on the exact native
manifest; the manifest/evidence source classification governs, not the
generic string. No realized market fills, fee proof, untouched OOS, or
qualified prospective days. Native candle-based coverage is restored for
historical research only; investment gates have not been relaxed.
