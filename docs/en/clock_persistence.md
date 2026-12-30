# Cost sensitivity across periods, 2026-12-30 UTC

Offline exploratory comparison on main 39ff216, code 5e2651e. From the 185 annual rows,
44 clock cases have verified paired runs. These are dependent historical Base simulations
starting separately at $100. Other families are outside this comparison. The periods were
already inspected. No new holdout, parameter search or prospective credit. Toobit costs remain unknown.

Match market, minutes, variant and exact dates. Require the same source within each
window across modeled costs (relative rate plus fixed USD per leg) of 0.0015 + $0.01,
0.003 + $0.02 and 0.003 + $0.05. Strictly positive in all three occurred in 24/44 in 2025,
0/44 in January–March 2026, 8/44 in April–May and 0/18 in October 1–26.
July–September had zero comparable cases. June is outside these windows. Null means
unavailable. Never chain these accounts. In Q1 three gained at ordinary cost, while
both higher costs gave 37 losses and seven flat accounts each.

Only cbBTC 360m ATR_vol_bar_clock retained positive 2025 closed PnL after subtracting
its three largest winners in each case (arithmetic sensitivity, fixed trades). Four closes,
no losses, undefined finite PF. Stress net +$3.01216, residual +$0.18510. Q1 stress
net −$1.46456 and April–May −$2.04423. Twice the Q1 mean trade PnL and
100 × ((1 + geometric_daily_pct / 100)^90 − 1) agree within $0.000001.
Keep NO-GO and live disabled. Require new independent evidence before promotion.

Linux commands exited 0. Full discovery on the code commit ran 2,249 tests, four skipped.
Input SHA256 85d79d0396ba01f47726598defcbc893d6101c63992a8e4187836aba96e501a7.
Output SHA256 fde607d6bef8ca7880a303ec28d158eaa0163f8f46c59a3dcbe4811bf75c085a.

```sh
export PYTHONPATH=src:.
python3 scripts/verify_research_control.py
python3 -m unittest tests.test_strat01_all_annual
python3 scripts/strat01_all_annual.py reports/strat01/2026-10-31-all-strategies --clock-persistence > /tmp/arz-clock-v1.json
python3 -m unittest discover -s tests -q
```
