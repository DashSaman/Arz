# Offline account and source review | 2026-12-30

**NO-GO · $0 · DISABLED.** The daily target and trade frequency are research scenarios. There is no qualified paper candidate. The technical changes affect offline diagnostics. Keep the existing registration and first observations. Technical review and a new ID must precede any changed runtime, strategy or configuration test.

Base `ed7086ae3cf4318ed1e71c4807b368806d09da31` follows merged PR #111. Code `4e3de5ace5406ddaac891438713295cd40cf877a`. The October status, test and security snapshots predate the December evidence. The October control JSON verifies internal consistency. GitHub showed #100 and #15/#17/#18 still open in draft. Scheduled run [52627112975](https://github.com/DashSaman/Arz/actions/runs/52627112975) succeeded with capture and append skipped.

## 30 December follow-up • gap map and receipt reconciliation

**253 unresolved observation slots.** The 276 Base captures target 182 distinct four-hour opens. The remaining 94 requests revisit previous slots. Between 27 October 00:00 and 29 December 00:00 UTC exclusive, the grid has 378 slots. The 125 paired opens include 43 within an hour. Of the 253 gaps, 196 have no retained capture and 57 have a request without a complete pair. Of those 57, 51 show only ambiguous absences, five only HTTP 500 and one a single asset with a timeout on the other side. The HTTP classification is per slot. The 16 individual HTTP 500 messages include retries and both assets.

The initial 371-slot comparison counted 246 gaps. The pinned historical report covers the next slot too, so **247** gaps now fall inside its window. Its historical series stops at 28 December 00:00 UTC exclusive. The six remaining slots span that UTC day, five without a retained file and the last with empty bodies. The coverage command emits 161 half-open ranges split whenever the reason or reporting window changes. It never writes candles, changes the five-bar run or credits a prospective day. Prices can differ by over 5% on some extrema across providers. Even exact historical recovery would leave original arrival times missing.

**Scope of the search.** Both local clones, all 1,168 commits reachable from local refs in the research checkout, 2,664 unique blobs, 42 ZIP members and 20 gzip streams were examined. The file inventory found 276 distinct forward filenames. Of eleven exact pins (two CSVs, one replay manifest, four page payloads and four metadata files), only the manifest matched. The pinned audit and comparison were checked separately. Neither the old archive CSV nor the native OHLC series was present. A scoped check of project data areas and local export locations yielded no matching data. A broader Windows directory walk was stopped before completion. The previous stored CI replay covered 1,100 source/audit occurrences across two artifacts. The five scheduled jobs inspected at the base SHA skipped capture. No assumption of continuous monitoring or exhaustive remote artifact coverage.

**Toobit spot.** The local documentation review records zero account and market exports. The settlement evidence is synthetic. The fill statement and per-attempt receipts needed to verify actual fees, declines, partial cancellations, delay, transfers and withdrawals were absent. The local calculation now refuses a positive ancillary receipt charged twice, including in separate cycles. Whole-receipt hashes cannot identify separate charge lines. Previously a duplicate 0.02 and an adjusted closing balance could reconcile. Two regression tests reproduced the error. A distinct second receipt reconciles. Mixed fees now report original base and quote amounts separately. The split-fill fixture pays 0.001 BTC plus 0.13 USDT, with the same 0.39 USDT execution shortfall including fees. Missing costs and actual all-in PnL stay unknown.

All five archived synthetic ETHUSDT book scenarios reproduced exactly. Starting with 20 USDT, the modeled quote-fee cash deltas are −0.07 at the archived taker assumption and −0.11 at twice that fee. Under the buy-base-fee assumption, the −2.05 cash delta leaves 0.000991 ETH unsold. Counting that cash difference as an execution loss would discard inventory. These scenarios cannot establish actual Toobit costs, growth or paper performance.

Use the commands below from an LF checkout. Raw files, if available locally, must match the pinned cross-check inputs before any historical reassembly. Preserve the existing registration and protocol. Require separate technical review and a distinct ID before any new experiment. Ubuntu offline verification returned 0 for controls, replay, the 123 targeted tests and the full suite (2,252 passed, 0 failed, 4 skipped, same optional pinned-engine dependencies). Settlement classification stays NO-GO, capital 0, live disabled.

### 2026-12-30 · e6ae7eed65e54b83f2a6435fe49db393922380a9

[Coverage](../../scripts/strat01_retained_archive_coverage.py) · [Pinned comparison](../../reports/strat01/2026-12-28-native-dex-recovery/native_provider_crosscheck.json) · [Spot diagnostic](../../scripts/strat01_spot_settlement_cost_intake.py)

