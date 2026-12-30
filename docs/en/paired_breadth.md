# Fixed-window spot opportunity test · 2026-12-30 UTC

**Reject the lagged leader rule.** On this historical schedule the best possible fixed-exit choices under each planned cost also finish below the BTC hold benchmark. Further asset selection tuning on those same slots cannot beat that benchmark. Financial NO-GO, live DISABLED, authorized capital $0.

## Question and evidence

Base commit `39ff216`, [protocol](../../research/strat01/2026-12-30-paired-breadth-protocol.json) frozen in `832520b` before scoring, [code](../../scripts/strat01_paired_breadth.py) in `6bede58`. The [PR111 archive](../../reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json) contains modeled Coinbase BTC-USD and ETH-USD outcomes. Actual costs, same-venue executable quotes and Toobit data are unknown. This exploratory screen reuses previously examined history.

Use the longest complete paired segment after two warmup days, 2018-08-13 to 2026-12-28 exclusive, 3,059 days. Of 471 scored historical pairs, 438 lie in this segment. Of 515 triggers, 77 overlap or share an exit boundary. Keep 438 windows, including one initialization and 266 abstentions. At 00:00 UTC, if both assets rose during the preceding completed window, choose its stronger asset, otherwise stay flat. Ignore ties and inversion noise within 1e-12. The matched control buys the other asset. Modeled entry 06:00, exit 24 hours later. Only the next decision sees that result. A skipped overlap never updates memory.

## Whole-account settlement sensitivity

Illustrative $100, at most $20 and 20% including fees, $10 reserve, $5 gross minimum. Costs per side are fraction of gross plus fixed USD. No restarts. On the 171 selections before applying any lock, average net per $20 was −0.6167%, −1.3120%, −1.4115% respectively. Each settlement account closed six trades before the permanent 8% lock on 2018-12-25 at 06:00 UTC. Later periods stayed in cash. Eight full 365-day windows stepped back from the end all follow the lock.

| Cost per side | Final USD | Net | Geometric/day | Settlement DD | PF | Other asset USD | BTC hold USD | ETH hold USD | Perfect choice USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.25% + 0.02 | 91.56 | −8.445% | −0.002884% | 9.049% | 0.073 | 91.57 | 234.64 | 179.73 | 213.21 |
| 0.50% + 0.04 | 90.81 | −9.186% | −0.003150% | 9.657% | 0.054 | 92.16 | 233.70 | 179.11 | 188.94 |
| 0.50% + 0.05 | 90.70 | −9.298% | −0.003190% | 9.750% | 0.051 | 91.92 | 233.61 | 179.05 | 185.95 |

Cash finishes at $100. Passive controls leave $80 cash and mark the original $20 purchase at net liquidation value without a stop. For a debit D, price ratio R, relative charge r and fixed charge f, net PnL is `(D−f)×R×(1−r)/(1+r)−f−D`. Invert the archived fee-floor case and reconcile all three parent cases. For each of the 438 disjoint windows, even perfect foresight can only take the largest of zero and the two $20 profits. PnL is linear in debit with a nonpositive intercept, so smaller debits cannot improve a positive maximum. This upper bound ignores stops and applies only to these exact windows and exits. With zero costs it gives $244.24, or **0.02920% geometric per day** using `(end/100)^(1/3059)−1`. The 1–2% daily scenario is unattainable on this schedule.

All 12 corrected lower bounds for settlement growth and relative growth are negative. Circular blocks of 7 and 30 calendar days, 20,000 draws each, seed 20261228, one-sided 5% divided by 258 including six reserved marked comparisons. These diagnostics use log settlement changes on exit dates, with no cash flow between exits. The broader search and market drift limit inference. Intraday DD, actual stop timing and daily Sharpe remain unknown. The optional `--input-dir` requires the original pinned six-hour exports and metadata, absent locally. The marked path uses the parent account and annualizes the mean of daily simple returns divided by sample SD with √365 and zero risk-free rate. Only synthetic tests exercised that path here.

## Reproduction

Linux Python 3.12.3, fresh output path, all commands exited 0. Focused 57 passed. Full suite 2,251 passed, 0 failed, 4 skipped. A regression initially admitted a second trade at exactly 8% loss. Comparing dollar levels now locks after one. The prior script and journals stay pinned.

```sh
export PYTHONPATH=src:.
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_paired_breadth tests.test_strat01_primary_daily_disagreement tests.test_strat01_candidate_evidence_intake tests.test_strat01_primary_stress_absorption -q
python3 -m unittest discover -s tests -q
python3 scripts/strat01_paired_breadth.py --out /tmp/arz-paired-breadth.json
```

- SHA256 input `5f4c3e8fc52df4451e20dade81e5f3d05f0889c57d3cd23c2997b5c6b185f34b`
- SHA256 protocol `1f81e86de4f0db3741a68361fd68ca6a17c5d05f46039b54d36f96ba3f33d923`
- SHA256 Linux output `7bcb89855645fb8f852cf4fda9eff4a53fd88624b79a5ae9d6161120a2b5a4d9`

Linux replay matched byte for byte. Windows Python 3.12.10 differed in six floating values by at most 1.39×10⁻¹⁷. Independently deriving ratios from ordinary costs with decimal arithmetic and updating cash one interval at a time reproduced the three final balances and four ceilings within $10⁻¹⁰.

A new study needs a distinct opportunity schedule, complete authorized same-venue evidence, actual costs and an untouched future window. Preserve the existing journal and require technical review and a new identifier before a separate experiment. Zero prospective days credited.
