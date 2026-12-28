# ARZ — Historical compound-return checkpoint, 2026-12-28

Financial NO-GO; live DISABLED; real capital $0. Research only. The starting
main was 625b4569e364d671b645726f69c4a80cd72dc2b6; all production strategy/risk
and financial approval rules remain unchanged.

## New evidence; two separate retrospective proxy experiments

- Four-hour BTC/ETH USDT mirror: 18,371 synchronized pairs, 36,742 asset rows,
  16 absent bars in eight gaps, no interpolation. 3,054 complete-day reference
  prices cross-checked against Coin Metrics PriceUSD (BTC median/p95 absolute
  relative discrepancy 0.1343%/1.0869%; ETH 0.1637%/1.2489%). Source Git and
  SHA256 match; exchange origin and UTC open convention not certified by the
  mirror. Coin Metrics fixes PriceUSD at UTC day end, not the next day's
  labeled price. Source consistency is not fill authentication.
- Four-hour replay: 180 combinations registered locally before seeing
  performance, 84 executed and 96 coverage skips, 34 positive and 50 negative.
  1,680,000 seven-day block replicates per actual run. Two actual exact
  reexecutions match byte-for-byte; no positive Bonferroni-adjusted descriptive
  lower bound, no full numerical threshold pass. See
  [method and results](strat01_historical_compounding_20261228.md) and
  [full results](../../reports/strat01/2026-12-28-historical-compound/cex_attempts.json).
  All 12 combinations in 2022 lost money. The $25 cap is on BUY debit only;
  gains above the cap cannot be deployed without limit. All 12 long-window
  cases exceeded 10% observed drawdown. This is not a DEX-linked experiment.
- Independent daily BTC/USD Bitstamp-labeled public mirror: 5,610 daily rows
  (2011-08-18 to 2026-12-26). Exact pinned Git blob and SHA256 verified; not
  independent primary exchange byte verification. A separate six-window,
  four-strategy, two-sizing, two-cost preregistered retrospective design:
  96 rows, 64 computed, 32 blocked on three zero-volume dates in 2015.
  36 positive, 8 negative and 20 zero outcomes (including cash/no-entry).
  128,000 exploratory 30-day block replicates. The strict blocked windows
  remain present; availability-only windows were added before performance.
  The daily experiment has no drawdown stop, uses daily-close marks and
  fixed last-day close liquidation, and is not the deployed strategy.
  Entry cap is $20, not a cap on sale gross or subsequent position appreciation.
  Uncapped 20% theoretical sizing is not authorization.

## Newer 64 daily dates, 2026-10-24 through 2026-12-26

With doubled assumed costs, capped $20 entry (and uncapped 20% entry giving
the same outcomes in this window):

| BTC strategy | Net account return | Geometric daily | Daily-mark drawdown | Closed cycles |
|---|---:|---:|---:|---:|
| Cash | 0% | 0% | 0% | 0 |
| 20% buy and hold | -7.942% | -0.1292% | 9.429% | 1 |
| SMA20/100 | -2.534% | -0.0401% | 2.534% | 1 |
| 30d return positive | 0% | 0% | 0% | 0 |

2023-01-01 to 2026-10-24 capped double-cost SMA returned +27.291% with
9.737% close-mark drawdown, but 30-day block p05 cumulative -2.389%;
momentum +27.430%, 9.447% close-mark drawdown, p05 -1.046%.
The 4,270-day coverage-only window produced high gains with unacceptable
risk: capped hold +4,364.348% / 79.703% drawdown, SMA +378.973% / 47.394%,
momentum +184.529% / 20.335%. Uncapped theoretical SMA +819.995% / 51.061%,
momentum +394.264% / 30.840%. The $20 cap at entry does not limit gains or
losses on an unchanged position. These market histories span large BTC
rallies, are not untouched OOS, and carry no guarantee. None passes all
exploratory count/PF/drawdown/positive lower bounds.
[All daily outcomes](../../reports/strat01/2026-12-28-historical-compound/btc_daily_attempts.json).

## Native Base DEX: outstanding blocker

275/275 exact stored capture blobs verified; 125 paired candles across
371 expected slots, 246 missing, 43 timely, longest 5 rather than 194 needed.
Latest retained usable paired close 2026-12-10 08:00 UTC. No exact original
old raw source recovered across the specified 16 Git tree snapshots.
GeckoTerminal endpoint inaccessible from supported routes; no provider
restriction bypass, no paid key. No execution prices at +60s, complete
costs, or genuine qualified prospective days (0/90). Do not combine source
proxies or extrapolate historical figures into a funding proposal.
[Archive coverage](../../reports/strat01/2026-12-28-historical-compound/base_archive_coverage.json),
[archive recovery](../../reports/strat01/2026-12-28-historical-compound/archive_recovery_summary.json),
[price check](../../reports/strat01/2026-12-28-historical-compound/price_crosscheck.json),
[independent review](../../reports/strat01/2026-12-28-historical-compound/quant_harness_independent_review.json).

## Reproduce

Obtain the exact external source bytes lawfully (not redistributed), per the
source manifests. Coin Metrics data CC BY-NC 4.0, mirror OHLCV license not
explicit; no affirmative commercialization rights assumed. Code is offline.

From repository root, use a new local scratch path for each output:
    python scripts/normalize_historical_cex_proxy.py --source PRIVATE_DATA --output NEW_PAIRED.csv --manifest NEW_SOURCE.json
    python scripts/strat01_historical_compounding.py --csv NEW_PAIRED.csv --manifest reports/strat01/2026-12-28-historical-compound/cex_replay_manifest.json --out NEW_4H.json
    python scripts/strat01_proxy_price_crosscheck.py --proxy-dir PRIVATE_DATA --reference-dir PRIVATE_CM --out NEW_CROSSCHECK.json
    python scripts/strat01_btc_daily_mirror_diagnostic.py --csv PRIVATE_BTC_DAILY.csv --manifest reports/strat01/2026-12-28-historical-compound/bitstamp_source_manifest.json --protocol research/strat01/2026-12-28-btc-daily-protocol.json --availability-addendum research/strat01/2026-12-28-btc-daily-availability-addendum.json --output NEW_DAILY.json
    PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_strat01_historical_compounding.py'

Full report checksums and test receipt in the release manifest. Both datasets
are distinct retrospective source proxies; do not sum overlapping durations
or count the two model families as 148 independent samples. 148 actual
historical scenario runs, 128 coverage-only skips, 276 attempted rows; not
276 completed backtests. Decision stays NO-GO.
