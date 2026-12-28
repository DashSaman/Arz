# STRAT01 — retained cost audit and public Base DEX fee reconciliation (2026-12-28)

**Research-only. NO-GO; authorized capital 0 USDC; live trading DISABLED.** Neither script can promote the existing paper-fill or investment gate. No wallet access, signed transaction, order, or transfer. This is diagnostic work against exact retained bytes, not proof of executable costs or compounding profit.

## Evidence actually recovered and checked

1. Audit of main commit `9843ccd2eb640a4c81c88b97903afe43bedc6c3c`: all 275 retained capture files checked against Git blob hashes and byte lengths listed in the pinned manifest. Of 538 quote records across 269 files, 510 were successful read-only 20-USDC BUY simulations (251 WETH, 259 cbBTC) and 28 were unavailable. None had a signal observation time, verified +60-second follower delay, paid L1/L2, failed-attempt cost, quote-to-inclusion slippage, or realized PnL. No qualifying BUY+SELL pair or paid fee of our own strategy.
2. Historical probe from **unmerged** draft PR #28 at commit `3c18794231354b5e1ce2a92fedf88ba7067b301b`, block 53047410. The retained same-block roundtrip Quoter returned 19.979985 USDC for WETH and 19.979371 USDC for cbBTC against 20 USDC input: gaps 0.020015 and 0.020629 USDC before network costs. These are not fills or +60-second strategy follower pairs. Source [historical run](https://github.com/DashSaman/Arz/actions/runs/40142483424); source bytes verified locally against the pinned Git object and SHA256.
3. 260 retained gas oracle records, with 251 blocks matched to the observed WETH quote. A **partial hypothetical** one-transaction scenario fixes unsigned size at 300 bytes, uses observed L1 oracle upper-bound response and L2 base fee, and converts using the same-block *biased* 20-USDC/WETH quote-implied rate. It deliberately omits unknown priority, operator, actual gas/size, approval, failure, postquote slippage/MEV, operations and unbiased conversion. The numbers are neither actual fee totals nor reliable actual-cost upper/lower bounds.

| Assumed L2 gas units | Min USDC | Median USDC | Max USDC |
|---:|---:|---:|---:|
| 100,000 | 0.000680 | 0.000866 | 0.094394 |
| 200,000 | 0.001353 | 0.001727 | 0.178966 |
| 350,000 | 0.002335 | 0.003017 | 0.305825 |

## New public event/transaction fee reconciliation

A bounded sample of 300 latest pool trade events per asset (600 total) was recovered through the GeckoTerminal connector (normalized without trader addresses). Per-pool metadata is pinned in the aggregate. Strategy BUY/SELL means USDC→asset / asset→USDC; provider `kind` has a different orientation for WETH, so token addresses rather than the label determine direction. The diagnostic selection takes the closest exact USDC amount to 20 within inclusive 15–25 USDC separately per asset/side, breaking ties by event ID. This is not an exact $20 USD sample, a representative fee distribution, or a strategy simulation. WETH: 98 BUY, 202 SELL; among those, 0 BUY and 4 SELL in band. cbBTC: 139 BUY, 161 SELL; among those, 5 BUY and 2 SELL in band.

Three public indexed Base Blockscout transactions were reconciled to selected Swap logs using signed ABI `amount0`, `amount1` integers, token order and exact USDC atoms, event transaction hash, block, time and index. In the WETH SELL record provider rounded WETH display amount is 10 wei below ABI (last displayed decimal place is 100 wei; within half a place), which is explicitly not exact. Both cbBTC amounts and all USDC amounts match exactly. The retained explorer data are normalized indexed records, **not an independent raw RPC receipt**. The aggregate contains the public transaction/log URLs and source file digests.

