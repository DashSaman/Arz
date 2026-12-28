# ARZ | Independent primary six-hour cross-asset shock-convergence study

**NO-GO / COST_UNVERIFIED / $0 authorized / live DISABLED.** Reviewed exact main b7630d0b9053427a1bfed0f1b9956871a1daca79 (PR108). No account, order, network client, live executor, wallet, leverage, short, funding or capital activation was introduced. The new primary source was obtained separately via an authorized connector; no Toobit data or venue-specific costs, permission or actual settled orders verified.

## Source and independent chronological periods

BTC-USD and ETH-USD primary Coinbase Exchange six-hour history, requested 2018-01-01 00:00 UTC through 2026-12-27 18:00 inclusive; 13,132 expected rows per asset, 13,131 BTC and 13,132 ETH emitted (26,263 total), no zero-volume rows. BTC absent 2018-08-10 06:00 UTC; reject that entire incomplete paired day and require subsequent contiguous warmup rather than filling gaps. 13,131 matched 6h slots, 3,282 complete paired days of 3,283 expected, ten pinned normalized source pages. Exact combined CSV and metadata hashes, public URLs and connector request metadata recorded in [all attempts JSON](../../reports/strat01/2026-12-28-primary-six-hour-shock/all_attempts.json). Each combined CSV is exact header+five headerless normalized CSV pages; all page SHA-256, page metadata, count, time boundaries and coverage receipts were reverified. Retained connector schema reports individual HTTP statuses as null: do not infer direct upstream 200 or claim original exchange wire bytes. No vendor raw prices or per-trade price stream redistributed.

| Frozen era | Actual complete scored UTC range (end exclusive) | Days |
|---|---|---:|
| 2018–20 development-era diagnostic | 2018-09-15–2021-01-01 | 839 |
| Earlier chronological robustness holdout 2021–23 | 2021-01-01–2024-01-01 | 1095 |
| Later chronological robustness holdout 2024–26 | 2024-01-01–2026-12-28 | 1092 |

Frozen selector chooses longest UTC-day segment by timestamp requiring preceding 35 fully complete paired days; earliest exact-length tie, minimum 120 scoring days. The initial eligible 186-day segment 2018-02-05–2018-08-10 is retained as a coverage fragment, not tuned/excluded by performance. Data before May 2021 broaden primary coverage, but historical market context and mirrored/reused calendar data were known, not genuine untouched OOS or future first-seen observations. Each period starts a separate $100 modeled account; never compound across independent resets/gaps. Later chronological periods use precisely the same rules without fitting.

## Frozen economic hypotheses (not trader-copy recipes)

Prior research investigated relative-positive winner/breadth/weeklies and RSI, SMA, z-score and Donchian; this family instead tests conditional **relative laggard shock convergence**, not a univariate mean-reversion retune, shorted spread or alleged cointegration. It asks whether temporary idiosyncratic pressure or delayed adjustment between two liquid, related but economically distinct markets can reverse. Economic rationale is a hypothesis, not verified market microstructure or causal flow.

At midnight UTC, compute completed 24-hour log price changes per asset and pair residual (laggard change minus peer change). Require residual at most -0.03 and below the preceding 30 nonoverlapping daily residual mean by >=2 population standard deviations, positive std, and positive last completed six-hour close change. Two fixed variants: peer's 24h return nonnegative; or current approximate USD turnover (sum close×base volume) >=1.5× prior 30-day median and average market log return >=−0.01. No short or simultaneous pair position; at most one long. Both variants exit at midnight signal when half the relative log-spread recovery is reached, an adverse 3% relative move from signal ratio occurs, or scheduled holding age reaches four days. Fill is modeled only at 06:00 UTC after decision (one extra full candle delay); 48-hour cooldown from prior sell. No parameter or filter change after performance.

20% of cash/max $20 all-in BUY debit, $10 reserved, $5 minimum buy gross, cash and two capped passive comparators plus their irreversible soft-lock variants. Softer 8% lock limits further exposure (cannot guarantee losses), risk bound 10%. Model marks open/close liquidation cost and conservative possible high-before-low envelope of each whole held interval (unknown exact intrabar ordering, not a reconstruction). A full-bar-after-close risk sale when a completed candle triggers, never retroactive intrabar sell. Hypothetical costs per leg: rate-like fee-floor 10bp/$0; mid 25bp+$0.02; heavy 50bp+$0.05. Ten bp is a sensitivity resembling published eligible API taker-fee floor, not actual Toobit all-in. No historical execution spread, slippage, fee tier, rejection, lot/rounding, deposit or withdrawal cost established here. Locked paths may incur worse loss; drawdown bound is price-candle stress, not cap.

## Results: all attempts retained

63/63 rows scored, 18 candidates and 45 benchmark rows; five positive, 13 negative, zero flat candidate rows. All six heavy-assumption rows lost. Largest modeled closed cycle count 29 (no 100 threshold). Two candidate lock triggers in latest period. All 36 adjusted individual bounds negative; 20,000 each yielded 720,000 descriptive circular-block draws. Zero numeric passes and both joint rules fail all eras/costs conjunction. Bootstrap is descriptive because of nonstationary markets, path-dependent irreversible stops, extreme adjusted quantile and prior family search; 720k resampled draws are not independent observations or trades. Benchmark comparison is $20-capped buy-and-hold, not full-investment market return. No candidate satisfies the compound return + risk + cycle + profit-factor + bounds + benchmark combination.

