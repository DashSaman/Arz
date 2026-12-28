"""Independent synthetic trace review. No historical prices or funding."""
import math
import unittest

from scripts import strat01_cost_aware_improvement as h


class IndependentTraceReview(unittest.TestCase):
    first = h.legacy.midnight("2021-01-01")

    def path(self, days=42):
        bars = {a: {} for a in h.ASSETS}
        end = self.first + days*h.DAY
        prices = {"WETH": 100., "cbBTC": 200.}
        for t in range(self.first-h.WARMUP*h.STEP, end, h.STEP):
            day = (t-self.first)//h.DAY
            weth_drift = 0.004 if day < 5 or 20 <= day < 30 else -0.003
            btc_drift = 0.000 if day < 4 else (0.004 if day < 15 or day >= 31 else -0.003)
            for a, drift in (("WETH",weth_drift), ("cbBTC",btc_drift)):
                o = prices[a]
                c = o*(1+drift)
                bars[a][t] = h.legacy.Bar(t,o,max(o,c),min(o,c),c)
                prices[a] = c
        return bars, end

    def execute(self, bars,end,strategy,cost):
        return h.replay(bars,self.first,end,strategy,cost,reps=100,ledger=True)

    def test_independent_ledger_reconstructs_cash_and_every_day_on_all_12_cases(self):
        bars,end = self.path()
        realized_seen = 0
        for strategy in h.STRATEGIES:
            for name,(relative,fixed) in h.COSTS.items():
                with self.subTest(strategy=strategy,cost=name):
                    cost=h.legacy.Cost(relative,fixed)
                    r=self.execute(bars,end,strategy,cost)
                    ledger=r["fill_ledger"]
                    self.assertEqual(len({x["ts"] for x in ledger}),len(ledger))
                    fills={x["ts"]:x for x in ledger}
                    cash,quantity,basis,holding=100.,0.,0.,None
                    marks=[cash];paid=0.;turnover=0.;pnl=0.;closed=0
                    for t in range(self.first,end,h.STEP):
                        f=fills.get(t)
                        if f:
                            self.assertEqual(f["ts"]-f["signal_ts"],14400)
                            self.assertGreaterEqual(f["signal_ts"],self.first)
                            paid+=f["fee"]
                            if f["side"]=="BUY":
                                self.assertIsNone(holding)
                                nominal=f["debit"]-f["fee"]
                                self.assertAlmostEqual(f["fee"],nominal*relative+fixed)
                                self.assertGreaterEqual(nominal,5.-1e-10)
                                self.assertLessEqual(f["debit"],min(20.,cash*.20,cash-10.)+1e-9)
                                cash-=f["debit"]
                                self.assertGreaterEqual(cash,10.-1e-9)
                                holding=f["asset"];basis=f["debit"]
                                quantity=nominal/bars[holding][t].open
                                turnover+=nominal
                            else:
                                self.assertEqual(f["asset"],holding)
                                gross=quantity*bars[holding][t].open
                                self.assertAlmostEqual(f["gross"],gross)
                                fee=fixed+relative*gross
                                self.assertAlmostEqual(f["fee"],fee)
                                cash+=gross-fee
                                self.assertAlmostEqual(f["cycle_pnl"],gross-fee-basis)
                                pnl+=gross-fee-basis;closed+=1;turnover+=gross
                                holding=None;quantity=0.;basis=0.
                        if (t+h.STEP)%h.DAY==0:
                            gross=quantity*bars[holding][t].close if holding else 0.
                            marks.append(cash+max(0.,gross*(1-relative)-fixed) if holding else cash)
                    realized_seen+=closed
                    self.assertEqual(closed,r["closed_position_cycles"])
                    self.assertEqual(holding,r["ending_open_asset"])
                    self.assertAlmostEqual(cash,r["ending_cash_usd"])
                    self.assertAlmostEqual(paid,r["modeled_paid_costs_usd"])
                    self.assertAlmostEqual(turnover,r["gross_executed_notional_turnover_usd"])
                    self.assertAlmostEqual(pnl,r["closed_cycle_net_usd"])
                    for mark,original in zip(marks,r["daily_marks"],strict=True):
                        self.assertAlmostEqual(mark,original,places=10)
                    n=len(marks)-1
                    self.assertAlmostEqual(sum(math.log(b/a) for a,b in zip(marks,marks[1:])),math.log(marks[-1]/100.))
                    self.assertAlmostEqual((1+r["geometric_daily_net_return"])**n,marks[-1]/100.)
        self.assertGreater(realized_seen,12)

    def test_future_close_single_boundary_cannot_change_existing_fill(self):
        for strategy in h.STRATEGIES:
            for name,(relative,fixed) in h.COSTS.items():
                with self.subTest(strategy=strategy,cost=name):
                    bars,end=self.path()
                    cost=h.legacy.Cost(relative,fixed)
                    r=self.execute(bars,end,strategy,cost)
                    cutoff=self.first+3*h.DAY
                    before=[x for x in r["fill_ledger"] if x["ts"]<=cutoff]
                    for a in h.ASSETS:
                        old=bars[a][cutoff]
                        bars[a][cutoff]=h.legacy.Bar(cutoff,old.open,old.open,.01,.01)
                        for t in range(cutoff+h.STEP,end,h.STEP):
                            bars[a][t]=h.legacy.Bar(t,.01,.01,.01,.01)
                    changed=self.execute(bars,end,strategy,cost)
                    self.assertEqual(before,[x for x in changed["fill_ledger"] if x["ts"]<=cutoff])
                    self.assertEqual(r["daily_marks"][:4],changed["daily_marks"][:4])

    def test_soft_stop_new_gap_and_terminal_instruction_are_causal(self):
        for strategy in h.STRATEGIES:
            with self.subTest(strategy=strategy):
                bars,end=self.path(days=2)
                cost=h.legacy.Cost(.0015,.01)
                r=self.execute(bars,end,strategy,cost)
                first_fill=r["fill_ledger"][0]
                self.assertEqual(first_fill["side"],"BUY")
                asset=first_fill["asset"]
                gap=first_fill["ts"]+h.STEP
                bars[asset][gap]=h.legacy.Bar(gap,.01,.01,.01,.01)
                g=self.execute(bars,end,strategy,cost)
                self.assertTrue(g["soft_stop_triggered"])
                self.assertEqual(g["soft_stop_boundary_utc"],h.legacy.utc(gap))
                sales=[f for f in g["fill_ledger"] if f["side"]=="SELL"]
                self.assertEqual(sales[0]["signal_ts"],gap)
                self.assertEqual(sales[0]["ts"],gap+h.STEP)
                self.assertFalse(any(f["side"]=="BUY" and f["ts"]>gap for f in g["fill_ledger"]))
                # Terminal bar: open gap creates a pending, never fictitious sale.
                bars,end=self.path(days=2)
                last=end-h.STEP
                bars[asset][last]=h.legacy.Bar(last,.01,.01,.01,.01)
                s=self.execute(bars,end,strategy,cost)
                self.assertTrue(s["soft_stop_triggered"])
                self.assertEqual(s["unfilled_terminal_instruction"],"SELL")
                self.assertEqual(s["sell_count"],0)
                self.assertEqual(s["ending_open_asset"],asset)

if __name__=="__main__":
    unittest.main()