| Public event | Actual USDC flow at selected pool | Reported L2 wei | Reported L1 wei | Indexed actual fee wei, L1+L2 | Illustrative USD at current explorer rate |
|---|---:|---:|---:|---:|---:|
| [WETH SELL](https://base.blockscout.com/tx/0xd634732a2bc5308a0101293f15c1ef5e6db413b1c5f8502c638f561205ae2688) | 21.014322 | 4998658000000 | 3687939181 | 5002345939181 | 0.00800680493371250041 |
| [cbBTC BUY](https://base.blockscout.com/tx/0x3eb2f59ac200ea89291587f4a3264ffad638a9e156c0b337e324d2ac5765e4e2) | 19.714026 | 14878322979195 | 3085308320 | 14881408287515 | 0.02381933091907938415 |
| [cbBTC SELL](https://base.blockscout.com/tx/0xd4874b3aa6e3997b37f66eb6eab0788756c579df01d9cfc6252e3e6509eb1fb6) | 17.920942 | 996412500000 | 754267401 | 997166767401 | 0.00159607509956971461 |

For all three, `gasUsed*effectiveGasPrice = gasUsed*baseFee + gasUsed*(effectiveGasPrice-baseFee)`, each reportedly matching explorer burn and priority fields, and indexed `fee.value = L1+L2`. **Operator fee field absent → UNKNOWN**, not zero; equality alone does not authenticate completeness or wallet-paid cost. Historic FX is null, only explorer *current* ETH/USD 1,600.61 was available; the final column is arithmetic illustration, not historical USD or exact ETH/USDC. These are unrelated whole transactions, not cost attributable to the selected swap leg. In particular WETH SELL had two same-pool events in the sampled transaction; cbBTC BUY further indexed logs were paginated. Do not divide/allocate arbitrarily or sum these unrelated fees into a roundtrip. Unobserved failed attempts, approval, route and actual postquote slippage/MEV, operations, operator, historical FX, and strategy quote matching remain open. No own wallet fee proof.

## New fail-closed normalized dossier

`src/arz/follower_cost_evidence.py` requires exact byte-bound normalized evidence for each completed 4h signal and each correct Base market route (Uniswap V3 500 ppm pools). It uses the project profile: signal observation after aligned candle close and no more than one hour late; both quote and quoted block timestamp 60–90 seconds after *that signal's* first observation; a later SELL signal/candle/block; exact 20,000,000 USDC atoms BUY and exact BUY output atoms SELL. Firm quotes require live validity at their observation. No same-block quoter or indicative quote is sufficient for complete conditional economics. Caller-supplied digest binds normalized bytes, **not provider authenticity**, nor block/time/route truth. Synthetic and unverified local profiles only; no authenticity override. No arbitrary historical interpolation or use of public unrelated transaction as strategy receipt.

Quote output already embeds pool fee, route fee (or explicit zero), spread/impact; never subtract embedded amounts again. Conditional roundtrip result is SELL quoted output minus 20 USDC input minus **nonembedded** BUY+SELL costs. Network component uses L1, L2 gas units times (base + priority), and operator; checks declared pre-Isthmus/Isthmus/Jovian formula (see [Isthmus](https://specs.optimism.io/protocol/isthmus/exec-engine.html), [Jovian](https://specs.optimism.io/protocol/jovian/exec-engine.html)), but still does not verify Base fork activation/source authenticity. The network component binds to quoted block and an as-of ETH/USDC rate; rounds wei-to-USDC upward to atoms. Explicit evidence digest even if zero. Distinct additional bound slots: approval, failed attempts, postquote adverse movement including MEV, operations. Any unknown, absent source or nonfirm quote leaves net null; invalid causal/identity/math input rejects. Double additional modeled costs is **not** doubled embedded-route cost or a full 2× stress test. Complete arithmetic still does not establish a firm executable wallet-specific quote or incurred costs; all proof flags and paper-fill qualification remain false.

## Reproduction

All paths relative to repository root, offline. The aggregate JSON reports are in `reports/strat01/2026-12-28-cost-dossier/`. Keep provider records only where authorized, and use exact retained source bytes; querying latest trades later will not reproduce the pinned snapshot. No raw provider trade array or private wallet/spender data is embedded in this release. Source digests/metadata are in the report. Successful run: 27 synthetic follower tests, 25 synthetic public-sample tests, both actual aggregate reruns byte-identical.

```sh
PYTHONPATH=src:. python -m unittest discover -s tests -p test_follower_cost_evidence.py
PYTHONPATH=src:. python -m unittest discover -s tests -p test_public_pool_cost_sample.py
PYTHONPATH=src:. python scripts/strat01_follower_cost_dossier.py audit \
  --root /path/to/retained-main-capture-tree \
  --manifest reports/strat01/2026-12-28-cost-dossier/pinned-capture-git-blobs.json \
  --same-block-probe /path/to/pinned-pr28-verified_rpc_probe_v2.json --output /new/path/retained-report.json
PYTHONPATH=src:. python scripts/strat01_public_pool_cost_sample.py \
  --trades-dir /path/to/retained/trades --explorer-dir /path/to/retained/explorer \
  --output /new/path/public-report.json
PYTHONPATH=src:. python scripts/strat01_follower_cost_dossier.py validate \
  --dossier /path/to/normalized-dossier.json --output /new/path/validation.json
```

A SHA256 match establishes local byte identity, not independent provider provenance. Next work needs original authenticated follower BUY/SELL quote evidence with independent time/block and amount binding, actual raw receipt and fee configuration or independently validated conservative costs, then locked out-of-sample, 2× all-in stress, failure/MEV and capacity/compound tests. Current research result: **cost evidence partial, economic proof unavailable**.
