# Would cheaper execution rescue the daily disagreement rule?

**30 December 2026 · NO-GO · Live trading disabled · Capital $0.** The rejected signal lost before modeled costs. All three risk-locked accounts also lost when the modeled charges were added back with the original purchases and exits held fixed. No parameter was changed, no candidate promoted and no fresh holdout consumed.

## Signal economics

The [frozen protocol](../../research/strat01/2026-12-29-primary-daily-disagreement-protocol.json) and [saved attempts](../../reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json) concern Coinbase BTC/USD and ETH/USD. There were 555 triggers, 84 overlap or same-boundary skips and 471 scored observations. For a $20 debit, returned net fraction y, proportional rate r and fixed cost f **per leg**, the modeled reference price factor is

```text
exit / entry = (20 * (1 + y) + f) * (1 + r) / ((20 - f) * (1 - r))
```

All three fee cases imply the same price move for each observation within 1e-8. Each case also reconciles with the frozen net means. Recovering the price move first and averaging by signal date gives the following arithmetic returns per debit.

| Signal dates | Count | Before costs | After mid costs |
| --- | ---: | ---: | ---: |
| 2018–20 | 159 | −0.5208% | −1.2159% |
| 2021–23 | 148 | −0.0423% | −0.7403% |
| 2024 to 27 Dec 2026 | 164 | −0.2341% | −0.9309% |
| Pooled | 471 | −0.2706% | −0.9672% |

The pooled row reuses the three periods. The price factors come from saved modeled returns. The raw six-hour inputs needed to independently regenerate signals and execution timing are absent. The three cost cases share prices. They add no independent observations.

## Continuous account

The complete paired segment after warmup offers 438 scheduled opportunities over 3,059 days. The account model starts with $100, caps the buy debit at the smaller of $20, 20% of cash and cash less the $10 reserve, then applies the permanent 8% soft lock. The 10% limit is a rejection gate. Drawdown uses the conservative high-before-low envelope. PF uses closed cycles only. Normal and stress inputs are historical assumptions.

| Each leg | Closed / skipped | End USD | Net | Geometric/day | DD | PF | Modeled charges USD | Pre-cost PnL USD on same fills |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.1% + $0 | 20 / 418 | 94.1545 | −5.8455% | −0.001969% | 8.0854% | 0.5062 | 0.7838 | −5.0616 |
| 0.25% + $0.02 | 19 / 419 | 92.9958 | −7.0042% | −0.002374% | 8.6823% | 0.4297 | 2.6064 | −4.3978 |
| 0.5% + $0.05 | 18 / 420 | 91.1485 | −8.8515% | −0.003030% | 10.0718% | 0.3398 | 5.2486 | −3.6028 |

No position remains open. On each preserved path, add recorded modeled charges to the terminal cash change exactly once. For n closed cycles, inferred combined buy and sell notional is (charges − 2nf) / r. The signed break-even figures are −64.58, −59.55 and −52.24 basis points of combined turnover. Negative budgets mean the fixed trades would need a subsidy to break even. Changing fees in the simulator can move position sizes, locks and exits. These rows cannot price a fresh zero-cost strategy or establish actual Toobit viability.

As an independent check, compounding the archived daily geometric figures across all 3,059 days recovers the reported balances within $0.00000001. Inverting the aggregate mean dollar proceeds for each scenario also reproduces −0.270599185%. None passes PF ≥1.5, 100 cycles, positive geometric growth or both multiplicity-adjusted lower bounds. Heavy costs breach the DD gate too. See the [earlier study](strat01_primary_daily_disagreement_20261229.md) for all 54 bounds, risk locks, benchmarks and loss history.

## Selection and account evidence

The [2025 comparison](../../reports/strat01/2026-10-31-all-strategies/annual_comparison.csv) has 185 dependent rows including controls. Of 54 positive under both base and stress, the largest base cycle count is 28. Across all rows the maximum is 88. This one-year diagnostic does not establish a general impossibility or a new candidate.

Two synthetic ledger tests reproduced a hidden cash trough. From 100 the base path settled at 89.8 and recovered to 99.6. Stress reached 89.6 and closed at 99.2. The old validator accepted daily ranges showing only opening and closing values as internally consistent. It still denied financial approval. The [intake](../../scripts/strat01_candidate_evidence_intake.py) now checks each flat sale balance against its own day's low and high in both scenarios. UTC intervals are half-open. Midnight sales fall in the next day. This catches omitted realized losses even on days ending with inventory. Open-position marks still require authenticated replay. A passing local file cannot authorize orders.

