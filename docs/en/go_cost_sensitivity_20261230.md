# Faster offline confidence checks and the effect of costs · 30 December 2026 UTC

**No investment approval.** All nine historical paths failed the test even after removing modeled execution costs. Only mean reversion had positive total returns at the archived reference prices. The three variants reuse one window. None establishes repeatable profits.

Reviewed main `39ff216eace4c6c40ccef2d9e638c7fa5c1fb60b`. [Protocol](../../research/strat01/2026-12-30-base-cost-removal.json) frozen in `d0f8db246b69b89ef50116d38f131171874e9d8c` before calculating the new sensitivity. Code `251386c23762670a3476d58e2c917904c6ab0a6f`. PRs #112–116 were open and separate at review. This branch changes offline diagnostics, tests and documentation only.

## Could cheaper fills suffice?

Use the saved Base WETH/USDC four-hour ledgers for 9 September 16:00 through 13 October 00:00 UTC exclusive. Each path has 200 marks and 33 full UTC days. Cash starts at $100 in each simulation. Preserve the actual modeled quantities, previous-bar signals, next-open timestamps and terminal inventory. Rebuild reference cash at the recorded reference prices. Independently add the cumulative commission, gas and adverse slippage once to marked equity and reconcile at every bar. Reject unmatched fills, nonempty attempt logs and unexplained balances. No alternative sizes, decisions, stop paths or invented liquidations. Different original fill prices can produce different quantities across cost cases.

| Strategy / راهبرد | Case / هزینه | Net % | Net lower %/day | No costs % | No costs %/day | No costs lower %/day |
|---|---|---:|---:|---:|---:|---:|
| Mean reversion | 1× | +0.14273 | −0.09983 | +0.46319 | +0.01326 | −0.09052 |
| Momentum | 1× | −1.84631 | −0.17782 | −1.32763 | −0.04049 | −0.15676 |
| Trend | 1× | −2.44431 | −0.15274 | −1.96762 | −0.05447 | −0.13588 |
| Mean reversion | 2× | −0.17770 | −0.10631 | +0.46272 | +0.01325 | −0.09048 |
| Momentum | 2× | −2.36292 | −0.19906 | −1.32631 | −0.04045 | −0.15592 |
| Trend | 2× | −2.91833 | −0.17107 | −1.96566 | −0.05442 | −0.13441 |
| Mean reversion | $0.10 gas | −0.57727 | −0.11456 | +0.46319 | +0.01326 | −0.08836 |
| Momentum | $0.10 gas | −3.01631 | −0.22821 | −1.32763 | −0.04049 | −0.15977 |
| Trend | $0.10 gas | −3.52431 | −0.19852 | −1.96762 | −0.05447 | −0.13436 |

The original 1× costs were 5 bps commission, 10 bps slippage and $0.01 gas per fill. At 2× all three double. The last case raises gas alone. Cash returned zero. The $20 passive allocation marked open returned −0.40479%, −0.44437% and −0.49479%. Mean reversion closed four cycles, momentum and trend six each. Momentum still held inventory. A reference price is hypothetical. These are total account percentages and full-day geometric growth, without external flows or day resets.

Every lower bound is negative. The test requires positive total return and positive lower daily growth. Estimate the latter from midnight log returns using circular blocks of seven days, 20,000 draws and seed 20261228 plus the zero-based path index in table order. The new comparison family includes nine net and nine cost-removed paths. Take sorted mean index 55 (zero-based, one-sided 0.05/18) and apply `expm1`. The existing nine-comparison diagnostic remains separately reproducible. These bounds depend on this short reused history and cannot correct for all prior strategy selection. An independent decimal cash reconstruction with direct resampling agreed within 4×10⁻¹⁵ percentage points on all nine reference bounds.

## What became faster

Profiling the nine-case command attributed 3.56 of 3.78 seconds to resampling. Go precomputes exact circular sums using integers scaled to a common binary unit, consumes CPython random words in order with rejection sampling, and truncates the final block. The ordinary Python path remains the default. Go is opt-in. The helper uses only the standard library and has no trading interface. A missing compiler, invalid response or exhausted random buffer fails the requested Go run. Only pass an executable you trust to `--go-binary`.