Net compound account return % (not per-order/day), modeled closed cycles, PF and possible intrabar DD bound:

| Era | Candidate | Cost | Return % | Closes | PF | DD bound % |
|---|---|---|---:|---:|---:|---:|
| 2018–20 | peer shock | fee floor | +4.4769 | 25 | 1.762 | 4.027 |
| 2018–20 | turnover shock | fee floor | +0.3638 | 9 | 1.108 | 3.815 |
| 2018–20 | peer shock | mid | +1.9147 | 25 | 1.275 | 4.435 |
| 2018–20 | turnover shock | mid | −0.5413 | 9 | 0.859 | 3.904 |
| 2018–20 | peer shock | heavy | −2.1492 | 25 | 0.773 | 5.954 |
| 2018–20 | turnover shock | heavy | −1.9738 | 9 | 0.586 | 4.556 |
| 2021–23 | peer shock | fee floor | +2.7782 | 29 | 1.312 | 3.974 |
| 2021–23 | turnover shock | fee floor | −1.6507 | 10 | 0.581 | 3.531 |
| 2021–23 | peer shock | mid | −0.1380 | 29 | 0.987 | 5.346 |
| 2021–23 | turnover shock | mid | −2.6297 | 10 | 0.404 | 3.575 |
| 2021–23 | peer shock | heavy | −4.7350 | 29 | 0.630 | 7.531 |
| 2021–23 | turnover shock | heavy | −4.1778 | 10 | 0.211 | 4.797 |
| 2024–26 | peer shock | fee floor | −3.2675 | 24 | 0.628 | 7.296 |
| 2024–26 | turnover shock | fee floor | +0.2012 | 12 | 1.049 | 3.927 |
| 2024–26 | peer shock | mid | −7.2874 | 22 | 0.260 | 8.537 |
| 2024–26 | turnover shock | mid | −1.0045 | 12 | 0.788 | 4.591 |
| 2024–26 | peer shock | heavy | −6.9595 | 18 | 0.205 | 8.059 |
| 2024–26 | turnover shock | heavy | −2.9025 | 12 | 0.512 | 5.972 |

The most positive peer floor sensitivity +4.4769% over 839 days represents about +0.00522% geometric net daily under assumptions, not an annualized/future promise; 7/30-day adjusted daily lower bounds −0.011225%/−0.008070%. It becomes −2.1492% heavy. All six heavy rows underperform idle cash (0%). Heavy BTC/ETH passive capped benchmark total returns 2018–20 +68.1733%/+48.4764%; 2021–23 +8.5095%/+40.6540%; 2024–26 +2.9836%/−6.3550%, without same soft lock (risk-lock counterparts also retained). No restriction or assumption about a user account. Path results exclude unsettled inventory from closed-trade PF; ending mark estimates liquidation and records unsold inventory without fake closure. A locked case's mid return can be lower than heavy due different lock timing; not a monotone counterfactual cost proof. 

## Reproduction and limits

Pre-performance local protocol hash observed 11:26:57 UTC, implementation hash observed 11:32:27 UTC, before any new price performance calculation. This is local history/receipt, not independently timestamped earlier remote publication. The 19 targeted synthetic regression methods succeeded, covering frozen source binding refusal, UTC, malformed values, missing score/warmup, coverage selection tie and exclusion, signal causality, fee accounting, gap/delayed risk management, lock, cooldown, bootstrap and conjunction. Exact canonical offline control verifier independently ran on reviewed blobs: 38 evidence refs, 9 tracks, next STRAT-01, NO-GO/DISABLED. Actual two replay invocations produced byte-identical complete JSON. No raw source retained in repository. Reproduce only from authorized copies of the ten source pages and exact pinned combined metadata/CSVs:

```bash
PYTHONPATH=src:. python scripts/strat01_primary_six_hour_shock.py --source-dir /path/to/authorized/combined_and_pages --output /tmp/shock_results.json
PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_primary_six_hour_shock.py -v
```

- Frozen protocol SHA-256: `0642a7bad2e8a46fec4b517a643d64c218aa3e5bbe6360ca4458f56dd71c7a37`
- Scored runner SHA-256: `fe6960d4c5845cf4ec743ae74fd32ee9d0adfcabd271d27b31f88610aafc2e77`
- Test SHA-256: `78526b02bc6c282fb60cbc6d67a530a1d44aa286663c0baa4a91bfbcd47d9ace`
- [All results](../../reports/strat01/2026-12-28-primary-six-hour-shock/all_attempts.json) SHA-256: `4df7b72b6d9e87f4004a1f7334191f9607a79dae4057f2d18659287df19b2f4f`.

No claim of deployment, CI/merge status, venue eligibility, independently authenticated execution, or financial profit proof. Historical 839/1095/1092 days are not real paper days; zero qualified days and no independent 100 settled cycles. The cost-fragile shock family is rejected; do not keep tuning this data until it appears profitable. Remain NO-GO.
