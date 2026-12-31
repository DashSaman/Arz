# Four-hour Spot observations · 31 December 2026

**No durable profit established.** Two isolated virtual accounts, each starting at 10 nominal USDT. No dollar conversion, orders, deposits, live service, qualified paper days or approval. Keep the Arz reserve of 10 unchanged. An ordinary Arz account of size 10 would have no available budget.

## Fixed endpoint

[Design](../../research/strat01/2026-12-31-forward-four-hours.json) `9e99ee6`, [decision and entry](../../research/strat01/2026-12-31-forward-entry.json) `67d55ed`. From 121 completed minutes each, ETH rose 3.1960% in two hours versus BTC 2.1265%. ETH was above its prior 120-minute VWAP. This fixed the choice at 01:53:56 UTC. After a full minute the entry book arrived at 01:54:57.930418. The closing book arrived at 05:54:59.172629, 14,401.242 seconds later. Two observations only. No intraperiod stop, monitoring or maximum drawdown claim.

The displayed ETH entry ask was 1,641.24 and exit bid 1,650.99. After lot flooring, 0.0054 ETH and 1.124005522 residual cash in the ordinary case gave **10.025982959** net. Doubled costs gave **9.999315968**. The predeclared BTC comparison ended at 10.046388472 / 10.020323024. Cash stayed at 10. Do not select BTC after the fact.

## Multi-asset scalp

[Design](../../research/strat01/2026-12-31-spot-scalp.json) `9d61f48`, [selection](../../research/strat01/2026-12-31-spot-scalp-entry.json) and [decision code](../../scripts/strat01_spot_scalp.py) `2353fb6`. The initial 24-hour snapshot gave 42 candidates before the rule screen. Eight fixed USDT pairs in descending range order were RED, ENJ, HOME, ARKM, SUPER, YB, TAO and NEAR. Minimums included 23 hours, 5 million USDT turnover, 5,000 trades, 2% range and 50 USDT at each touch. Spread limit 20 bp. The roster did not change.

Take a positive last move and at least 0.30% over three steps, rank by that return. Buy at the **next** eligible ask. One position, up to 90% of cash capped at 20, minimum entry 6, no averaging. Schedule sale at the next bid after net +1.2%, −0.7%, seven steps held, a risk stop or the penultimate sample. Retain rejected attempts. Lock future entries permanently at a 3% initial loss or 8% peak drawdown. No quota.

