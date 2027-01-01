# Arz offline trading desk and trend confirmation · 31 December 2026 Tehran

**Reject the filter.** Seven closes and negative adjusted lower bounds leave the positive whole-period result unconfirmed. The shorter simulation loses at both cost levels. Authorized capital $0. Live trading DISABLED. No real P&L estimate or new paper credit.

[main 39ff216](https://github.com/DashSaman/Arz/commit/39ff216eace4c6c40ccef2d9e638c7fa5c1fb60b) · [freeze dc8286f](https://github.com/DashSaman/Arz/commit/dc8286f18b10dec657f4132483842f05c303a8e1) · [code 6f00f56](https://github.com/DashSaman/Arz/commit/6f00f56bab5baed7a406c75ae2e04965fc9e350e)

## Open the desk

Run the commands below on Linux or WSL with Python 3.12. Open the private HTML in a browser on any platform. The existing journal requires POSIX file checks during export. The file is self-contained and contains retained market observations. Keep both outputs outside Git and do not publish them. Existing paths are refused. The existing plot command without options is unchanged.

* Choose a period, then a strategy and cost row. Rank, fees and account details span the selected window. The account slider replays historical marks, completed trades and equity. Rings denote simulated entries and dots denote exits. Marks can include unsold positions. The filter dialog includes every comparison and its account details. A dash means unavailable.
* Select WETH or cbBTC for the nine diagnostic tiles. Click a tile for its definition. Both 4h charts have independent market playback from the account, linked cursors, window controls, expansion and a UTC spacing switch. The default compresses missing intervals. Market checks and source activity summarize the entire archive. The November V5 snapshot is preserved under the footer link.
* 277 Base source files give 125 complete pairs out of 385 expected slots, 43 timely within an hour and a longest run of 5/194. Last complete close 10 December 08:00 UTC. No fabricated candles, interpolated signals, book depth or trades. Two source-only events, zero qualified days. The two chart pools are later than the simulated account, so trade markers belong only on the account. Toobit data and actual all-in costs remain unverified.

## One frozen exploratory comparison

The [replay](../../scripts/strat01_trend_confirmation.py) uses the [existing 24-account audit](../../scripts/mission03_quant_reaudit.py). The original 999-bar CSV is unavailable. The input is the saved sequence of simulated WETH/USDC buys, exits and marks. Original candlestick signals cannot be regenerated. Both reference cases in the final window and the full 1× path reconcile to every archived fill and mark. Full 2× reprices fixed opportunities. No claim of independent OOS or contemporaneous executable quotes.

At an existing mean-reversion (MR) entry at time t, require $5 or more marked in the normal-cost trend account at t−4h. That bar opened at t−8h. Abstain on missing history. Skip the entire vetoed cycle. Use the existing Portfolio and Risk code with $100 simulated cash and $20 notional. Model 5 bps commission, 10 bps directional slippage and $0.01 gas per leg, or twice all three. No double charge for slippage. Cap orders at previously accepted notional. No measured volume is inferred. A 3% daily or 10% peak lock on available marks stops the analysis if an unsupported exit quote would be needed. Intrabar and intervening open risks remain unknown.

| Window / دوره | Rule / قاعده | Cost / هزینه | Net % | Hold % | Daily % | DD % | Closed | PF | Sharpe | Lower 7 / 30 (% daily) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 999 | MR | 1× | −1.6815 | +0.9363 | −0.010215 | 5.197 | 20 | 0.737 | −0.627 | −0.14206 / −0.12773 |
| 999 | MR + filter | 1× | +1.8418 | +0.9363 | +0.010995 | 0.559 | 7 | 34.380 | 2.741 | −0.00437 / −0.00326 |
| 999 | MR | 2× | −3.2777 | +0.8954 | −0.020074 | 5.615 | 20 | 0.528 | −1.267 | −0.15021 / −0.13831 |
| 999 | MR + filter | 2× | +1.2771 | +0.8954 | +0.007645 | 0.594 | 7 | 10.456 | 2.001 | −0.00571 / −0.00495 |
| 200 | MR | 1× | +0.1427 | −0.4048 | +0.004789 | 1.429 | 4 | 1.180 | +0.357 | −0.12434 / — |
| 200 | MR + filter | 1× | −0.6026 | −0.4048 | −0.018315 | 1.440 | 3 | 0.239 | −1.669 | −0.13385 / — |
| 200 | MR | 2× | −0.1777 | −0.4444 | −0.003711 | 1.594 | 4 | 0.813 | −0.235 | −0.13202 / — |
| 200 | MR + filter | 2× | −0.8412 | −0.4444 | −0.025595 | 1.524 | 3 | 0.115 | −2.326 | −0.14099 / — |

The continuous period spans 29 April 12:00 to 13 October 00:00 UTC, 166 complete days. The separate 200-mark account starts 9 September 16:00 UTC and has 33 complete days. The latter reuses the last fold. Continuous filtered split returns for 399/200/200/200 marks were +0.541/+0.684/+0.606/0% at 1× and +0.380/+0.444/+0.448/0% at 2×. The [full trend ledger](../../reports/backtests/full_exploratory_trend_equity.csv) retained $0.61–0.71 of dust in the final 200 marks. All four entries were vetoed. The separately initialized trend account allowed three entries. This dependence on account history and the tiny loss denominator make the high PF unreliable. Preserve the observed dust and rejections. Never splice in a fresh account.

Net covers the whole account including partial days. Cash earns 0%. Hold uses a matched $20 allocation marked open after entry costs. DD uses observed closes and available execution references in this table. PF divides closed gains by absolute closed losses. Daily growth uses the midnight equity ratio to the power 1/N minus one. Sharpe uses simple daily returns, sample SD, zero risk-free and √365. The lower bounds are descriptive 20,000-draw circular block percentiles, seed 20261228, 7/30 days, α=0.05/512. Require at least four blocks. They cannot correct all previous selection. All eight paths failed. Keep the 100-close, PF ≥1.5, DD ≤10%, positive corrected growth at both costs and 90 prospective day gates. H3 requires 200 closes and H4 180 days.

## Verification and restart

The three original signals now read only the required trailing window or endpoints. A local 999-step deterministic fixture matched 5,994 decisions across both holding states. The code fingerprint changed. Keep existing journals sealed and require technical review and a new experiment ID before any new paper run. Do not activate this candidate. Next obtain authorized, complete same-venue history and cost evidence, freeze a distinct proposal and reserve future unseen observations. PRs 112–117 remained open and separate at review.

Linux isolated tree, exit 0 for control (38 items), focused suite (27), full suite (2,254 passed, zero failed, four skipped), labeled synthetic example and repository verifier. WSL lacked ensurepip. An isolated environment used the already installed pip 25.0.1 wheel offline. Three matrix tests also passed on Windows. The separate frozen-period test requires the missing pinned engine. Decimal round trips and midnight ratios independently reconciled. The optional last command needs local Playwright and Chromium (CHROMIUM_PATH if required). Browser checks passed at six viewport sizes, both languages, all ranking rows and playback controls, with zero external requests.

| SHA-256 | File / فایل |
|---|---|
| `f5f66dbba24b72ff1af4435702deaac03b5f73cf2c6217c590f659866da5d6d5` | [Protocol and input pins](../../research/strat01/2026-12-31-trend-confirmation.json) |
| `8cfb8c9549c1be7a84e6fc282c14af7c02d6ea21986d5f1b5faeb750ac548fb4` | configs/research.json |
| `25d5ccf029171ba16b7b87ce697110cabd53d4cb3fa8d43c3edf8ada9a2f502c` | reports/backtests/summary.csv |
| `283346087387fac0d312971e8c408c16d184212efe1458e06b692d0daf351e30` | 999-bar CSV · absent / غایب |
| `98940d7c82787ea0afb283b73677507c6d45ad20ad786e1e12de4552ca1937d4` | reports/strat01/forward · canonical manifest |
| `65d4a382e0ddc74d886b142438036bb99ebe2f0ca97ad48e790454f0a184c488` | scripts/strat01_trend_confirmation.py |
| `c34fdbed22ca46d712f995cf18e991d889ea23b9fce8297c2dda38621a1b9c8c` | confirmation.json |
| `4a7ef56dfb86403fb8d5f79bcd26181b8bd84e6d7ff0d13cab6c50e6eeb555e3` | desk.html · fa |

```sh
set -e
export PYTHONPATH=src:.
out=$(mktemp -d)
echo "$out"
python3 scripts/verify_research_control.py
python3 scripts/strat01_trend_confirmation.py --out "$out/confirmation.json"
python3 scripts/plot_reports.py --desk "$out/desk.html" --lang fa
sha256sum "$out/confirmation.json" "$out/desk.html"
python3 -m unittest tests.test_trend_confirmation tests.test_plot_reports_desk tests.test_engine -q
PYTHONPATH=src python3 -m unittest discover -s tests -q
python3 scripts/compound_audit.py --csv data/SYNTHETIC_example_daily_returns.csv --initial 100
python3 scripts/verify_repository.py --output-dir "$out/receipt"
git diff --check
```

```sh
node tests/desk_smoke.cjs "$out/desk.html" "$out"
```

## Four-hour claim, settlement and journal review · 31 December 2026

[Plan 4f8ea0f](https://github.com/DashSaman/Arz/commit/4f8ea0ff366e130e850105af275faae5fb48f8de) · [desk 7e31ecc](https://github.com/DashSaman/Arz/commit/7e31eccd1e1f1a41cb9666bf143c104c2b471ea4) · [settlement f156b08](https://github.com/DashSaman/Arz/commit/f156b084c2b4ec19d0f966f3a119fa388512da41). The earlier HTML hash above belongs to 6f00f56. Configuration, archive and confirmation output are unchanged. Select **Live disabled** or **NO-GO** to inspect coverage and calculate the return a hypothetical target requires. Inputs change no trading settings.

The [public reel](https://www.instagram.com/raywebsys/reel/DhlIOyeKE7n/) supplies a performance claim without an independently verifiable trade ledger or a matching public source repository. [Qodora](https://github.com/shiboshreeroydev/qodora-astra-trading-desk) describes a reconstruction. The [EvalCases example](https://www.evalcases.com/cases/astra-trading-desk-dashboard) has different charts. Neither establishes the origin. No external trading code was imported. [Freqtrade's lookahead analysis](https://www.freqtrade.io/en/stable/lookahead-analysis/) motivated truncating the replay at a completed sale. Prior decisions, trades and every equity mark matched under both costs. This checks one prefix, without validating the unavailable original signals. [Hummingbot](https://hummingbot.org/client/global-configs/paper-trade/) illustrates separate simulated balances. [NautilusTrader](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/) documents execution timing and depth. Here the desk rejects any promoted shadow record, and book snapshots older than the observed rules are rejected.

* $10 to $1,000 requires 100×. $10 to $18,642 requires 1,864.2×. For 360 sequential round trips in four hours this means 40 seconds per trip and 1.2874% or 2.1139% compounded net on the entire account per trip. Formula `(end/start) ** (1/n) - 1`. The pinned $10 reserve rules out a $10 starting account. Entry is blocked after four daily fills. Risk-reducing exits have separate checks.
* 277 capture files address 183 distinct UTC slots. Of 385 slots, 202 lack a saved request, 58 lack a complete pair despite a request, 82 are complete outside one hour and 43 are complete within it. Empty responses do not establish inactivity or an outage. The original gaps stay open. The two-event source journal contains no complete pair or fills and 11 unobserved slots through its last event. Zero qualified days or trades. Actual P&L remains unknown.
* Over 125 complete pairs, the largest WETH/USDC high/low was 1.150956× on 5 December at 12:00 UTC. Assuming perfect execution in the favorable order gives +15.0956% on full capital at zero cost. For $20 of $100 the Portfolio ledger gives +2.93164% / +2.84430% at modeled 1× / 2×, checked independently with Decimal. This deliberately optimistic one-trip bound says nothing about unobserved intervals, other markets or repeated trades. No evidence that this sequence was executable. A changed archive is labeled descriptive.
* Offline intake now checks every settlement in time order, constant idle cash, and a distinct receipt for each held midnight mark (`inventory_mark` with `observed_utc`, `price_quote_per_base` and `source_sha256`). Both costs must reconcile cash plus units times that price. A midnight sale belongs to the new day. Historical review must follow receipt of the final OOS mark. Self-attestation still earns no credit. Preserve existing journals. Require independent source, clocks, registration, execution and review evidence, an audited authentication adapter and a new experiment ID before any new run.
* Selected settlement checks and tests came from open [#112](https://github.com/DashSaman/Arz/pull/112) at `7661e2e`. Intraday drawdown tests from open [#113](https://github.com/DashSaman/Arz/pull/113) at `c733e02` were adapted to the stricter midnight rule. Reconcile overlapping changes before integrating branches. A positive charge receipt cannot be reused. A later partial fill cannot finance an earlier fee. Unfilled or incomplete sales cannot close cycles. Keep rejected/cancelled attempts and their charges in the separate attempt evidence. The closed-cycle schema cannot prove that population complete.
* Nine synthetic spot cases cover 10/20 bps with base or quote fees on either leg, plus a separate zero-fee sensitivity. Sell sizing reserves rounded base fees before walking bids. Remaining dust stays unvalued. Displayed depth and spread enter once. Doubling a fee alone is not full stress. No DEX gas is transferred to Spot. Actual Toobit eligibility, fee currency, total cost and net result are unknown. Require authorized same-venue rules, clocks, reference books, attempt records, fills, fees and reconciled statements kept outside Git.

Verification at f156b08 in an isolated Linux export returned exit 0 for control (38 entries), 21 control tests, 136 focused tests, the full suite (2,277 passed, 0 failed, 4 skipped), synthetic example, repository verifier and all three exports. The new paper and book regressions previously produced nine failures and one error in 72 tests. The additional settlement tests reproduced duplicate charges, missing commission breakdowns and impossible intermediate balances. Three skipped matrix tests passed separately on Windows. The remaining period test requires locked dependencies. All ten pinned Git files for PR 17 at db79545 matched, but the complete dependency set was unavailable offline. Browser tests passed on both languages and six viewport sizes with zero network requests. No experiment was started.

| SHA-256 | File / فایل |
|---|---|
| `0aa32aab542e5044db7c92544901323f44d464e5f532e20993bdd026ab783186` | [ARZ-BASE-FOUR-HOUR-ENVELOPE-20261231-V1](../../research/strat01/2026-12-31-four-hour-feasibility.json) |
| `ec45f27bd76f4d9f0ed24f420bcbbf1f5810e46ee16173d23be3876e8bbbf88e` | reports/toobit-spot/2026-12-28/synthetic-book-evidence.json |
| `deeddd174a83554712c042c57deeff7f45654ad015f95b58be0b04a62681bbb7` | scenarios.json |
| `078056891bb52384ab0654cfc75b7f8fbfe17da426e173ed53d14246c9a3d170` | desk-v2.html · fa |

```sh
set -e
export PYTHONPATH=src:.
out=$(mktemp -d)
echo "$out"
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_candidate_evidence_intake tests.test_toobit_spot_evidence tests.test_trend_confirmation tests.test_plot_reports_desk tests.test_strat01_paper_runtime tests.test_strat01_multi_paper tests.test_strat01_spot_settlement_cost_intake -q
python3 scripts/plot_reports.py --desk "$out/desk-v2.html" --lang fa
python3 scripts/strat01_toobit_spot_cost.py --evidence reports/toobit-spot/2026-12-28/synthetic-book-evidence.json --output "$out/scenarios.json"
python3 scripts/strat01_trend_confirmation.py --out "$out/confirmation.json"
sha256sum "$out"/*
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 scripts/compound_audit.py --csv data/SYNTHETIC_example_daily_returns.csv --initial 100
python3 scripts/verify_repository.py --output-dir "$out/receipt"
git diff --check
```

```sh
node tests/desk_smoke.cjs "$out/desk-v2.html" "$out"
```