Linux amd64, CPython 3.12.3, Go 1.27.4. One warm-up followed by five timed CLI invocations per mode in rotating order, each with a fresh output and the original hash verified. Median Python 1.27846 s, Go including a warm-cache build 0.82186 s (1.56×), Go with a reused executable 0.29867 s (4.28×). These local measurements apply only to the nine-case diagnostic. A cold build may take longer. Python and Go produced identical bytes on each host. Windows CPython 3.12.10 and Linux differed by at most 2.78×10⁻¹⁷ in numeric fields. All decisions agreed.

## Reproduction and limits

The Linux commands below returned 0. Standalone suite 2,250 passed, zero failed, four skipped. Two native tests passed on Linux and Windows. Three skipped family tests passed separately on Windows. The frozen period integration lacks its locked external engine. The compatibility run added the disjoint changes from #112–116 (excluding their restart notes) and passed 2,301 Python tests with zero failures and four skips, plus 104 saved account checks. No GitHub merge.

The Base source still covers 125/385 paired slots with 5/194 consecutive, zero qualified days and no original 999-bar CSV. Toobit settlement, execution delay and fee history remain unverified. Next require independent, authorized same-market history, actual costs and a frozen future window. Do not retune on these observations. Preserve the old paper journal. Any changed runtime requires technical review and a new experiment identifier. Capital $0, live DISABLED.

| SHA-256 | File / فایل |
|---|---|
| `dee31ac2f4142d615ccb4bfdb41b7b6cc5ce11bdcd63dd0fd67a6544c8c953db` | [Protocol and 19 additional source pins](../../research/strat01/2026-12-30-base-cost-removal.json) |
| `de25e4a8f7940908049f5fd4c55ca40ecc7a8d846ce166cc14f3cd671728dc58` | [Python, 18 original source pins](../../scripts/strat01_geometric_robustness.py) |
| `e335f42ca0c1fa91ff11320baaecf61a2ba54748adb08946e792dee19c77777f` | [Go](../../scripts/blockbootstrap/main.go) |
| `530fcb888e1b344a39ce7e537a95a0884ad0161ecea14026e81e6f642f89789c` | [Linux, original nine](../../reports/strat01/2026-12-28-independent-geometry/diagnostic.json) |
| `74ae681db94f480f4764b49e47dc5f027de543c27a289d457c41e765b5f3338e` | Linux `cost-removal.json` |
| `35d08821387ba0c4d3dab0a87df19da3a0e0c8017b966d6d906417c6e9641dca` | Windows `cost-removal.json` |
| `ebcb155b3dc42cc270322342d2edd9d3115dff0299edce795783ca548d802016` | Windows amd64 `arz-bootstrap.exe`, Go 1.27.4, `-trimpath -buildvcs=false` |

```sh
set -e
export PYTHONPATH=src:. CGO_ENABLED=0 GOTOOLCHAIN=local GO111MODULE=off GOPROXY=off
out=$(mktemp -d)
echo "$out"
python3 scripts/verify_research_control.py
go test -count=1 ./scripts/blockbootstrap
go vet ./scripts/blockbootstrap
go build -o "$out/bounds" scripts/blockbootstrap/main.go
python3 scripts/strat01_geometric_robustness.py --backend go --go-binary "$out/bounds" --output "$out/base.json"
cmp "$out/base.json" reports/strat01/2026-12-28-independent-geometry/diagnostic.json
python3 scripts/strat01_geometric_robustness.py --backend go --cost-removal --output "$out/cost-removal.json"
python3 scripts/strat01_geometric_robustness.py --cost-removal --output "$out/python.json"
cmp "$out/cost-removal.json" "$out/python.json"
python3 -m unittest tests.test_geometric_acceleration tests.test_strat01_geometric_robustness -q
PYTHONPATH=src python3 -m unittest discover -s tests -q
```