Both experiments use [Binance public Spot data](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md). Enforce displayed quantities and basic [lot and order filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md). The touch includes spread. Assume an additional 5 bp adverse move and 10 bp quote fee per side, rounded up for commission. Double both in the stress replica. Private fees, true latency, depth changes, order outcomes and settlement are unverified. TradingView is excluded from automated analysis under its [data policy](https://www.tradingview.com/policies/). A Toobit study would require separate evidence and eligibility under [§13.3](https://www.toobit.com/en-US/support/terms-of-service). The [Spot promotion](https://www.toobit.com/en-US/blog/zero-fee-spot-trading-stays-on-toobit-into-2027) excludes API execution. No cross-venue substitution.

From 02:02:10.106573 to 06:02:11.930038 UTC there were 241 verified samples and 1,928 pair observations. Duration 14,401.823 seconds, maximum arrival deviation 2.192 seconds, largest gap 61.305 seconds rounded up. The full journal reproduced. An independent exact rational, all-in rotation at sampled midpoints with foreknowledge and no costs gave a ceiling of **49.770886 USDT** (rounded up). This excludes 18,000 only on these marks. It uses future information and cannot validate profit. Trading within minutes is outside the bound.

The eight passive controls used the next observed ask at step one and the bid at step 240 with cash retained. RED failed the entry check and stayed cash. ENJ was best in hindsight. Each control is a separate alternative.

| Control | 1× | 2× |
|---|---:|---:|
| ARKMUSDT | 10.08679 | 10.05958 |
| ENJUSDT | 12.04390 | 12.01063 |
| HOMEUSDT | 9.26380 | 9.23904 |
| NEARUSDT | 9.92905 | 9.90230 |
| REDUSDT | 10.00000 | 10.00000 |
| SUPERUSDT | 10.20430 | 10.17720 |
| TAOUSDT | 9.93293 | 9.90621 |
| YBUSDT | 9.90266 | 9.87600 |

Net attribution in USDT follows.

| Case | Closed | Net move at mid | Spread | Adverse | Fees | Net P&L | End |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1× | 6 | −0.084645 | 0.063215 | 0.05285604 | 0.10571223 | −0.30642827 | 9.69357173 |
| 2× | 4 | −0.058430 | 0.048580 | 0.07051415 | 0.14102855 | −0.31855270 | 9.68144730 |

All cycles lost. PF 0 in both cases. Maximum net drawdowns were 3.0643% and 3.1855%. The normal replica had two blocked attempts, locked at minute 57 and sold at 58. Stress had four blocked attempts, locked at 19 and sold at 20. Both stayed in cash. The two paths are alternatives. The fixed-size, fixed-time attribution subtracts spread, adverse execution and commission exactly once from the midpoint cash flows. Even the midpoint component lost money. No annualized Sharpe, daily growth or corrected confidence claim from one short sample.

## Inspect and reproduce privately

[Desk export](../../scripts/plot_reports.py) `0b446ba` and [terminal verifier](../../scripts/strat01_forward_four_hours.py) `19776d6`. The initial terminal command returned 1 because two helpers lacked the module qualifier. The regression test failed before correction. Qualifying the private path and exclusive writer fixed export without changing a selection, quote, clock or strategy. The replay now checks gaps against the previous arrival, separately from the previous decision clock. Original journals are unchanged.

Use Python 3.12 from repository root with the original private folders. Commands returned 0, repeated reports matched byte for byte. An independent pass recalculated costs, fills, cash and equity from the original observations. Private files stay outside Git.

```bash
set -e
export PYTHONPATH=src:.
p=../Arz-Spot-Forward-20261231
out=$(mktemp -d)
python3 scripts/strat01_forward_four_hours.py --mode endpoint --private-inputs "$p" --terminal-sha256 9ce9496abe6796f7c57de35605375c1a306ae06739fde55e0fa8a49a039607ef --out "$out/result.json"
sha256sum "$out/result.json"
p=../Arz-Spot-Scalp-20261231
out=$(mktemp -d)
python3 scripts/strat01_forward_four_hours.py --mode rotation --private-inputs "$p" --terminal-sha256 d92bd337bf5a4e90ada10d7656b1d054add98c7a76410d5ac64b185b4f664d9f --out "$out/result.json"
sha256sum "$out/result.json"
python3 scripts/plot_reports.py --session-inputs "$p" --terminal-sha256 d92bd337bf5a4e90ada10d7656b1d054add98c7a76410d5ac64b185b4f664d9f --studies .. --desk "$out/Arz-Trading-Desk-4h-20261231.html"
sha256sum "$out/Arz-Trading-Desk-4h-20261231.html"
```

* ETH `result.json` SHA-256 `64ec8beb4235dbeb4d54c30e3f384e972530ab25554372bc326772a8d6c4a0fb`
* Scalp `result.json` SHA-256 `1dd5ba02a17c7493df6d3a296ebadade68462e8bd1399a5ceaa5b352f53acee6`
* `Arz-Trading-Desk-4h-20261231.html` SHA-256 `ab95768d312ea28e9f540992e009905a6fa97ab443d59561876e59895462f901`

Choose a row to change the first chart. Choose either chart independently or use 3, 5 or 15 grouped observations. These bars summarize sampled midpoints. They cannot reconstruct intraminute trades. Play or drag the timeline to examine the account, select an attempt for its prior decision, quantity and costs, and export the visible events as CSV. Use 1×/2× for costs and Backtests for the [historical scalp](scalp_transfer_20261231.md) and [hourly study](binance_holdout_20261231.md). An unfinished export uses `--through N` with 0–239 in place of the terminal digest and never supplies an end result.

Keep the rejection. A technically reviewed new protocol, different experiment ID, independent samples and verified execution costs must precede any qualification. Live trading DISABLED, authorized capital zero.
