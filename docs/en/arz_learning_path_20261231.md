# Arz learning path and practical work · 31 December 2026

**Start with rows 1–5.** The working question is whether a signal adds value to the whole account after costs and risk limits. A trading video, a passing test or a gross return cannot answer that. Each row has an exercise and a stopping condition. Reviewed the linked external teaching material on 31 December 2026 Tehran. The repository snapshots and old experiment counts retain their original dates. No new market reads or third-party engine installs.

| Order and skill | Primary reading or code | Exercise and evidence needed |
|---|---|---|
| 1 · Market identity and permissions | [MIT Blockchain and Money](https://ocw.mit.edu/courses/15-s12-blockchain-and-money-fall-2018/), [Toobit §13.3](https://www.toobit.com/en-US/support/terms-of-service), [TradingView §3](https://www.tradingview.com/policies/) | Label venue, pair, asset identifiers, quote unit, UTC clock and allowed use. Leave Toobit access unverified and TradingView display-only. WETH/cbBTC on Base cannot price a centralized Spot fill. |
| 2 · Candles and availability | [Binance archives](https://github.com/binance/binance-public-data), [Arz normalize and read_sample](../../scripts/strat01_four_hour_spot.py) | Check hashes, distinguish µs from ms, drop the open tail and reject gaps, duplicates or an impossible OHLC. A missing request differs from a request with an empty result. S0 still needs 194 consecutive eligible pairs. |
| 3 · Orders, depth and small balances | [Binance filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md), [CCXT manual](https://github.com/ccxt/ccxt/wiki/Manual), [Arz rule_check](../../src/arz/spot_book_model.py) | Distinguish quantity step, notional floor and price tick. Reserve fees before rounding lots. Reject inadequate depth. With a 10-unit reserve, a 10-unit account has no spendable balance. A candle does not prove a fill. |
| 4 · Timing and leakage | [Freqtrade lookahead](https://www.freqtrade.io/en/stable/lookahead-analysis/), [warm-up sensitivity](https://www.freqtrade.io/en/stable/recursive-analysis/) | Compare a decision on a prefix with the same decision after changing all later prices. In the fixed study close i permits open i+2 at earliest. Do not warm up from outside a challenge. |
| 5 · Turnover and cost | [LEAN fees](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/transaction-fees/key-concepts), [Novy-Marx and Velikov](https://www.nber.org/system/files/working_papers/w20721/w20721.pdf), [fixed exercise](../../research/strat01/2026-12-31-four-hour-attribution.json) | Separate gross, commission alone, adverse price alone, both and double. Compare cash and hold at matching costs. The paper concerns equities. Borrow the diagnostic method only. |
| 6 · Fills and settlement | [NautilusTrader](https://nautilustrader.io/docs/latest/concepts/backtesting/), [Arz intake](../../scripts/strat01_spot_settlement_cost_intake.py) | Reconcile partial and multiple fills, remaining base, quote cash, fee asset and rejected/cancelled orders. Deduct execution shortfall once. Synthetic receipts never establish actual fees. |
| 7 · DEX execution | [Base network fees](https://docs.base.org/specifications/transactions/network-fees), [Ethereum gas](https://ethereum.org/developers/docs/gas/) | Reconcile L1 and L2 costs, failed attempts, quote expiry and received amount separately. Never charge network costs to a Spot replay or treat missing receipts as zero. |
| 8 · Whole-account risk | [MIT Portfolio Theory](https://ocw.mit.edu/courses/15-401-finance-theory-i-fall-2008/pages/video-lectures-and-slides/portfolio-theory/), [compound audit](../../scripts/compound_audit.py) | Include idle days and mark open holdings. For N complete days without flows use (end/start)^(1/N) − 1. Compare drawdown, closed cycles, PF and daily Sharpe with convention stated. A gap prevents that day from qualifying. |
| 9 · Chronological testing | [TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html), [Arz validation](strat01_quant_validation_20261104.md) | Use time-ordered folds with a gap covering outcome overlap. Keep the final block unseen. Count unique support separately from rolling starts. A previously viewed month stays exploratory. |
| 10 · Multiple testing | [Bailey et al.](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf), [Arz registry](../../reports/strat01/2026-10-31-all-strategies/registry_counts.json) | Log every attempted family and negative outcome. Preserve time dependence and correct for selection. A best window or alias cannot count as independent evidence. |
| 11 · Paper continuity | [Arz journal tests](../../tests/test_strat01_prospective_shadow_ledger.py) | Reproduce restart, duplicate, stale and damaged-journal cases offline. Preserve first observations. Source-only, replay and CI earn zero paper days. A changed runtime needs review and a distinct experiment ID. |
| 12 · Qualification | [Arz gates](../../scripts/verify_profitability_gates.py), [validated criteria](strat01_quant_validation_20261104.md) | Require ≥90 prospective days, ≥100 closed cycles, PF ≥1.5, maximum drawdown ≤10% and positive corrected lower bounds in ordinary and stress cases, plus executable evidence. H3 needs ≥200 cycles and H4 ≥180 days. No automatic capital authority. |

## Which repositories to study

The [13 October inventory](../../research/projects.csv) records source URLs, licenses and exact revisions for nine repositories. Use Freqtrade and its FreqAI module for leakage and training windows, freqtrade-strategies for hypothesis definitions, Jesse and OctoBot for independent event and strategy conventions, LEAN for costs, NautilusTrader for execution, Hummingbot for inventory and simulated balances, Gateway and trade-executor for DEX routing and expiry. See the [original comparison](engines_research.md). CCXT is an additional reference for symbols and precision. No upstream code or credentials are needed. Machine learning waits for an unseen evaluation period and a viable deterministic control.

The [31 October registry](../../reports/strat01/2026-10-31-all-strategies/registry_counts.json) held 164 entries across 32 labels, including 45 controls or references. These are historical counts. Before proposing anything new, check the family, window and costs against it and later work. [SMA20](four_hour_spot_20261231.md) remains rejected. The first lab below explains its failure without changing any trades.

## Lab 1 · What killed the SMA20 return?

**November lost money even before fees. In the shorter December sample, adverse execution alone erased the gross gain.** We held the signal, decision delay and full-allocation trades fixed on the previously inspected Binance Spot data. This is post hoc explanation, with no parameter search or new qualification.

A counts endings strictly above 10 USDT. B also requires beating buy-and-hold at the same costs. Columns give commission + adverse price move per leg in basis points (1 bp = 0.01%). Costs compound together. Do not add the two separate counterfactual losses. The 87,442 rolling observations overlap. The 368 disjoint symbol windows cover only 184 distinct times per asset, aligned from each sample start. The two assets share those times. No row is an independent success probability.

| | 0 + 0 | 10 + 0 | 0 + 5 | 10 + 5 | 20 + 10 |
|---|---:|---:|---:|---:|---:|
| A · 87,442 | 33,669 | 1,581 | 5,426 | 554 | 0 |
| B · 87,442 | 18,068 | 87 | 886 | 27 | 0 |
| A · 368 | 144 | 6 | 20 | 3 | 0 |
| B · 368 | 72 | 1 | 6 | 0 | 0 |

**Continuous, starting at 10 USDT per symbol and sample.** Each row follows one account without resetting every four hours. November covers the whole UTC month. The separate 999-minute sample spans 30 December 07:57 to 31 December 00:36 exclusive. No return bridges the missing weeks. Tiny fractional positions ignore minimum orders and reserve limits.

| USDT · UTC | n | 0 + 0 | 10 + 0 | 0 + 5 | 10 + 5 | 20 + 10 | Hold 10 + 5 | c (bps) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC · Nov | 2,719 | 8.4611 | 0.03679 | 0.55793 | 0.002426 | 6.96e-7 | 7.6608 | — |
| ETH · Nov | 2,780 | 7.2009 | 0.02771 | 0.44673 | 0.001719 | 4.11e-7 | 7.3615 | — |
| BTC · Dec 30–31 | 56 | 10.2212 | 9.1382 | 9.6646 | 8.6405 | 7.3043 | 10.4483 | 1.954 |
| ETH · Dec 30–31 | 62 | 10.2780 | 9.0794 | 9.6601 | 8.5335 | 7.0852 | 10.2736 | 2.211 |

For n closed cycles and gross multiple G, the single equivalent break-even cost on each leg is `10000 × tanh(ln(G)/(2n))` bps. A dash means loss with zero costs here. A path with no trades has no threshold either. These figures are hypothetical. They cannot establish actual fees, fills or permission at any venue. The 10 + 5 scenario needs about 15 bps per leg, far above both short-sample budgets. The signal remains rejected.

**Next exercise.** Before testing a distinct candidate, verify a lawful, previously unseen same-venue sample with matching quote times, minimum-order rules and authenticated fee and balance evidence. Freeze the hypothesis, execution lag, rejection rule, split, cost stress and comparisons first. No available independent holdout for this lab. No new paper experiment. Financial NO-GO, live DISABLED, authorized capital zero.

## Reproduction and limits

Main `39ff216`, prior result `7a09d92`, exercise `0d8dd92`, code `6faf3cf`. Use the retained files and original spot-replay.json from the [prior reproduction](four_hour_spot_20261231.md). Python 3.12 from the repository root in an isolated offline environment with pip. The first test run exposed missing functions and one 239-row test fixture. Corrected that fixture to 240 before implementation. The original replay reproduced byte for byte. An independent 48-digit Decimal account recalculated units and sale proceeds on each trade for the last and continuous paths, matching 80 balances and eight threshold cases. A separate integer cross-product comparison matched all five scenarios across all starts.

Control (38 entries), 297 focused tests, synthetic example, repository verifier and repeated attribution all exited 0. Linux full suite 2,295 passed, zero failed, four skipped. Three matrix cases passed separately on Windows. The remaining period test requires locked historical dependencies. Keep private files outside Git. Only source, public metadata and aggregate findings belong in this change.

| SHA-256 | |
|---|---|
| 0d8dd92 · [Plan](../../research/strat01/2026-12-31-four-hour-attribution.json) | `2c9a576e59a53e789a78a6fac0da0ab415407d0486ec5aa7067b4727d89846c5` |
| [Inputs](../../research/strat01/2026-12-31-four-hour-spot-inputs.json) | `11fecf2b7467a00398366dba931cfdf4419504e590ae156076900415523804a6` |
| spot-replay.json | `e0878f1817f3ec78480bb2a502a48346de7805de405338397d467c0184ec3753` |
| spot-attribution.json | `b5adf0527aba4e81f62f835c96f0bf98466c4619364dcf2889dda706bcb5ba12` |

```sh
set -e
export PYTHONPATH=src:.
out=$(mktemp -d)
echo "$out"
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_four_hour_spot tests.test_strat01_spot_settlement_cost_intake tests.test_toobit_spot_evidence tests.test_strat01_prospective_shadow_ledger tests.test_strat01_s0_source_preflight tests.test_verify_profitability_gates tests.test_risk_numeric_guards tests.test_strat01_paper_runtime tests.test_strat01_paper_backup tests.test_plot_reports_desk -q
python3 scripts/strat01_four_hour_spot.py --attribute --private-inputs ../Arz-Spot-4h-20261231 --out "$out/spot-attribution.json"
sha256sum "$out/spot-attribution.json"
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 scripts/compound_audit.py --csv data/SYNTHETIC_example_daily_returns.csv --initial 100
PYTHONPATH=src python3 scripts/verify_repository.py --output-dir "$out/verify"
git diff --check
```
