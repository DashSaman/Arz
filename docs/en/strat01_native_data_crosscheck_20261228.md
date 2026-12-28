# STRAT01 — exact Base pool native data cross-check (2026-12-28)

**Research only / NO-GO / real capital USD 0 / live trading disabled.** This is an independently repeated source-integrity and cross-provider candle comparison, plus an offline tool for a future properly authorized raw-log export. It is not proof of profit, fee completeness, raw on-chain history completeness, current executable quotes or prospective observation days.

## Coverage and comparison

The two pools are Base (chain 8453), Uniswap v3 fee 500 ppm:

| Base asset | Pool | Token0 → Token1 |
|---|---|---|
| WETH | `0xd0b53d9277642d899df5c87a3966a349a798f224` | WETH (18) → USDC (6) |
| cbBTC | `0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef` | USDC (6) → cbBTC (8) |

The existing factory/token identity observation is pinned in `reports/strat01/2026-10-27-base-identity-observed.json`, SHA256 `81d6b7597f4767f540bbfd4ec7b2a85d9b12f8122c93d1234145cb206597faa9`.

Independent checks read the retained typed GeckoTerminal responses, verify their page URLs, metadata and byte hashes, reject inconsistent OHLC/timestamps, remove one exactly agreeing page overlap and the one not-yet-completed last slot per asset, then require exact equivalence with the normalized price CSV. Both assets yield 1,998 consecutive paired 4-hour UTC slots (3,996 asset rows), starting 2026-01-29 00:00 and ending 2026-12-28 00:00 UTC exclusive, without filling missing bars. Four typed pages yielded 4,000 records in total. The next older-page retrieval returned a nonretryable 502; historical scope outside this window is unverified. The data are exchange-indexed candles, not an authenticated and complete Ethereum/OP Stack receipt-log export. The exact typed output bytes are pinned; upstream HTTP body bytes were not independently captured.

The earlier retained Trading Strategy candle archive has 125 pairs, 43 of which met the original one-hour timely capture test. All 125 exact UTC bar starts overlap the new historical provider coverage. The latter also has historical prices for the 246 previously missing slots in the older 371-slot requested grid. This does **not** make them original first-seen observations or qualified paper days. No time shift or interpolation was used in comparison.

| Asset | Close median abs diff | Close p95 abs diff | Close max abs diff | High p95 abs diff | Low p95 abs diff |
|---|---:|---:|---:|---:|---:|
| WETH | 0.0490% | 0.0588% | 0.1454% | 0.7387% | 0.4589% |
| cbBTC | 0.0480% | 0.0921% | 1.6777% | 2.114% | 5.555% |

cbBTC low maximum absolute relative discrepancy is 7.076% and high maximum is 3.349%. Relative difference = 100 × (new token-quote candle price / retained candle price - 1); reported magnitudes are calculated on these exact matches. The divergence could relate to quote normalization, filtering or candle construction, without assuming USDC=USD. No volume comparison because equivalent units/methodology were not independently proven. These are source consistency diagnostics, **not** same candle identity, exact fill, slippage, stop execution, drawdown or profitability proof.

Reproduce with repository root and private source inputs (no external raw prices redistributed in this aggregate):

```bash
python scripts/strat01_native_provider_crosscheck.py \
  --retained PRIVATE_OLD.csv --native PRIVATE_NEW.csv \
  --audit PRIVATE_SOURCE_AUDIT.json --pages PRIVATE_PAGES \
  --out NEW_REPORT.json
```

Source byte pins:

- Retained archive CSV `a4ca959dc0ee03f0f1cd624add5384d16ed6347431d7f35edf37ebbf2bb90d98`
- Native normalized CSV `0d6e9aebff641b1e7cb929e35fc5903cc8b0efe55e595eaab93e680bb1cd46cf`
- Native audit JSON `b68d87a301962a58574bfe771fd21099419d33a45879d3fc22d1b1444c2d7058`
- Aggregate independent output `cc4b4c9c37f166e4fc03820f8083aad53bd833144845d580179c67e3938c1060`

