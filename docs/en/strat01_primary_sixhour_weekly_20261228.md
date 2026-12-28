# Weekly cross-asset rules on newly acquired primary spot data — 2026-12-28

**Decision: NO-GO; live disabled; authorized capital $0; profitability is not proved.** This is an offline retrospective diagnostic, separate from the prior native/DEX and CEX-proxy results; not a new paper day or Toobit evidence.

## Provenance and frozen method

- Exact Coinbase Exchange BTC-USD and ETH-USD six-hour inputs independently checked by the primary source audit, with normalized CSV/metadata digests pinned in the protocol. 26,263 records; one BTC candle absent (2018-08-10 06:00 UTC), no zero-volume records. No interpolation or publication of raw rows.
- Reused the prior weekly economic rules at base `b7630d0b9053427a1bfed0f1b9956871a1daca79`, byte-pinned isolated loader and replay; 29 completed daily closes exactly unchanged. Four models, three costs, five cash/hold benchmarks; protocol/adapter/tests frozen before any return scoring at 11:36:53 UTC. The six-hour next-bar delay, risk mark resolution and 130-bar minimum warmup differ from prior four-hour execution; 32d12h warmup retains at least the prior 32d8h. Monday 00 UTC target, no immediate/same-bar trades. No changes to original files, parameter search or outcome selection.
- Timestamp-only longest shared contiguous segment after sparse BTC bar starts Aug 10 at 12 UTC; after warmup first aligned scored day Sep 12, 2018. End exclusive Dec 28, 2026; 3,029 whole UTC days. Fixed eras 2018–20 (842 observed days; partial start), 2021–23 (1,095), 2024–26 through cutoff (1,092) partition one continuous account; no annual/era cash or stop resets.
- Starting $100, all-in buy debit cap $20, cash reserve $10, min nominal $5, fraction cap 20%, permanent 8% soft risk lock, 10% observed drawdown diagnostic. All costs hypothetical per leg: mid 0.15% + $0.01; double-mid 0.30% + $0.02; stress 0.30% + $0.05. 20,000 bootstrap replications for each of two blocks (7/30 days) across all 12 candidates; 480,000 replications; conservative correction denominator 72 (48 prior plus 24 new comparisons; no pooling). The prior 100 cycles, PF≥1.5, max observed DD≤10%, positive daily geometric return and positive both corrected lower bounds remain required.

## Results

27/27 attempts; 12 candidates (3 net-positive, 9 net-negative), 15 benchmarks. 0/12 candidates pass all numeric gates, 0/4 models pass across all cost cases. Results are total account net returns over the entire 3,029 scored days, not daily yields or actual profits:

| Model | Mid | Double-mid | Stress | Closed cycles (mid/double/stress) |
|---|---:|---:|---:|---:|
| Relative absolute | -8.0057% | -8.2802% | -8.4972% | 4 / 4 / 4 |
| Breadth absolute | -8.5164% | -8.7146% | -8.8754% | 3 / 3 / 3 |
| Relative risk-adjusted | +8.7865% | +7.9929% | +7.2252% | 12 / 12 / 12 |
| Breadth risk-adjusted | -1.2679% | -1.9463% | -8.0462% | 12 / 12 / 6 |

Relative risk-adjusted's mid-cost modeled geometric daily gain is +0.00278%, PF 1.7551, observed DD 8.139%; corresponding double and stress PF 1.6678 / 1.5864 and DD 8.259% / 8.394%. All three fail the cycles and both positive corrected-bound gates (the corrected lower bounds are negative). All candidate paths hit risk lock in the first era: relative-risk adjusted on 2019-09-26 18 UTC, others in 2018–19. No candidate earned incremental returns in either later fixed era (both 0% after stop). This is particularly adverse to sustained compounding. The passive hold benchmarks show gains at mid cost for ETH (+158.50%) and BTC (+136.55%) with observed drawdowns 70.22% and 56.41%; not candidates, risk approvals or fills. All attempts and the two other benchmarks are preserved in aggregate receipts.

Actual venue/size-adjusted execution costs, fills, liquidity, funding, geofencing and permissions are not established. The marked stop is not a guaranteed maximum loss. Retrospective data are not an untouched OOS test or proof of future performance. No account actions, provider requests, deposits, orders or capital authorization occurred in this experiment.
