# Frozen daily cross-asset direction-disagreement diagnostic — 2026-12-29

Reviewed main `568ec15c61d77c38a5850591876e6036bd9a869e` (PR110). **NO-GO / real capital $0 / live trading DISABLED.** This is a broader-frequency retrospective diagnostic, not strategy promotion. No new market calls, exchange access, leverage, account funding, live order, risk-control change or optimization of parameters.

## Frozen rule and evaluation
The hypothesis is that a temporary relative mispricing may follow a completed day when BTC and ETH have opposite close-to-close return signs (not a fitted return magnitude or oscillator). At UTC midnight use only the last two complete UTC days; BTC down/ETH up means long BTC, or vice versa. Ties/no disagreement do not trade. Entry at the next 06 UTC open (one six-hour delay), hold exactly 24h, then intended exit at 06 UTC next day. Earliest eligible signal reserves its time slot before checking future coverage; overlap and same-boundary entry/exit not permitted. Missing trade paths are censored, not filled. No future membership or magnitude filters. The test deliberately broadens the previous rare stress/shock hypotheses, but does not force trade counts or imply a spread equilibrium.

The code, tests, parameters and corrections were frozen at 2026-12-28T23:11:06.284246Z, before any real return computation for this candidate. Retained primary Coinbase USD BTC/ETH 6h inputs (Jan 2018 through Dec 27 2026 UTC) are exact prior hash-pinned validated exports. This is not the selected destination exchange, DEX execution, prospective paper, independent fresh holdout or proof of a trade fill.

## Historical opportunity versus directional value

3,283 possible midnight decisions: 4 unavailable, 3,279 evaluated, 2,724 not triggered, 555 triggers. Eighty-four were skipped by overlap or same-boundary restriction; all remaining **471 nonoverlap events scored** (0 gap/right-censored triggered paths) and all 471 matched the contemporaneous prior winner. Nonoverlap does not imply statistical independence or settlement. ERA counts 159 / 148 / 164. The benchmark buys the same-time previous winner with identical $20 debit, duration and assumed cost; its return is diagnostic, not a second candidate to select. Mathematical average of the two alternative choice outcomes is not executable two-position portfolio.

| Modeled relative + fixed cost per leg | Mean loser net / nominal $20 per trade | Mean same-time winner net | Matched loser excess, pp | Loser positive fraction | PF |
|---|---:|---:|---:|---:|---:|
| 0.10% + $0 | −0.4699% | −0.5786% | +0.1088 | 43.31% | 0.7015 |
| 0.25% + $0.02 | −0.9672% | −1.0756% | +0.1083 | 34.39% | 0.4838 |
| 0.50% + $0.05 | −1.7598% | −1.8674% | +0.1076 | 24.63% | 0.2754 |

All 12 era/full × cost rows have negative mean loser net results. Mid-cost mean by era: −1.2159% (159), −0.7403% (148), −0.9309% (164). Mid-cost paired excess +0.2072, +0.1707, −0.0438 percentage points respectively: relative advantage reverses in the latest era. Full sample 471 events overlap the 3 partitions; none is an untouched OOS sample. Both event metrics' corrected 7/30 day lower bounds are negative in **all 48 planned comparisons**. At mid cost the full-sample lower bounds of own return are −1.6620% and −1.6607%; paired −0.3067 and −0.2641 points (7/30 day). No threshold change or new selection followed these outcomes.

## Continuous account including risk controls and inactive days

Longest available paired complete-day segment (2018-08-11 through exclusive 2026-12-28) minus two days warmup: 3,059 days from 2018-08-13. Independent $100 accounts, one spot position, all-in cap min($20, 20% current cash, cash minus $10 reserve), nominal min $5. A permanent 8% soft risk lock based on modeled exit-cost-adjusted equity, conservative high-before-low envelope learned at bar completion, liquidation delayed one bar unless earlier intended exit. No reset. It is not a hard loss guarantee. There are 515 intended triggers, 77 overlap/same-boundary skips and 438 scoreable opportunities in this continuous window. These are not actual account trades.

| Modeled cost / leg | Candidate end equity | Total net return | Daily geometric | Closed cycles | PF | Conservative DD | Permanent lock UTC |
|---|---:|---:|---:|---:|---:|---:|---|
| Low | $94.1545 | −5.8455% | −0.001969% | 20 | 0.5062 | 8.0854% | 2018-12-09 00:00 |
| Mid | $92.9958 | −7.0042% | −0.002374% | 19 | 0.4297 | 8.6823% | 2018-11-30 12:00 |
| Heavy | $91.1485 | −8.8515% | −0.003030% | 18 | 0.3398 | 10.0718% | 2018-11-25 00:00 |

The 438 trade opportunities do not survive unchanged as funded account cycles: 418/419/420 entries are skipped after the modeled risk lock (or other capacity conditions), and all accounts remain flat through the end. Low/mid costs satisfy only the DD threshold, not 100 cycles, PF≥1.5, positive geometric day or positive corrected lower bounds; heavy additionally fails DD. Candidate beats the same-timing risk-locked winner account in low/mid costs only (−9.0680%, −7.9537%, −7.3056% winner returns), never cash or both $20 buy-once capped passive20 comparators. Mid-cost BTC/ETH capped passive returns +134.643%/+79.729%, with conservative DD56.675%/65.027%, and no risk approval. None of the three candidate paths qualifies.

Calendar circular moving-block bootstrap: common resamples per era/block at 7 and 30 days, 20,000 draws per metric, 54 of 54 planned comparisons evaluated, 960,000 event draws +120,000 account metric draws (1.08 million total). These are descriptive resampled metric evaluations, with shared draws across metrics, **not additional trades**. Bonferroni denominator 240, retaining the 186 from prior PR110, but not all project research. All 54 adjusted lower bounds (48 event, 6 account) negative. Nonstationary correlated markets, hypothetical costs and repeated project searches constrain inference.

## Verification and release

- 10 distinct synthetic tests passed (strict completed timing, overlap reservation/censoring, actual asset selection, cost formula, matched missing controls, permanent delayed risk lock, terminal inventory, deterministic block sampling and cash).
- Actual report replayed twice, byte-identical.
- Independently re-derived UTC direction flags/dispositions, all 2,826 event/control/cost returns to absolute tolerance 1e-13, all 15 continuous account paths (ending equity to 1e-10, closed cycles/buys/skips, PF/DD and stop date).
- 12 event era/cost summary rows, 15 continuous account rows and all 555 triggering attempts retained. No raw source prices/volume, credentials or market API requests included.

Offline replay: `python -m scripts.strat01_primary_daily_disagreement --input-dir /path/to/retained/primary6h --out /new/path/all_attempts.json`.

**Decision:** The larger opportunity sample materially helps falsify the hypothesis; absence of 100 raw triggers is no longer the main issue for this strategy. It loses after assumed fees at every cost/era and permanent risk controls stop account trading early. No strategy remains qualified for actual investment or prospective paper in this test. No eligibility or Toobit data/costs/future holdout proven, and no prospective paper credit created.
