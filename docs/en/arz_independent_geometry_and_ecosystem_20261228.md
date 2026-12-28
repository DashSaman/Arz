# Arz — independent geometric robustness and external engineering review, 2026-12-28

## Scope and decision

This is bounded research-only work on the pinned, already-seen Oct 13 saved
holdout ledger set, not a new market backtest or a real trading session.
The recorded decision is **NO-GO**, real funds **$0**, live trading **DISABLED**.
No order, signer, new wallet, paid service or financial authorization is included.

## Reproducible new diagnostic

`scripts/strat01_geometric_robustness.py` independently reads 18 exact Git
blobs (nine equity/closed-cycle ledger pairs) from main at
`5aad1c1480b212caa784d570675ee9e94896de21`. It validates source identity,
strictly consecutive 4h marks, complete UTC midnight boundaries, finite
equity, cash plus marked-position reconciliation, absence of halted marks, and
unique closed trade identities. It calculates log whole-account returns over
full calendar days without imputing missing dates. Partial boundary days are
not silently treated as full days.

A fixed-seed circular moving-block bootstrap (seven-day blocks, 20,000
replicates per scenario, one-sided 5% family-wise percentile with Bonferroni
adjustment across nine diagnostics) targets geometric daily account return,
not arithmetic trade returns. This is an approximate serial-dependence
diagnostic on a short, already-seen dataset, **not** a proof of independence,
stationarity, selection-adjusted alpha, or valid prospective returns.

All 9 scenarios have 33 *complete UTC calendar days* of saved derived-mark
history. All have a non-positive lower diagnostic endpoint, all fail the 100
closed-cycle gate and none passes the combined numeric diagnostic. Illustrative
results:

| Strategy/scenario | Saved total marked return | Complete-day geometric | Family-wise lower estimate | Closed cycles |
|---|---:|---:|---:|---:|
| Mean reversion / baseline | +0.1427% | +0.0048% | -0.0906% | 4 |
| Mean reversion / doubled costs | -0.1777% | -0.0037% | -0.0961% | 4 |
| Momentum / baseline | -1.8463% | -0.0565% | -0.1708% | 6 |
| Trend / baseline | -2.4443% | -0.0680% | -0.1485% | 6 |

This addresses part of the numeric robustness-method work in blocker B10,
but does not complete the positive financial state transition adapter. No
qualified candidate or day is inferred. The exact upstream market inputs,
untouched OOS sample, execution costs and genuine paper uptime remain unproven.

Result file: `reports/strat01/2026-12-28-independent-geometry/diagnostic.json`.

Reproduce from repository root (choose a new output path):

```sh
PYTHONPATH=src:. python3 -m unittest discover -s tests -p test_strat01_geometric_robustness.py -v
python3 scripts/strat01_geometric_robustness.py --output /tmp/arz-geometric-new.json
```

Actual local focused result: 13 tests passed (including exact input ledger
identity, gap and timestamp refusal, deterministic bootstrap and all-nine
diagnostic rerun). No full-tree local suite is asserted.

## International open-source engineering review

Reviewed upstream designs are reference candidates, not evidence that any
project or default strategy makes money. No third-party code is vendored or
executed here. License labels below are upstream public license descriptions;
re-confirm exact revision, data terms and compatibility before adoption.

| Project / ecosystem | License note | Proposed Arz use |
|---|---|---|
| [Hummingbot / Gateway](https://github.com/hummingbot/gateway) | Apache-2.0 | Read-only standardized DEX quote/route/AMM adapter; no signer |
| [Web3 Ethereum DeFi](https://github.com/tradingstrategy-ai/web3-ethereum-defi) | MIT | Independent Uniswap quote and contract/interface verification |
| [Trading Strategy](https://github.com/tradingstrategy-ai/trading-strategy) / [Trade Executor](https://github.com/tradingstrategy-ai/trade-executor) | AGPL / dual-license terms vary | DEX dataset/benchmark outside Arz; no direct vendoring into MIT |
| [NautilusTrader](https://github.com/nautechsystems/nautilus_trader) | LGPL-3.0 | Deterministic event replay and latency/fill-model reference |
| [Freqtrade](https://github.com/freqtrade/freqtrade) | GPL-3.0 | Look-ahead, recursive warm-up and dry-run methodology, not source copying |
| [Jesse](https://github.com/jesse-ai/jesse) | MIT | Monte Carlo and random-entry control methodology |
| [VeighNa](https://github.com/vnpy/vnpy) (China) | MIT | Modular event-based architecture |
| [WonderTrader](https://github.com/wondertrader/wondertrader) (China) | MIT | Event processing, persistence and resampling |
| [WISEPLAT/backtrader_binance](https://github.com/WISEPLAT/backtrader_binance) (Russian-language) | MIT | Exchange-data benchmark design; CEX is not DEX execution |
| [Tinkoff Invest SDK](https://github.com/Tinkoff/invest-python) (Russian) | Apache-2.0 | Transport and async architecture reference only |
| [Nobitex API documentation](https://github.com/nobitex/docs-api) (Iran) | Public docs | Regional market-data reference; eligibility and terms separate |
| [Nobitex Mock Exchange](https://github.com/Amirhat/nobitex-mock-exchange) (Iranian ecosystem) | Not verified | Failure-injection architecture reference only |
| [Squid SDK](https://github.com/subsquid/squid-sdk) | Apache-2.0 | Authorized archive/event import and reorg-aware indexing |
| [Ethereum ETL](https://github.com/blockchain-etl/ethereum-etl) | MIT | Block, receipt and logs reconciliation |
| [CCXT](https://github.com/ccxt/ccxt) | MIT | CEX proxy cross-check only, never DEX fill evidence |

Do not treat StockSharp's current proprietary license, OsEngine's custom
license, or vectorbt's Commons Clause as MIT-equivalent licensing. Check
specific upstream revision and dataset redistribution terms before any reuse.

## Operational priorities from the review

1. A free public Base RPC is rate-limited/best-effort per [official Base documentation](https://docs.base.org/get-started/connect-to-base); it is not a reliable production data contract. Use an eligible, authorized, stable source or approved self-hosted node after capacity and data-retention validation, not endpoint cycling. [Base node](https://github.com/base/base); [snapshot retention](https://docs.base.org/specifications/node-operators/snapshots).
2. Validate chain/address/ABI independently; [Uniswap IQuoterV2](https://github.com/Uniswap/v3-periphery/blob/main/contracts/interfaces/IQuoterV2.sol) returns quote/estimate, not paid receipt. Never substitute quote for actual executed cost.
3. Attribute L2 execution, L1 data, operator (where applicable), slippage, failures and delay separately; refer to [OP Stack fee documentation](https://docs.optimism.io/op-stack/transactions/fees). Require both sides, a fixed-size timestamped follower quote and an adequate authorized observation path.
4. Pre-register new raw-data provenance, windows, hypotheses and comparison
   count before inspection. Use causal prefix/replay testing inspired by
   [Freqtrade lookahead analysis](https://docs.freqtrade.io/en/2026.3/lookahead-analysis/)
   and deterministic replay, never tuning the previously seen holdout.
5. Collect genuine contiguous paired data, independently recompute full-cost
   ledger and uncertainty, then qualify actual prospective paper days. No
   real-funded proposal is supported at this checkpoint.