On main `39ff216`, the latest [capture](../../reports/strat01/forward/20261230T065149Z.json) again recorded empty bodies on both assets. Among 277 files, 125/385 paired slots were complete and 43 passed the one-hour diagnostic. Longest run 5/194. The journal replay verified two diagnostic slots, eleven unobserved, zero pairs, zero fills, zero qualified days and unknown PnL. The next viable evaluation needs a distinct preregistered mechanism, unused chronological evidence and authenticated same-venue costs. Keep source-only observations separate. Review before changing experimental IDs or runtime. No schedule, money or trading action.

## Reproduction

Run in a clean LF checkout with an unused output filename. The default frontier remains scoped to the prior 30 paths. The optional switch examines the later rejected study. The input pins refer to the normalized results and protocol. Use exact source bytes. The JSON digest is identical on Linux and Windows.

Before the fix, two invalid intraday envelopes reconciled and the new cost attribution tests lacked an implementation. The LF check also caught a Windows-only difference. After correction all 225 focused Linux checks passed. The full offline suite ran 2,257 tests with 2,253 successes, no failures or errors and four skips for the external pinned research engine. Controls, replay, diagnostics and tests returned 0.

### 39ff216 → f2c207d

| Inputs and output / ورودی‌ها و خروجی | SHA-256 |
| --- | --- |
| `reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json` | `5f4c3e8fc52df4451e20dade81e5f3d05f0889c57d3cd23c2997b5c6b185f34b` |
| `research/strat01/2026-12-29-primary-daily-disagreement-protocol.json` | `af092e687257c261fafd3f700bb952c53b4be34f81e7a8745151a76f31e6c92d` |
| `reports/strat01/2026-10-31-all-strategies/annual_comparison.csv` | `42d1d2cd5b7b36793470871dff7d327a0a6e62971ab441bf65149ef6e1429b40` |
| `scripts/strat01_fixed_fill_cost_frontier.py` | `c17dbb8952a38bdc59d2d1459108eb54bf1ebef63f3ccf47c241facb638980e5` |
| `scripts/strat01_candidate_evidence_intake.py` | `b29afd6cea0361134fd166f89922e49a3ed26bcbd1f3dba5fecff88e2f743b0d` |
| `reports/strat01/forward/20261230T065149Z.json` | `5324a9037a9ff614d0c01c49b26eb63432b75cbb7bd142fe1b83c2f70ba10fc3` |
| `reports/strat01/prospective-shadow-source-only-v1/events/1798588800.json` | `afec2fe115c33a3dc6aa9d4614063894ad3d12ad09bdbe6c812a6cea5eb01ea7` |
| `daily.json` | `ac875f17d6767370c4946de51325395947e407fbd7fce1cd76f05d7b0e34e966` |

```bash
export PYTHONPATH=src:.
python3 scripts/verify_research_control.py
python3 -m scripts.strat01_prospective_shadow_ledger verify --root reports/strat01/prospective-shadow-source-only-v1 --source-dir reports/strat01/forward --audit-dir reports/strat01/audits
python3 scripts/strat01_retained_archive_coverage.py
python3 scripts/strat01_fixed_fill_cost_frontier.py --root . --daily-disagreement --output daily.json
sha256sum daily.json
python3 -m unittest tests.test_strat01_candidate_evidence_intake tests.test_strat01_fixed_fill_cost_frontier tests.test_strat01_investment_readiness tests.test_strat01_primary_daily_disagreement tests.test_strat01_prospective_shadow_ledger -q
python3 -m unittest discover -s tests -q
```

```python
import csv
from pathlib import Path

with Path("reports/strat01/2026-10-31-all-strategies/annual_comparison.csv").open(encoding="utf-8", newline="") as stream:
    rows = list(csv.DictReader(stream))
positive = [r for r in rows if min(float(r["base_net_pct"]), float(r["stress_net_pct"])) > 0]
for group in (rows, positive):
    print(len(group), max(float(r["base_closed_cycles"]) for r in group))
```
