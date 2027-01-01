# Four hours on Binance Spot · 31 December 2026

**Financial NO-GO.** No tested account exceeded 18,000 USDT from 10 USDT. Even a generous hindsight bound rules this out for the tested starts, pairs and at most 360 sequential cash-funded round trips. This does not cover other assets, off-grid starts, more trades, unrecorded prices or future periods. USDT denotes quote units, without assuming dollar convertibility. Execution DISABLED, authorized capital zero, zero paper days, actual P&L unknown.

## Sample and rule

Main `39ff216`, branch parent `c7915c6`, plan `81a8232`, first implementation `fb547cf`, finer time plan `84fd812`, reconciliation `9dccd8f`, rotation plan `03ba280`, code `c4f9393`. All times UTC. Read the [Binance public Spot archive](https://github.com/binance/binance-public-data) and [market-data-only API](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md) once per pinned request on 31 December. See manifests below for exact URLs, receipt times and hashes. No credentials. For both BTCUSDT and ETHUSDT, verified monthly checksums and 43,200 November minutes each. Recent requests received at 00:36:02 and 00:36:04 returned 1,000 minutes each. Excluded the open tail using request start. Each retained 999 closed minutes from 30 December 07:57 to 31 December 00:36 exclusive. No gaps filled. A snapshot is not ongoing monitoring.

[TradingView](https://www.tradingview.com/policies/) was consulted for display only. [Toobit service terms](https://www.toobit.com/en-US/support/terms-of-service) restrict access and automated reuse. Eligibility and permission were not established. No Toobit API or chart ingestion. No transfer of prices to Toobit or Base. No raw candles or private HTML in Git.

Every 240-minute window advances one minute. 43,721 shared starts, 87,442 symbol windows, only 184 disjoint times per symbol. Separate challenges start flat. SMA20 compares the close to its trailing 20-close average including itself, buys above, exits otherwise and waits one complete minute before the next open. Last bar permits only scheduled close liquidation. Modeled 10 bps fee and 5 bps adverse price per leg, then double both. Divisible all-in spot deliberately omits venue minima, latency beyond the rule and liquidity limits. This hypothetical challenge cannot operate under the current Arz reserve of 10. Risk settings did not change. No tuning. Separate continuous paths never reset inside either sample.

| Spot | UTC | Windows / پنجره | SMA 1× best / median | SMA 2× best / median | SMA 1× positive | Hold 1× best | Single trip high/low × 10 | 360 upper × 10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| BTC | Nov | 42,961 | 10.1401 / 9.5732 | 9.9692 / 9.1802 | 338 | 10.4881 | 10.6425 | 10,486.35 |
| ETH | Nov | 42,961 | 10.2228 / 9.5622 | 9.8909 / 9.1589 | 213 | 10.6714 | 10.7750 | 3,814.37 |
| BTC | Dec 30–31 | 760 | 10.0058 / 9.6724 | 9.7357 / 9.3380 | 3 | 10.5063 | 10.5714 | 767.25 |
| ETH | Dec 30–31 | 760 | 9.9835 / 9.5674 | 9.7760 / 9.1495 | 0 | 10.3567 | 10.4278 | 393.32 |

| UTC 2026-12-30 20:36 → 2026-12-31 00:36 | SMA 1× | SMA 2× | Hold 1× | Hold 2× | Cash | Closed |
|---|---:|---:|---:|---:|---:|---:|
| BTC/USDT | 9.8444 | 9.4395 | 10.5063 | 10.4748 | 10 | 14 |
| ETH/USDT | 9.9295 | 9.5784 | 10.3567 | 10.3257 | 10 | 12 |

Amounts are final USDT balances. The last column of the first table rounds bounds upward. The best SMA result was 10.2228 at the 14 November 23:12 ETH start. Only 554 symbol windows beat cash at 1× and zero at 2×. The continuous November SMA simulation decayed to 0.002426 BTC-market USDT and 0.001719 ETH-market USDT after 2,719 and 2,780 closed cycles. Fractional fills at tiny balances are hypothetical. Recent uninterrupted 1× endings were 8.6405 and 8.5335. Repeated turnover was costly. These overlapping challenges are descriptive, with no independent holdout.

## Why the upper bound works

Let R be the largest high/low ratio across the time slices and available instruments in one window. Multiply every buy price by R. Within each slice the adjusted low is now at least the high. Further instantaneous round trips cannot add wealth. Carry the best achievable adjusted cash and units of each asset, sell previously held units at each high and allow cash to buy either asset at its adjusted low. A path with n closed trips multiplies its adjusted final cash by R to power n to recover its frictionless optimistic value. Using R to power 360 bounds every eligible path. The code rounds outward. Liquidity is unlimited and all high/low ordering is favorable. The bound is **not** a tradable gain.

* Initially 960 ETH windows were inconclusive. The follow-up split all six ETH minutes with high/low ≥ 1.017 into 360 seconds. Reconciled OHLC, volume and trade count. At 4 November 15:08:39, 7,616 consecutive aggregate records covered 17,048 underlying trades. Exchange IDs resolved ties inside a millisecond. Retained only that second. All 960 ambiguities resolved, previous account outcomes unchanged.
* The post hoc rotation check allows the entire BTC minute range during each finer ETH slice. Maximum shared-cash upper bounds were 10,713.69 USDT in November and 767.25 in the recent sample, rounded up. Independent looser calculation multiplied 10 × R^360 by the product of the largest positive high-to-high growth factor per step across assets, flooring each factor at one. Those bounds also stayed below target at 12,279.35 and 852.49. Neither calculation establishes attainable returns.
* Independent Decimal accounting reconciled best, last and uninterrupted SMA balances for both costs and all samples. The initial test expected the first false decision in the second row. The series actually remains above its average until 20 equal closes and schedules the exit at index 42. The fixture was corrected. No trading parameter changed.

## Reproduce privately

From the repository on Python 3.12 with the retained files in the sibling directory below. Do not fetch a new rolling response to recreate the original. Use a fresh private directory and keep it outside version control. The optional last command needs Playwright and local Chromium. Offline runs returned exit 0 for control (38 entries), 20 focused tests, the Linux suite (2,289 passed, zero failed, four skipped), synthetic example, repository verification and the replay commands. Three matrix tests passed separately on Windows. The remaining period test lacks locked dependencies. Headless checks matched 32 balances in both languages at three widths with zero network requests. The refined result, shared result and chart were byte-identical on repeat.

| Artifact / فایل | SHA-256 |
|---|---|
| [Plan](../../research/strat01/2026-12-31-four-hour-spot.json) | `b7f1789208015bed5488093e3355dfdcec38821f2665531ed81a5ffe3126efc3` |
| [Minute sources](../../research/strat01/2026-12-31-four-hour-spot-inputs.json) | `11fecf2b7467a00398366dba931cfdf4419504e590ae156076900415523804a6` |
| [Refinement](../../research/strat01/2026-12-31-four-hour-refinement.json) | `c775c29138a74052bfef1be339c17942f20190354947f5e1c9f0811ae01ac237` |
| [Fine sources](../../research/strat01/2026-12-31-four-hour-refinement-inputs.json) | `2adc62a3636b1d3e49ff083c2286909cee8b19a714af7f7e9338966e21a32c2b` |
| [Switching](../../research/strat01/2026-12-31-four-hour-switch.json) | `4a54eaa51e46670cec1efb8e19810ed6dd65f4f7fa07f349aba8d54342bba91b` |
| spot-replay.json | `e0878f1817f3ec78480bb2a502a48346de7805de405338397d467c0184ec3753` |
| spot-refined.json | `52a0209a6ac78c8c0cfbca847c44e78d31b6cb7f7f29265782ebe4245d1f684e` |
| spot-switch.json | `979861c4516a8ddcd31bb8a6c6b8d7b70744cfd2d69b3d1e2238723db5ccc498` |
| Arz-4h.html · fa | `6c915ebd2b957a4c8f726ac3a8e99ca741498d9ba6c4de8b1f5086b6ab23b11c` |

```sh
set -e
export PYTHONPATH=src:.
dir=../Arz-Spot-4h-20261231
work=$(mktemp -d)
echo "$work"
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_four_hour_spot tests.test_plot_reports_desk -q
python3 - "$dir" "$work" <<'PY'
from scripts import strat01_four_hour_spot as s
import json, sys
from pathlib import Path
src, out = map(Path, sys.argv[1:])
for index, digest in [(s.INPUTS, s.INPUTS_SHA), (s.FINE_INPUTS, s.FINE_INPUTS_SHA)]:
    for name, meta in json.loads(s.pinned(index, digest)).items():
        with (out / name).open("xb") as f:
            f.write(s.pinned(src / name, meta["sha256"]))
PY
python3 scripts/strat01_four_hour_spot.py --private-inputs "$work" --out "$work/spot-replay.json"
python3 scripts/strat01_four_hour_spot.py --refine --private-inputs "$work" --out "$work/spot-refined.json"
python3 scripts/strat01_four_hour_spot.py --switch --private-inputs "$work" --out "$work/spot-switch.json"
python3 scripts/plot_reports.py --spot-inputs "$work" --desk "$work/Arz-4h.html" --lang fa
sha256sum "$work"/spot-*.json "$work"/Arz-4h.html
PYTHONPATH=src python3 -m unittest discover -s tests -q
git diff --check
```

```sh
node tests/spot_desk_smoke.cjs "$work/Arz-4h.html" "$work"
```
