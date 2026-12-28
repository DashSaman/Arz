# STRAT-01: Cross-venue investment-readiness evidence firewall (2026-12-28)

**Research decision: NO-GO. Real capital: $0. Live trading: DISABLED.** This new offline audit is deliberately not a positive eligibility or profitability adapter. It cannot authorize capital, request account credentials or activate trading. It does not claim that a previously observed feed remains healthy now.

The script binds 16 retained JSON reports to their byte lengths, Git blob SHA-1 and SHA-256 at reviewed main commit `b7630d0b9053427a1bfed0f1b9956871a1daca79`, tree `a8ea5e68463d10c09a7a830a6522899146e3dcb2`. It reconciles negative evidence, distinguishes unknown from known failure, and recomputes numerical flags and aggregate counts from all 126 saved intraday rows. It does **not** recompute a raw OHLCV backtest, authenticate upstream sources or independently establish executed trades/fills, prospective days or a new untouched OOS window. Published venue rules and synthetic tests are not account-specific results. Missing, changed, malformed or semantically inconsistent input produces `INSUFFICIENT_EVIDENCE`, with no numerical or venue decision matrix and exit code 2 (still NO-GO).

## Independently reconciled saved results

| Source | Candidate rows | Positive | Negative | Negative stress | All numeric gates pass |
|---|---:|---:|---:|---:|---:|
| Base 4h | 24 | 3 | 21 | 8/8 | 0 |
| Coinbase primary 1h | 24 | 0 | 24 | 8/8 | 0 |
| Binance-labelled mirror 4h | 24 | 5 | 19 | 8/8 | 0 |
| All (not transferable) | 72 | 8 | 64 | 24/24 | 0 |

54 additional benchmark rows are retained; they are not candidates. Five saved candidate rows report at least 100 modeled closures, not verified independent cycles. There are 132 evaluated bound records and 2,640,000 reported resampling draws; these are saved diagnostics, not newly generated confidence intervals.

The Base record had 275 captures, 125 complete and 43 timely paired bars, longest timely chain 5 versus 194 required; 1,998 historical pairs do not count as forward observations. Zero qualified causal +60s round trips and zero paid fee measurements leave measured all-in execution cost unknown. The source-only shadow registration has zero qualifying paper days and no actual PnL. The saved Coinbase snapshot covers two pairs, four HTTP 200 responses and one 24-hour completed-candle window; this is not continuous uptime or investment qualification. Binance-mirror history remains a third-party historical proxy.

## Separate requirements for Toobit spot

A retained documentation review dated 2026-12-28 reports region restrictions including Europe and Iran; this is not a determination of any particular person's eligibility. Obtain official confirmation of the user's region, provider access/integration permission and approved spot API access before establishing the venue cohort. Do not circumvent restrictions or put credentials in the research repository. The audit has accessed no Toobit market API or account.

The retained official-document review lists approved spot API maker/taker rates of 0.075%/0.1%, not verified actual account fees; API zero-fee promotion does not apply according to that review. The previous synthetic order-book test establishes software behavior only, not market depth, paid fees or fills. Toobit-specific full costs, historical/native raw observations, independent trade/economic qualification, and a distinct untouched future window remain unverified. Base or proxy observations, models and paper days must never be transferred as proof for Toobit.

## Reproduce

From the repository root, against the exact retained main snapshot and the new audit/test code, use a fresh output path:

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_venue_readiness_matrix.py -v
python scripts/strat01_venue_readiness_matrix.py --root . --output /tmp/strat01-new-venue-readiness.json
```

For a later checkout with changed canonical control files, supply an independently retrieved local historical PR108 report root with `ARZ_READINESS_SOURCE_ROOT=/path/to/reviewed-pr108-root` for the tests and `--root /path/to/reviewed-pr108-root` for the CLI. This explicit path override never overrides any hashes or qualifications; copying raw source data into this release is not required. These results remain the historical PR108 baseline, not a claim about a newer supplemental research state.

The default reviewed requirements stay unchanged: minimum 100 independent closed cycles (200 for H3), PF 1.5, maximum account drawdown 10%, positive base and stress net results plus dependence-aware positive lower bound, and minimum 90 genuinely qualified prospective paper days (180 for H4). These gates are cumulative, not a sufficient guarantee of future profitability. All-in venue-specific cost proof and eligible, authorized source access must precede qualification. Host uptime, alerts/recovery/stops and operator authorization are still required; none is inferred from tests.

The one-off output is `reports/strat01/2026-12-28-cross-venue-readiness/matrix.json`. Its structured venue-gate entries identify the retained artifacts, exact observed blockers, next evidence and owner category. This historical audit is intentionally pinned. New evidence or an evolved canonical control requires a separately reviewed updated adapter; do not edit the pins to waive proof.