| SHA-256 | Input |
| --- | --- |
| `4b94cdd3dad8aa562d470def667d9c85240a6ff1962187b21a5ceaada6d418a2` | forward manifest |
| `cc4b4c9c37f166e4fc03820f8083aad53bd833144845d580179c67e3938c1060` | native provider comparison |
| `b68d87a301962a58574bfe771fd21099419d33a45879d3fc22d1b1444c2d7058` | native 4h audit |
| `72e5d09e405d396f5da1b87fdb61c99362efe09f5df8713c0a5794fcf3480dc9` | native replay manifest |
| `ec45f27bd76f4d9f0ed24f420bcbbf1f5810e46ee16173d23be3876e8bbbf88e` | ETHUSDT synthetic book |
| `825ab1991883e21910eff5f2dbfa94cc37c914ee59fb5cdb8e143d7fc463af39` | gaps.json (LF) |

```bash
python3 scripts/strat01_retained_archive_coverage.py --gap-inventory > gaps.json
python3 -m unittest tests.test_strat01_retained_archive_coverage tests.test_strat01_spot_settlement_cost_intake tests.test_toobit_spot_evidence -q
```

```python
from pathlib import Path
import json
import sys
sys.path.insert(0,'src')
from arz import toobit_spot_evidence as v
d=Path('reports/toobit-spot/2026-12-28')
r=v.assess(v.strict_json((d/'synthetic-book-evidence.json').read_text(encoding='utf8')))
a=json.loads((d/'synthetic-book-result.json').read_bytes())
assert a == r and r['actual_total_cost_quote'] is None and r['actual_net_pnl_quote'] is None

for scenario in r['scenarios']:
    print(scenario['name'], scenario['hypothetical_quote_cash_delta_after_modeled_commissions_not_all_costs']['fraction'],
          scenario['remaining_base_dust_unvalued']['fraction'])
```


## Why S0 stops

The Base collector selects the previous closed UTC 4h slot in seconds and requests through close minus one second. On Base, WETH/USDC and cbBTC/USDC use provisional lookup IDs 4564367 and 4705508. Identity requires chain, fee, pool and token direction. A pair ID alone is insufficient. The last request covered 2026-12-28 20:00 to midnight UTC. The collector recorded empty digests 11017 and 11018 seconds after close. Neither trading inactivity nor an outage is established.

The [source](../../reports/strat01/forward/20261229T030337Z.json), [audit](../../reports/strat01/audits/20261229T030337Z.json) and [event](../../reports/strat01/prospective-shadow-source-only-v1/events/1798488000.json) agree. There were 276 valid files, 182 distinct requested slots, 125 complete slots, 43 within an hour, 82 later and zero conflicting revisions. Longest complete and timely runs both reach 5 against 194. The one-hour diagnostic cannot establish publication at close. The first out-of-sample bar (27 October 00:00 UTC) remains absent. Later data cannot restore its original receipt.

The archive contains 88 empty responses per asset, 16 HTTP 500 errors and one timeout. Transport errors and parsing failures remain unavailable. Access stops including 429 retain their cooldown. The offline health audit now rejects mismatched pair, slot, chronology, hash, bar payload or execution claims. It distinguishes a nonempty digest without a bar. No inference about the provider follows from either digest. After the fix, the same archive retains identical counts. The collector, audited runtime, schedule and ledger stay pinned.

## From observation to account

| Path | Evidence and limits |
| --- | --- |
| Base source → diagnosis | `strat01_base_identity_forward` → `strat01_investment_readiness` → `strat01_collector_health_reconciliation`. Closed slot → first-seen receipt → paired coverage. No joining complementary requests or carrying prices. A pinned-block quote and size-based gas estimate leave delayed fills, actual gas and failure costs unknown. |
| Historical simulation | `src/arz/data.py` validates bars. `Strategy.signal` sets the pending target after close. `Engine.step` uses next open, prior volume, assumed slippage, fees and gas. `Risk.check/update` can halt. `Portfolio.buy/sell/failed_attempt` update cash, basis and inventory. `metrics.summarize` marks open holdings. See `tests/test_engine.py` and `reports/backtests`. |
| Spot | `src/arz/spot_book_model.py` walks hypothetical depth. `strat01_spot_settlement_cost_intake.py` checks signal +60s, submission within 30s and chronological fills. A split buy delivers 0.099 BTC. Debit 10.19 USDT and credit 10.79 yield 0.60, also 0.99 mid gain less 0.39 spread, deviation and fees. Known extras leave 0.58. Unknown withdrawal and missing attempts keep all-in PnL null. No-fill, incomplete inventory and duplicate IDs cannot earn cycles. Cancellation status and completeness require private authenticated attempt records. No Base gas or Coinbase proxy prices enter Toobit. |
| Replay | `paper.paper_step` uses locking, atomic saves, clock and state checks. `strat01_prospective_shadow_ledger.py` verifies registration, source, audit and event chain. One diagnostic, five missing slots, zero fills, zero qualified days and unknown profit. Tests cover duplicates, ordering, interruption, stale data and tamper. |

