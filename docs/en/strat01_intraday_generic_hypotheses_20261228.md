# STRAT01 — higher-frequency generic technical spot hypotheses (28 December 2026)

**Financial decision: NO-GO. Live disabled. $0 authorized capital. Zero prospective qualified days. No proof of profitability.** No Toobit price observations were supplied to this experiment. No assertion about a famous trader's endorsement, proprietary system, or realized results.

## Purpose and frozen method

Test whether distinct short-horizon generic technical ideas can generate enough spot cycles while remaining robust to friction, without retuning the earlier slow/weekly models. Rules and all planned comparisons were frozen before calculating any new results:

- RSI(6 bar, simple gain/loss ratio) recovery through 30 conditioned on close above SMA(48); exit at RSI >=60, lost trend or 12-bar holding duration.
- Lagged 24-bar z-score recovery in positive 72-bar average trend; exit at zero z, lost trend or 12-bar holding duration.
- Close-only 24-bar Donchian breakout and 12-bar exit channel, maximum 24-bar holding duration; generic channel concept, not a reconstruction of a specific proprietary system.
- 12-bar SMA reclaim after two declining closes, conditioned on positive 72-bar momentum; exit on lost condition or 16 bars.

Every model uses only completed candles, a full extra bar delay between signal boundary and fill, one long position at a time, no leverage, $100 starting account, at most 20% of cash/$20 all-in BUY debit, $10 cash reserve, $5 minimum buy debit; candidate soft drawdown lock 8% and numeric drawdown gate 10%, not hard loss cap. Ending exposure explicitly marked after hypothetical exit costs, never a fictitious closed cycle. Passive hold of each asset and cash are matched benchmarks. Observed open/close marks omit intrabar extremes. No source prices or per-trade price lists embedded.

Cost cases per leg: **10 bp + $0 (fee-floor-like sensitivity, not Toobit all-in)**, 25 bp + $0.02 and 50 bp + $0.05 stress. None are verified Toobit commission, deal spread, impact, rounding/minimums, gas or execution quotes. This is deliberately separate from account eligibility and venue permissions. No API eligibility, current quote, or trade has been verified for Toobit; no order placed.

## Time coverage and data class

Known authorized historical sources, not untouched OOS; do not pool across venues, timeframes or reset windows. The bar-count rules have different economic horizons on 1h versus 4h series. Each interval below starts a new $100 account; inside interval, daily marks and nonoverlap quarterly partitions compound continuously. No pooled compound wealth claim across gaps or separate experiments.

| Source / bar frequency | Fixed scored periods UTC, end exclusive |
|---|---|
| Primary Coinbase exchange ETH-USD/BTC-USD spot 1h CEX proxy | Feb 2–May 8 2026; May 13–Dec 19 2026 |
| Native exact Base pool candles, 4h, execution unverified | Mar 1–Jul 1 2026; Jul 1–Dec 28 2026 |
| Third-party Binance-labelled ETHUSDT/BTCUSDT mirror, 4h CEX proxy | Jan 1 2021–Jan 1 2023; Jan 1 2023–Jan 1 2026 |

The Coinbase source contains 7,990 emitted hours per asset vs 7,992 expected. Two synchronized absent hours and four zero-volume hours are rejected (7,986 valid paired hours), no imputation. First two long contiguous intervals with 96-bar warmup and complete UTC day rounding; very short late-December segment excluded by fixed 60-day minimum. Other windows also require all 96 warmup bars and all scoring bars. Native price anomalies already known and retained; price conclusions require verification. This is not a matched, same-clock-horizon venue comparison; no Toobit destination prices. Within each source, scoring intervals do not overlap; 2026 sources overlap in time. No train/test fitting was done, but repeated historical hypothesis research means no untouched OOS.

## Results (all attempts, not ranking/selection)

126/126 planned rows scored: 72 candidate and 54 benchmark rows. 8 candidate rows positive and 64 negative, no zeros. All 24 candidate stress rows negative. 39/72 soft-lock triggers. 5 low-cost rows reached at least 100 modeled closed cycles. Zero of 72 passes every frozen numeric gate and zero of four candidates passes the joint all-cost/all-window conjunction.