## Raw Swap reconstruction, for a future authorized source

Two plausible official sources were identified (availability and access terms must be rechecked before actual use): [AWS Public Blockchain Open Data](https://registry.opendata.aws/aws-public-blockchain/) (SonarX Base path `s3://aws-public-blockchain/v1.1/sonarx/base/`); [SQD Base](https://sqd.dev/chains/base/) and [SQD Portal EVM schema](https://docs.sqd.dev/en/portal/evm/api). Neither actual full raw log export was obtained: these hosts were outside the managed shell's allowed network routes; no proxy, hidden endpoints, paid service or access-control workaround was attempted. Connector and local project-directory discovery did not reveal a separate historical log archive. To avoid falsely treating a parser as verified historical data, the raw-log path remains explicitly unproven.

The offline tool accepts a manifest with **exact** field names:

```json
{
  "schema_version": 1,
  "dataset_class": "BASE_SWAP_EXPORT_PROVIDER_COMPLETENESS_UNVERIFIED",
  "chain_id": 8453,
  "fee_ppm": 500,
  "pool_addresses": {
    "WETH": "0xd0b53d9277642d899df5c87a3966a349a798f224",
    "cbBTC": "0xfbb6eed8e7aa03b138556eedaf5d271a5e1e43ef"
  },
  "swap_topic": "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67",
  "source": "provider name without credentials",
  "from_block": 0,
  "to_block": 1,
  "start_utc_inclusive": "2026-01-29T00:00:00Z",
  "end_utc_exclusive": "2026-01-29T04:00:00Z",
  "retrieved_utc": "2026-12-28T00:00:00Z",
  "headers_sha256": "REPLACE_WITH_EXACT_SHA256",
  "swaps_sha256": "REPLACE_WITH_EXACT_SHA256"
}
```

This manifest is a schema example only: replace placeholder block numbers and digests with real data from the same authorized source. UTC brackets must align to the 4h grid; selected block range must begin before start and extend to or after end. Header NDJSON must contain every contiguous block, line-by-line ascending, with exactly `{"header":{"number":integer,"timestamp":integer,"hash":"0x...","parentHash":"0x..."}}`. Sparse Swap NDJSON consists of block rows with exactly `header` (same shape) and a nonempty `logs` array. Each log has exact `address,topics,data,logIndex,transactionIndex,transactionHash` ABI fields (integer indices, 0x hex). Each sparse block must match the corresponding continuous header. Retain the source's exact unmodified bytes or pin a separately documented transformation. Reference event: [Uniswap v3 IUniswapV3PoolEvents.sol](https://github.com/Uniswap/v3-core/blob/main/contracts/interfaces/pool/IUniswapV3PoolEvents.sol).

```bash
python scripts/strat01_base_swap_reconstruction.py \
  --manifest PRIVATE_MANIFEST.json --headers PRIVATE_HEADERS.jsonl \
  --swaps PRIVATE_SWAPS.jsonl --csv-out NEW_OBSERVED.csv \
  --report-out NEW_STRUCTURAL_REPORT.json

python -m unittest discover -s tests -p test_strat01_base_swap_reconstruction.py
python -m unittest discover -s tests -p test_strat01_native_provider_crosscheck.py
```

The parser performs signed ABI amount decoding, exact Fraction arithmetic, token-decimal orientation, source hashes and structural header/log ordering checks. It computes OHLC of observed **post-Swap marginal** USDC per base token; separate trade-ratio OHLC from exact absolute pool deltas (includes the historical swap's input pool fee; not account PnL); and summed raw atomic volume. Zero-side events do not fabricate ratios. No-event intervals remain missing. This does not rehash block headers, verify receipt roots or provider omission, prove chain ID or finality, obtain pre-trade boundary quotes or show our follower's costs. Code paths are tested on clearly synthetic fixtures and no synthetic output is historical evidence. A valid authorized complete export still needs independent receipt/completeness checks and reconciliation against provider OHLC before strategy activation.

No credentials, wallet changes, spending, or live trading were performed.