## Fixed financial checks

Three families (trend, momentum, mean reversion) × eight scenarios on 999 four-hour bars. See the [manifest](../../reports/backtests/manifest.json), [summary](../../reports/backtests/summary.csv) and [benchmarks](../../reports/backtests/benchmarks.csv). The [October registry](../../reports/strat01/2026-10-31-all-strategies/registry.csv) tracks 164 entries across 32 labels, including controls and blocked definitions. S0 uses a frozen 120-bar breakout and ATR exit. H1 follows wallet consensus, H2 confirms ATR with wallet flow, H3 scalps and H4 rotates leaders. The later studies use separate protocols. No fresh holdout remains here.

See [the fixed study](../../docs/en/strat01_primary_daily_disagreement_20261229.md) for all eras and negative attempts. Replayed the fixed mean-reversion equity and closed trades. Raw provider inputs are absent, so signal regeneration remains blocked. Whole-window return, marked drawdown and PF cover 200 marks and four closed cycles. Growth and descriptive Sharpe use 33 complete UTC days, including idle days, zero risk-free rate and sample SD annualized by √365. The two edge fragments explain the saved 34-bucket Sharpe difference. Daily compounding now refuses missing marks. Cash returned 0%. Passive $20 exposure returned −0.405% and −0.444% respectively with open inventory.

| Assumption | Total | Daily geometric | Drawdown | PF | Sharpe | Adjusted lower daily |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Base | +0.14273% | +0.004789% | 1.4295% | 1.1802 | 0.3572 | −0.09057% |
| Double cost | −0.17770% | −0.003711% | 1.5941% | 0.8130 | −0.2346 | −0.09609% |

The circular seven-day block analysis found zero passes in nine comparisons. A second calculation compounded net day marks and reconciled closed PnL with cash. Archived #111 covers 555 triggers, 84 skips and 471 scored events. The 3,059-day risk-limited account closed 20/19/18 cycles and lost 5.8455/7.0042/8.8515% respectively. Cash returned 0%, passive BTC and ETH at $20 returned +134.643% and +79.729% at mid assumptions. The fee-floor debit replay matched to rounding. Scheduled exits differ by −0.39349/+0.05059 USD under mid/heavy costs because the risk lock advances the last exit. The saved 6h input hashes are under `input_pins`. Repricing those exits requires authorized local inputs matching them. All 54 corrected bounds were negative. Keep the rejection.

## Gates and next evidence

Keep 90 prospective days, 100 closed trades, PF ≥1.5, drawdown ≤10%, positive corrected lower growth bounds under normal and stressed costs. The historical [H3/H4 protocol](../../reports/strat01/2026-10-31-all-strategies/other/historical_gates.json) adds H3 six months, 200 cycles, 50 per pair, exact costs, 90 days/100 cycles and PF ≥1.8 for the lower win-rate exception. H4 needs three years, 36 rotations/cycles, three regimes, dated membership and 180 days/12 prospective cycles. Preserve the general floor when reviewing those distinct samples. The 90-day elapsed gate and 194 timely pairs are independent.

Require independently verified permitted source availability, executable delayed quotes and actual attempt costs for the selected venue. Before any new result, freeze venue, decision, delayed fill, risk and rejection rules, chronological folds, untouched future interval, cash/passive controls, cost stress and multiplicity correction. A future study needs technical review and a distinct ID. Authorization remains separate.

## Reproduction

Use an LF checkout of the pinned tree `6387284b6c9541042f961086060abbc5bdb21c08` (Git tree, reports/strat01/forward). Run the shell block from the repository root in Linux, then the Python block in the same environment. Output goes to stdout. Control before and after, sample, journal, 116 focused tests, full suite and arithmetic exited 0. Baseline Linux 2241 passed, 4 skipped. Final 2245 passed, 0 failures, 4 skipped for the locked research engine. Native Windows baseline had 151 errors from POSIX flags, fcntl, symlinks and /tmp. The new missing-body tests first failed nine checks and the calendar gap test failed once. All passed after correction.

### SHA-256

