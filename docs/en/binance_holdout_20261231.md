# Binance Spot hourly holdout · 31 December 2026

**Reject all three rules.** Only volume expansion beat cash at ordinary costs on the held-out interval. It lost money at double costs, stopped on the daily loss limit and had only 44 closed trades. The corrected growth bounds were negative. The uninterrupted accounts all lost money. No qualified days, no capital, real execution disabled.

## What was frozen

Start from `7a7480a` on the research branch, with main `39ff216`. [Plan](../../research/strat01/2026-12-31-binance-holdout.json) committed in `cd8cda3`, [code](../../scripts/strat01_binance_holdout.py) frozen in `4fd13a7`, [input digests](../../research/strat01/2026-12-31-binance-holdout-pins.json) committed in `b22cfe6` before scoring. The development result preceded retrieval of the reserved months. Original monthly ZIPs, published checksums, HTTP dates and request/receipt times remain outside Git. First request 01:55:31 UTC, first test request 02:00:53, last receipt 02:03:34 on 31 December.

The [Binance public Spot archive](https://github.com/binance/binance-public-data#klines) yielded 136 verified months across LINK, LTC, SOL and XRP against USDT, 24,840 hourly bars each, 99,360 in total. Check UTC open, inclusive close, ms before 2025 and µs thereafter, turnover, OHLC and continuity. No filled gaps. No prior use of these exact pairs was found in the repository search. Other studies used overlapping calendar regimes. Selecting surviving names limits independence. The present [filter snapshot](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) is a proxy for past rules.

January 2024 supplies history. Development spans February 2024 through June 2025. Fixed slices of February–June, July–December and January–June carried state forward. Development ends at 1× / 2× were 92.71590 / 92.38431 for trend, 91.97781 / 91.79837 for recovery and 95.58928 / 92.56533 for volume. The 1× volume path still held LINK. Treat its end as a net mark. The reserved 488-day account starts flat on 1 July 2025 and ends after 31 October 2026 UTC. A separate 1,004-day account starts on 1 February 2024 and never resets. No pooling overlapping paths, repeats or cost replicas.

## Decisions and measurements

At 00 and 12 UTC use only closed bars. Rank a dip in a rising seven-day trend, a two-hour recovery after relative weakness, or volume expansion in the same six-hour UTC slot with a strong finish. Each rule has its own 100 USDT account. Trade at the open after one full hour, with planned exit ten hours after entry. One long, volatility-sized, up to 20 USDT and 20% of cash, reserve 10. Enforce lot steps, 5–25 notional, liquidity, fee and entry limits. Permanently lock entries at a 3% daily loss or 8% peak drawdown. Observe conservative high then low, request delayed liquidation and keep retrying blocked exits.

Each side includes a 10 bp quote fee rounded up, 2 bp half-spread, 3 bp impact and 5 bp additional slippage. Stress doubles all four. Fill prices include the price penalties once. These are assumptions. No actual spread, private settlement, rejection or partial execution costs were verified. No DEX gas, Toobit data or USD parity assumption.

| Model | Cost | End | Geo %/day | DD % | PF | Sharpe | Closed | L7 %/day | L30 %/day | 1004d end |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| trend_pullback | 1× | 92.50870 | −0.01596 | 8.062 | 0.556 | −2.348 | 145 | −0.03644 | −0.03982 | 92.71590 |
| trend_pullback | 2× | 92.05346 | −0.01697 | 8.069 | 0.410 | −2.891 | 100 | −0.03968 | −0.04534 | 92.38431 |
| relative_recovery | 1× | 98.44946 | −0.00320 | 4.132 | 0.668 | −0.539 | 29 | −0.02644 | −0.02604 | 91.97781 |
| relative_recovery | 2× | 97.01584 | −0.00621 | 4.857 | 0.448 | −1.021 | 29 | −0.02914 | −0.03106 | 91.79837 |
| volume_expansion | 1× | 102.11339 | +0.00429 | 7.055 | 1.362 | +0.541 | 44 | −0.02919 | −0.02476 | 95.18961 |
| volume_expansion | 2× | 99.73734 | −0.00054 | 7.489 | 0.961 | −0.050 | 44 | −0.03428 | −0.03158 | 92.56533 |

All columns except the last concern the 488 days. End minus 100 is the net return in percent. Geo is (end/100)^(1/days) − 1, including idle days, with no external flows. DD is peak-to-trough. PF uses closed net wins divided by absolute net losses. Sharpe uses simple daily returns, sample SD, zero risk-free and √365. L7 and L30 are one-sided 95% circular-block daily log growth lower bounds converted back to simple rates, 20,000 draws, seed 20261228, Bonferroni denominator 268. This cannot remove all researcher selection. Cash ends at 100. Single-asset holds capped at 20 with the same costs end respectively at 97.422 / 92.907 / 92.356 / 91.158 for LINK / LTC / SOL / XRP, or 97.348 / 92.842 / 92.292 / 91.196 at 2×.

The 1× continuous volume path recorded 5,473 failed hourly sale attempts on just two positions. A 0.036 LTC purchase for 5.14197684 gross accounted for 1,016, and 0.24 LINK for 5.10029520 accounted for 4,457. Each slipped below the modeled minimum. The new [transfer preflight](../../scripts/strat01_scalp_transfer.py) checks sale eligibility after a 10% reference decline before entry. Both examples fail the check. It cannot guarantee liquidity or prevent larger losses. No change to prior executions.

## Reproduce privately

Python 3.12 from repository root with original receipts. All commands returned 0. Both JSON outputs reproduced byte for byte. An independent 48-digit Decimal pass matched signal selection, all 3,509 fill rows including overlap and cost copies, daily balances, fee totals, PF and growth across the 18 paths.

```bash
set -e
export PYTHONPATH=src:.
out=$(mktemp -d)
p=../Arz-Spot-Holdout-20261231
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_forward_four_hours tests.test_strat01_spot_scalp tests.test_strat01_binance_holdout tests.test_strat01_spot_flow tests.test_strat01_four_hour_spot tests.test_plot_reports_desk tests.test_engine tests.test_core tests.test_risk_numeric_guards tests.test_strat01_candidate_evidence_intake tests.test_strat01_prospective_shadow_ledger tests.test_strat01_spot_settlement_cost_intake tests.test_verify_profitability_gates -q
python3 scripts/strat01_binance_holdout.py --private-inputs "$p" --index "$p/first-receipts.json" --index-sha256 6c9722731042bad8190620cbfee7b506c675ec0db55ade3c7c653882e7e996f8 --out "$out/development.json"
python3 scripts/strat01_binance_holdout.py --final --private-inputs "$p" --index "$p/combined.json" --index-sha256 d3b3960f32241676b0ddcd69f6413e87bd6e30dfe3b01c26c3122f1360f58864 --out "$out/final.json"
sha256sum "$out"/{development,final}.json
```

* `development.json` SHA-256 `c169f210a10341f8a654bd2515281a644de9b262417e164ba5c14ded96216102`
* `final.json` SHA-256 `6be5b270533b7787d040f32e6be7eef9272f28f9ed0f445a2aba7ad5b49a06f1`

Retire these data for selection. A distinct reviewed hypothesis requires a new identifier, untouched same-venue observations, verifiable fills and settlement, cash and holding comparisons, positive adjusted bounds at both cost levels, PF ≥1.5, DD ≤10%, no risk lock or unresolved exits, at least 100 closed trades and 90 qualified prospective days. H3 needs 200 closes and H4 needs 180 days. Preserve old journals. No new experiment activated.