For 132 of 144 planned block comparisons, 20,000 each yielded 2,640,000 actual bootstrap replications. The 12 30-day bounds in Coinbase's first 95-day window were not evaluated because 120 days are required; the 7-day bounds and all 126 rows still scored. No missing bounds converted to zero. Family multiplicity 144 includes planned comparisons and does not correct over earlier research families. Zero positive adjusted bounds conjunctions.

All 8 positive rows are listed here without recommending or selecting them. Returns are net compound whole account within stated window. Lower bounds are corrected **daily geometric return %**, not total returns.

| Window | Rule / assumed cost | Compound return | Observed DD | Closed modeled cycles | PF | 7d / 30d adjusted daily lower |
|---|---|---:|---:|---:|---:|---:|
| Base second | RSI / low | +0.257882% | 1.173871% | 25 | 1.12882 | −0.017847% / −0.012045% |
| Base second | z recovery / low | +1.040286% | 0.714728% | 13 | 1.74760 | −0.016707% / −0.013681% |
| Base second | Donchian / low | +1.302566% | 5.409765% | 24 | 1.14955 | −0.079598% / −0.072543% |
| Mirror 2021–22 | Donchian / low | +0.768864% | 8.033862% | 32 | 1.03218 | −0.043840% / −0.033828% |
| Mirror 2021–22 | SMA reclaim / low | +6.188257% | 5.870882% | 54 | 1.44265 | −0.024167% / −0.021385% |
| Mirror 2023–25 | Donchian / low | +12.235709% | 8.017408% | 127 | 1.32813 | −0.019394% / −0.023347% |
| Mirror 2023–25 | Donchian / mid | +2.074857% | 8.060718% | 85 | 1.07594 | −0.024546% / −0.025962% |
| Mirror 2023–25 | SMA reclaim / low | +0.931272% | 3.920117% | 109 | 1.05344 | −0.017238% / −0.016673% |

Of the 100+ closed-cycle rows, the other three are losses: Coinbase second RSI low 144 cycles, −8.1921%; Coinbase second Donchian low 126 cycles, −2.4916%; mirror 2023–25 RSI low 233 cycles, −5.7953%. Thus availability of >100 **modeled** closures does not establish independent settled trades or robustness. The positive 127-cycle low-cost mirror Donchian path fails PF >=1.5 and adjusted lower bounds; when stressed, only 37 cycles before lock and −4.5480% net. Coinbase has zero positive rows; native three, mirror five. The higher-frequency hypothesis does not provide sustainable evidence.

## Reproducibility

Full report `reports/strat01/2026-12-28-intraday-generic-hypotheses/all_attempts.json`: SHA-256 `9c0461a245276aabf13e88a9b53dd8ce7f4511e1600ceb0859decdf67a31a421`. Two independent program invocations with the same authorized inputs yielded byte-identical JSON. 15 targeted synthetic tests passed (timing, exact warmup and score coverage, digest, cash and cost, stop behavior, cycle and fold accounting, proper skips). Inputs are not redistributed. Given original copies matching frozen digests, local execution:

```bash
PYTHONPATH=src:. python scripts/strat01_intraday_generic_hypotheses.py \
  --coinbase-root /path/to/authorized/hourly_inputs \
  --native-csv /path/to/native_paired_4h.csv \
  --native-manifest /path/to/native_paired_manifest.json \
  --mirror-csv /path/to/cex_paired_4h.csv \
  --mirror-manifest /path/to/cex_replay_manifest.json \
  --out /path/to/new_report.json
PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_intraday_generic_hypotheses.py
```

- Protocol SHA-256: `dce6ce620217f15dbf109adb474cbe42f5af9f38f87617c0971617b32a112008`
- Implementation SHA-256: `c25e2d300cdb5dc4fd5b2b8fdbc7383dc8b77eb846029fa609397e2d042de6de`
- Test SHA-256: `4ea0c2badabf89a39bbbbbc311900bbacea6e4aa3aa14541b99f2aa2529562e0`

No parameter adjustments after outcomes. Additional Toobit sources, if independently available, demand a new coverage receipt before scoring, unchanged rules and appropriate venue-specific verified execution assumptions. This is not an approval to use the exchange or capital.
