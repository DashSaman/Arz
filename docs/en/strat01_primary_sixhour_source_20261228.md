# Primary Coinbase six-hour source extension and second live cross-resolution diagnostic

Reviewed main b7630d0b9053427a1bfed0f1b9956871a1daca79 (PR108). No account access, actual order, funding, provider cooldown bypass or Toobit data. No production config, state or workflow changes.

## Historical primary source extension

On December 28, 2026 UTC, ten authorized data-connector capabilities returned normalized primary Coinbase Exchange six-hour buckets for BTC/USD and ETH/USD from 2018-01-01 00:00 UTC through 2026-12-27 18:00 inclusive (end close 2026-12-28 00:00 UTC). Connector-reported observations are retained in page receipts; 44 upstream requests per asset (88 reported altogether), no repeated charged source requests. Retained workspaces were read as normalized CSV slices; the first failed local oversized command did not repeat the underlying page request. Full retained source envelopes did not carry HTTP statuses; those are explicitly null, not imputed 200. This is primary CEX spot reference history, not raw authenticated transport bytes, Toobit/DEX, first publication or executable market fills.

| Asset | Expected | Emitted and valid positive-volume | Missing | Zero volume |
|---|---:|---:|---:|---:|
| BTC/USD | 13,132 | 13,131 | 1 | 0 |
| ETH/USD | 13,132 | 13,132 | 0 | 0 |

Total 26,263 observed buckets out of 26,264; BTC missing 2018-08-10 06:00 UTC, source marked sparse. The single missing pair is never synthesized, and that UTC day is excluded from a contiguous full-day segment. 13,131 aligned positive-volume six-hour pairs, two exact complete-day runs: 221 days 2018-01-01 through 2018-08-09, and 3,061 days 2018-08-11 through 2026-12-27. No other gaps, duplicated timestamps, nonfinite or invalid OHLCV rows. Historical price inputs are not republished. Ten page receipts, combined data digests, exact UTC ranges and missing grids in [aggregate source audit](../../research/strat01/2026-12-28-primary-sixhour-source-audit.json).

Coinbase docs [completed-bucket schema and limitations](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles) explicitly caution that history can omit intervals. Do not equate this unusually high retrospective coverage with online availability or actual trade economics.

## Current spot diagnostic

At approximately 11:30:23 UTC the independent Coinbase source was rechecked: 4 HTTP 200 responses across the two markets (25 hourly buckets each and fresh level-2 order-book observations). Excluded each unclosed hour. Exactly 24 complete and contiguous positive-volume hourly candles per asset, ending 11:00 UTC. In both markets the two complete overlapping 6-hour buckets of December 27 (12:00 and 18:00 UTC opens) were computed from six full hourly OHLCV records and matched independently collected 6-hour numbers **exactly including volume**. This verifies consistency at two resolutions within the same source, not independent venue pricing proof.

Book ages 1.426722 s (BTC/USD), 1.953698 s (ETH/USD), observation span 24 ms; quoted difference 0.002071 and 0.260423 basis points. Best-level displayed notional hypothetically sufficient for 20 USD both directions; no fill, executable-cost proof or actual transaction. [Live cross-resolution machine receipt](../../research/strat01/2026-12-28-live-cross-resolution-spot-health.json). The earlier 01:36 Coinbase point check is a different snapshot, not continuous monitoring across intervening hours. DEX and Toobit remain separately unverified.

## Offline verification

- Source audit checks exact combined hash and byte-concatenation from ten pinned page receipts, source URL/identity, requested grid, observed time, explicit sparse marker and absent cursor, numeric price/volume invariants, full-day segments.
- Cross-resolution audit uses prior merged Coinbase point-check logic and aggregate exact Decimal OHLCV; it requires at least two overlapping completed 6h windows each pair with zero mismatches; no fictional same-hour fills.
- 21 targeted synthetic test methods passed; both actual aggregate JSON results reproduced byte-identically on second local invocation. Source report SHA-256 b82e65275d399ceb81fe78f2dcc225e6087bad3a8a696b91831f9ce2ccaa18e0; live receipt SHA-256 a58934b81295d3541477827dd138f34c275719e58002defa88ad893223870fe3.
- Commands with authorized local source copies (no network):
  ```
  PYTHONPATH=src:. python -m scripts.strat01_primary_sixhour_source_audit --input-dir /path/to/authorized_inputs --output /tmp/source.json
  PYTHONPATH=src:. python -m scripts.strat01_primary_spot_cross_resolution_health --source /path/to/authorized_live_snapshot.json --historical-inputs /path/to/authorized_inputs --output /tmp/current.json
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_primary_sixhour_source_audit.py
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_primary_spot_cross_resolution_health.py
  ```

Financial NO-GO, cost unverified, authorized capital 0, real trading disabled; no qualified prospective paper days generated by retrospective or current point diagnostics.
