# STRAT01 weekly cross-source diagnostic — 28 December 2026

**NO-GO. Live disabled, authorized capital $0, qualified prospective days 0. No proof of profitability.** The independent historical price provider reproduces the direction and approximate magnitude of the two positive weekly hypotheses on a matched calendar, but the replay still fails the original evidence gates. Neither source supplies verified size-adjusted DEX execution.

## Coverage, source and freeze

Coinbase Exchange supplied primary hourly ETH-USD and BTC-USD candles, not USDT or wrapped tokens on Base. Requested UTC range 2026-01-29 00:00 through 2026-12-28 00:00 exclusive: 7,992 hours expected, 7,990 emitted each. Both assets omit May 8 05:00 and Dec 19 17:00; both have zero volume May 8 at 02:00, 03:00, 04:00, and 06:00. The exact 4h aggregation refuses any bucket with absent or zero-volume hour, leaving 1,995 of 1,998 paired bars. Excluded buckets start May 8 00:00, May 8 04:00, Dec 19 16:00 UTC. No fill or interpolation. Therefore the original 300-day Coinbase replay (Mar 3–Dec 28) **did not run**; all 27 original rows are explicitly skipped without return metrics.

Before any matched-window performance was computed, the coverage-only addendum froze the alternate longest contiguous segment rule, all file hashes, all 4 original hypotheses, 5 benchmarks, 3 costs, and matched native source replay with unchanged code. Its deterministic longest segment is May 8 08:00 to Dec 19 16:00 exclusive (1,352 bars); after 194-bar warmup and complete UTC day rounding the scored interval is **Jun 10 00:00 to Dec 19 00:00 UTC exclusive, 192 days**. Both venues use the same scored calendar and warmup. Each starts a separate $100 modeled account; no price substitution. These are known, overlapping calendar observations, not two independent temporal samples or new untouched OOS. Native observations can have substantial price anomalies; independent quote and swap-level audit still required.

## Executed results

54 matched rows: 24 candidate rows and 30 cash/hold benchmarks. All combinations reported; no winner selection. Exact skip 27 + matched 54 = 81 planned rows. Whole account net compound return, with positive modeled per-leg cost. Costs: mid 0.15%+$0.01; double_mid 0.30%+$0.02; stress 0.30%+$0.05. These are not verified realized cost estimates.

| Fixed hypothesis | Coinbase mid/double/stress | Native Base mid/double/stress |
|---|---:|---:|
| Weekly relative absolute | +7.3679% / +7.1823% / +7.0514% | +7.3621% / +7.1766% / +7.0457% |
| Weekly breadth absolute | −0.2441% / −0.6427% / −0.9418% | −0.2142% / −0.6130% / −0.9121% |
| Weekly relative risk-adjusted | +4.9630% / +4.6443% / +4.3960% | +4.9360% / +4.6177% / +4.3693% |
| Weekly breadth risk-adjusted | −0.9136% / −1.3475% / −1.7034% | −0.8809% / −1.3149% / −1.6708% |

All 12 paired candidate model/cost results agree in return sign; each source has six positive and six negative rows. In stress, relative absolute Coinbase +0.035495% geometric daily, DD 3.47476%, 2 closed modeled cycles, PF 6.5731; native +0.035467% daily, DD 3.46644%, 2 closed modeled cycles, PF 6.6459. Relative risk-adjusted Coinbase +0.022409% geometric daily, DD 2.67667%, 4 closed modeled cycles, PF 2.9199; native +0.022276% daily, DD 2.66876%, 4 cycles, PF 2.9121. DD uses only observed open/close marks, not hard losses or intrabar extremes. The stress benchmark cash returns zero; stopped ETH hold +4.8060% Coinbase and +4.7938% native; passive ETH −1.6151% / −1.6268%, passive BTC −5.3161% / −5.3173%.

Neither positive path clears the 100 closed modeled cycles gate; low cycle counts make PF unreliable. 960,000 bootstrap replications (20,000 each, blocks 7 and 30 days, original multiplicity 48 across the matched family only). Relative absolute stress adjusted lower geometric daily bounds, Coinbase −0.049584% and −0.044803%; native −0.049193% and −0.044934%. Relative risk-adjusted bounds also negative. All 24 candidate rows fail at least one frozen numeric gate and all four hypotheses are rejected by the joint matched-source, all-cost conjunction. Comparable venue-specific evidence is encouraging for *research direction only*. It does not erase the previously explored many hypotheses, native anomalies, lack of independent cycles, or non-verified fills/costs. No extrapolation/annualization.

## Reproduction and tests

The frozen weekly implementation remained byte-identical. All 15 synthetic wrapper tests passed (digest guards, truthful source identities, exact coverage, no imputation, invalid values, original skip, frozen model/cost routing). A repeat actual replay produced byte-identical result JSON. Frozen hashes:

- Original Coinbase crosscheck protocol `8a3c0c516e0339b0d1a076016ee358c3e63c90f33b96e221095e21e3e0a95580`;
- Coverage-only addendum `eb2edbd52da9d18ded7f0a6ff24f0c34ffeea3bedbca57f404d22a07d0bdf84f`;
- Wrapper `a7503a259d78b69323bf1f20eb1febf7c6c4a2c4aea00f955acd9784905cd579`;
- Unchanged weekly code `046a964ae4a3019f2528763ff49c5df1682e6143e0c2d5685137ad2f26cdb515`;
- Full replay report `065b201fa4c464a38ac7511a605cb896e2ba653b171061a2d37070fe5fb1f5a7`.

Report: `reports/strat01/2026-12-28-broader-crypto-validation/coinbase_weekly_crosscheck.json`. Source bars must be provided separately using the pinned hashes and explicit source metadata; they are not embedded, and no per-trade price list is delivered. Given the actual authorized source copies, run:

```bash
PYTHONPATH=src:. python scripts/strat01_coinbase_weekly_crosscheck.py \
  --coinbase-csv /path/to/coinbase/paired_4h.csv \
  --coinbase-manifest /path/to/coinbase/paired_manifest.json \
  --hourly-audit /path/to/coinbase/hourly_source_audit.json \
  --price-audit /path/to/coinbase/native_price_crosscheck.json \
  --native-csv /path/to/native/paired_4h.csv \
  --native-manifest /path/to/native/paired_manifest.json \
  --out /path/to/new_replay.json
PYTHONPATH=src:. python -m unittest discover -s tests -p test_strat01_coinbase_weekly_crosscheck.py
```

All inputs are checked against exact immutable digests before scoring; output must be a new file.