| Input | SHA-256 |
| --- | --- |
| reports/strat01/forward/20261229T030337Z.json | `c230381ada86875178572cca43e9342640f4d08607a5fa97b490317a5c7d44c5` |
| reports/strat01/prospective-shadow-source-only-v1/events/1798488000.json | `b6c1d25117455ff46fe794a44d637ba28ece784c9a37c65aaa9c0cf4729c605e` |
| configs/research.json | `8cfb8c9549c1be7a84e6fc282c14af7c02d6ea21986d5f1b5faeb750ac548fb4` |
| Base 4h OHLCV (manifest) | `283346087387fac0d312971e8c408c16d184212efe1458e06b692d0daf351e30` |
| final_holdout_mean_reversion_equity.csv | `4126e8caf07b88af114b2e4a62caa4da9b41a8d97c9180dad499dd904fa88ed6` |
| holdout_double_cost_mean_reversion_equity.csv | `695c49680746505ef0cc94aae5d31d62976a921065c8af50c2df79ccd47fef82` |
| reports/strat01/2026-12-29-primary-daily-disagreement/all_attempts.json | `5f4c3e8fc52df4451e20dade81e5f3d05f0889c57d3cd23c2997b5c6b185f34b` |
| PR111 protocol | `af092e687257c261fafd3f700bb952c53b4be34f81e7a8745151a76f31e6c92d` |

```bash
export PYTHONPATH=src:.
python3 scripts/verify_research_control.py
python3 scripts/compound_audit.py --csv data/SYNTHETIC_example_daily_returns.csv --initial 100
python3 -m scripts.strat01_prospective_shadow_ledger verify --root reports/strat01/prospective-shadow-source-only-v1 --source-dir reports/strat01/forward --audit-dir reports/strat01/audits
python3 -m unittest tests.test_strat01_spot_settlement_cost_intake tests.test_strat01_collector_health_reconciliation tests.test_compound_audit tests.test_strat01_primary_daily_disagreement tests.test_engine tests.test_strat01_prospective_shadow_ledger tests.test_strat01_paper_runtime tests.test_toobit_spot_evidence -q
python3 -m unittest discover -s tests -v
```

```python
from pathlib import Path
import math, statistics, json
from scripts import strat01_geometric_robustness as g
from scripts import strat01_primary_daily_disagreement as p
from scripts import compound_audit as ca
from datetime import date, timedelta
from scripts import strat01_collector_health_reconciliation as h
d=h.source.FORWARD
x=h.source.audit_capture_dir(d)
print(len(x['source_manifest']), len(x['complete_both_asset_bar_starts']),len(x['operationally_timely_both_market_bar_starts']),x['max_consecutive_complete_both_asset_bars'])
c=h._counter()
for f in sorted(d.glob('*.json')):
    doc=h.strict(f.read_bytes())
    h._update(c,doc,h.source.snapshot_summary(doc,filename=f.name))
print(h._public(c)['candles'],h._public(c)['candle_errors'])
a = g.run(Path('.'))
print(a['numeric_diagnostic_passes'])
for row in a['results']:
    if row['strategy']!='mean_reversion' or 'gas' in row['scenario']:continue
    path=Path('reports/backtests')/(row['scenario']+'_mean_reversion_equity.csv')
    marks=g.equity_marks(g.read_csv(path.read_bytes()))
    logs,start,end=g.full_calendar_log_returns(marks)
    returns=list(map(math.expm1,logs))
    records=[dict(date=date(1970,1,1)+timedelta(days=start//86400+i),gross_return_pct=100*r,cost_pct=0) for i,r in enumerate(returns)]
    out=ca.audit_daily_returns(records,dict(marks)[start])
    assert abs(out['net_geometric_daily_pct']-row['full_utc_day_geometric_return_pct'])<1e-8
    print(row['scenario'],out['net_geometric_daily_pct'],math.sqrt(365)*statistics.mean(returns)/statistics.stdev(returns))
path=next(Path('reports/strat01').glob('*daily-disagreement/all_attempts.json'))
d=json.loads(path.read_bytes())
assert p.digest(p.PROTOCOL)==d['protocol_sha256'] and p.digest(p.__file__)==d['script_sha256']
print(p.digest(path),p.digest(p.PROTOCOL))
for row in d['continuous_account_summaries']:
    if 'gates' not in row:continue
    events=[e for e in d['events'] if row['first_utc']<=e['signal_utc']<row['soft_lock_utc'] and e['disposition']=='SCORED']
    assert len(events)==row['closed_cycles']
    cash=100
    for e in events:
        assert e['entry_utc']<row['soft_lock_utc']
        debit=min(20,.2*cash,cash-10)
        cash+=debit*e['modeled_trade_returns'][row['cost']]['loser_net_return_per_debit']
    if events[-1]['exit_utc']>row['soft_lock_utc']:
        print(row['cost'],'scheduled/early delta',cash-row['ending_cash_usd'])
    else:assert abs(cash-row['ending_cash_usd'])<1e-10
    assert math.isclose(math.expm1(math.log(row['ending_cash_usd']/100)/row['days']),row['geometric_daily_net_return'],abs_tol=1e-14)
    print(row['cost'],len(events),row['ending_cash_usd'])
```
