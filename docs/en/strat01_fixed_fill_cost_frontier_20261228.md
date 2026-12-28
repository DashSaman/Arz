# Historical fixed-fill cost attribution — 2026-12-28

Base: verified main `65aaf999a35f261bee59bfc3570f8a8603e7e2c6` (PR109), tree `f086c81b48b54a395e5863224ab0c5ff69d467c7`. **Financial NO-GO, cost unverified, live DISABLED, authorized real capital $0.** No new market data request, exchange API calls, account access, orders, buying/selling, funding, or risk/strategy/runtime change. Read-only diagnostics.

## What was measured

Every candidate row of the previous six-hour shock study (18 rows) and continuous weekly study (12 rows), all retained and previously scored. All 30 end fully closed, and net account equity, closed-cycle PnL and paid modeled cost reconcile; the prior weekly report exposes cash/equity and no ending asset, shock reports explicitly zero units. No invented fills. The shock engine's sell count is its closed-cycle count (one full sale per cycle; no partial sale). Each report/protocol is pinned to exact current main Git blob SHA and raw file SHA256. Derived fields use decimal arithmetic; reported to 10 decimals, reconciliation tolerance $1e-8.

For fixed historical quantities and reference prices only, `P_before = $100 × historical_net_return + paid_modeled_cost`. The latter cost is reconciled to total gross two-sided turnover × assumed relative rate + number of legs × assumed fixed fee. Signed break-even total-cost budget (basis points of **combined buy and sell notional**) is `10,000 × P_before / turnover`. Negative values are deficits, not zero-cost feasibility. Retaining fixed modeled charge, the remaining signed variable budget subtracts fixed paid charges first.

Arithmetically comparing the published approved existing Spot API taker fee of 0.1% to the **same frozen reference turnover** leaves `P_before − .001 × turnover`; this is fee-only, **not an execution simulation on Toobit**. [Official campaign terms](https://www.toobit.com/en-US/announcement/enjoy-0-maker-and-taker-fees-on-spot-pairs), reviewed 2026-12-28, exclude API from zero fee and require separate approval for existing Spot API users. [Service Terms](https://www.toobit.com/en-US/support/terms-of-service) separately restrict eligibility. No current account fee, eligibility, order depth or market-specific price data. No additional spread/slippage/gas/conversion/withdrawal/precision/fee-asset/tax assumptions.

## Result: distinguish an unprofitable signal from cost sensitivity

| Group | Modeled net positive | Cost-free fixed-path positive | Fee-only fixed-path positive |
|---|---:|---:|---:|
| Shock (18 rows) | 5 | 12 | 12 |
| Weekly (12 rows) | 3 | 3 | 3 |
| All (30 rows) | 8 | 15 | 15 |

22 modeled losers; 15 remain negative even if paid modeled costs are arithmetically removed, 7 have a positive fixed-path pre-cost result but negative modeled net PnL. The 7 are shock rows. No weekly loser is rescued by cost removal. All 30 rows fail the already frozen combined numeric requirements. Among the 2024–26 shock rows, peer-shock remains negative across all three fixed paths; turnover-shock has maximum break-even 13.45–14.23 bps of combined turnover, leaving just 3.45–4.23 bps from the published 10-bps API taker scenario. This budget is extremely narrow, even before previously unknown costs. No assurance any path is feasible. The weekly relative-risk-adjusted positive path has only 12 closed cycles and stops in 2019; favorable historical cost budget does not show durability.

## Verification and limitations

17 targeted tests passed, including digest tamper, malformed numbers, duplicate JSON, cash/cycle mismatch, incomplete/open inventory, cost mismatch and no overwrite. Repeat output is byte-identical; independent re-derivation of 120 values across all 30 rows agrees to 1e-9. All 30 scenario results and their negative signs are retained.

Changing friction affects sizing, feasibility, cash and risk locks, therefore changes future transactions. This arithmetic neither replays the portfolio with reduced fees nor supplies gross strategy return under a truly fee-free trading environment. It does not imply a risk-qualified profit or establish actual cost, future return, independent OOS, or prospective paper evidence. Do not select or retune a strategy from this report; use it to identify necessary future independent tests and measure complete venue-specific costs if lawful. No paper days or capital credit.

Offline replay: `python scripts/strat01_fixed_fill_cost_frontier.py --root . --output /new/path/all_rows.json`. All 30 rows: [report](../../reports/strat01/2026-12-28-fixed-fill-cost-frontier/all_rows.json).
