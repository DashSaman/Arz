# Independent primary spot feed — point-in-time operational diagnostic

Anchor: main e12ded91315e9ee93361538b2e685ffa7edfa820. Observation: 2026-12-28 01:36:50 UTC. This is a separate Coinbase Exchange diagnostic, not native Base DEX, Toobit data, a paper cohort, or guaranteed uptime.

Via an authorized data connector, four source requests returned HTTP 200: 25 hourly buckets each for BTC-USD and ETH-USD, and timestamped level-2 depth snapshots truncated to five levels per side. The current unclosed hour was excluded independently in both. Each completed 24-hour window contains 24 aligned, positive-volume, finite OHLCV rows ending at 01:00 UTC. Against the prior source export (pinned hashes in the receipt), all 23 shared completed candles per symbol match exactly, with no gaps or duplicate candles in this short diagnostic range. The 24th completed hour is newly obtained; it has not been appended to a frozen backtest or retrospective paper journal.

| Market | Book age at observation | Quoted spread, basis points | Hypothetical 20 USD notional depth at best bid and ask |
|---|---:|---:|---|
| BTC-USD | 0.899882 s | 0.002043 | sufficient |
| ETH-USD | 1.943734 s | 0.891981 | sufficient |

Both books were timestamped, uncrossed, positive, non-auction and ordered. Source timestamps for the four responses span 50 ms. Spread is a point-in-time quoted difference, NOT exact future executable cost, maker/taker commission, or Toobit cost. No actual or simulated order was sent, no account was accessed and no fees were assumed from this observation. Neither this snapshot, previous historical source diagnostics nor the source-only shadow can count toward financial paper days. One completed window cannot establish future service reliability.

Machine receipt: [aggregate only](../../research/strat01/2026-12-28-independent-coinbase-spot-health.json). Normalized connector responses and prior raw export retained locally during the audit, with SHA-256, source URL and request IDs recorded. Vendor raw OHLCV/books not published in the repository. Reproduction requires authorized acquisition/retained exact inputs. The offline verifier checks source identity and exact URL/range, HTTP status, duplicate-key rejection, uniqueness, common completed UTC cutoff, complete UTC alignment, finite positive OHLCV and volume, at least 20 matching previous candles per asset, ordered uncrossed books, ten-second timestamp age and source observation span. Source and clock uncertainty remains; the 10s snapshot rule is a diagnostic threshold, not a financial parameter.

Command (local retained exact inputs):
```
python scripts/audit_independent_coinbase_spot.py --source <authorized-normalized-source.json> --prior-dir <authorized-prior-export-directory> --output <aggregate-output.json>
python -m unittest discover -s tests -p test_audit_independent_coinbase_spot.py -v
```
18 synthetic tests passed locally. No continuous acquisition schedule or new source binding was installed. Source documentation: [Coinbase Exchange candles](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles), which notes candles may be incomplete and real-time monitoring should use trade/book endpoints with WebSocket. A new approved source must receive a separately registered prospective identity and review; no retroactive fill or workaround to the existing DEX source cooldown.

NO_GO / COST_UNVERIFIED / $0 / DISABLED. No production config or guard changes.
