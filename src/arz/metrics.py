"""Descriptive net metrics; insufficient samples return null, never fake precision."""
import math
import statistics


def complete_utc_returns(initial, curve, interval_s):
    """Historical midnight-to-midnight returns. Observation clocks need separate marks."""
    if not curve or any(point.get("observed_at") is not None for point in curve):
        return []
    expected = curve[0]["ts"]
    previous = initial if expected % 86400 == 0 else None
    returns = []
    for point in curve:
        if point["ts"] != expected:
            return []
        expected += interval_s
        if expected % 86400 == 0:
            if previous is not None:
                if previous <= 0:
                    return []
                returns.append(point["equity"] / previous - 1)
            previous = point["equity"]
    return returns


def max_drawdown(initial, values):
    peak = initial
    worst = 0.
    for value in values:
        peak = max(peak, value)
        if peak > 0:
            worst = max(worst, 1 - value / peak)
    return worst


def calendar_metrics(initial, curve, interval_s):
    complete = complete_utc_returns(initial, curve, interval_s)
    geometric = None
    if complete:
        geometric = math.prod(1 + r for r in complete) ** (1 / len(complete)) - 1
    sd = statistics.stdev(complete) if len(complete) > 1 else 0
    downside = math.sqrt(statistics.fmean(min(x, 0)**2 for x in complete)) if complete else 0
    sufficient = len(complete) >= 30
    sharpe = math.sqrt(365)*statistics.fmean(complete)/sd if sufficient and sd > 1e-12 else None
    sortino = math.sqrt(365)*statistics.fmean(complete)/downside if sufficient and downside > 1e-12 else None
    return {"complete_utc_days": len(complete), "complete_utc_daily_returns": complete,
            "geometric_daily_net_return": geometric, "sharpe": sharpe, "sortino": sortino}


def summarize(initial,portfolio,equity_curve,fills,closed_trades,events,interval_s):
    values=[initial]+[x["equity"] for x in equity_curve]
    # Follow the same pre-execution and close sequence as Risk.update.
    marks = (v for point in equity_curve
             for v in (point.get("reference_equity", point["equity"]), point["equity"]))
    dd = max_drawdown(initial, marks)
    pnls=[x["net_pnl"] for x in closed_trades]
    wins=[x for x in pnls if x>0];losses=[x for x in pnls if x<0]
    days={}
    for x in equity_curve:
        clock=x.get("observed_at")
        days[int((x["ts"]+interval_s-1 if clock is None else clock)//86400)]=x["equity"]
    daily=[];previous=initial
    for _,value in sorted(days.items()):
        if previous>0:daily.append(value/previous-1)
        previous=value
    final=values[-1]
    return {
        "initial_capital":initial,"ending_equity":final,"net_profit":final-initial,
        "net_return":final/initial-1,"max_drawdown":dd,
        "max_close_drawdown":max_drawdown(initial, values),
        **calendar_metrics(initial, equity_curve, interval_s),
        "closed_trades":len(pnls),"open_positions":int(portfolio.units>0),"fills":len(fills),
        "profit_factor":sum(wins)/(-sum(losses)) if losses else None,
        "win_rate":len(wins)/len(pnls) if pnls else None,
        "average_win":statistics.fmean(wins) if wins else None,
        "average_loss":statistics.fmean(losses) if losses else None,
        "average_win_loss_ratio":statistics.fmean(wins)/abs(statistics.fmean(losses)) if wins and losses else None,
        "daily_return_count":len(daily),
        "exposure":statistics.fmean(x["position_value"]/x["equity"] if x["equity"]>0 else 0 for x in equity_curve) if equity_curve else 0,
        "time_in_market":statistics.fmean(x["position_value"]>0 for x in equity_curve) if equity_curve else 0,
        "turnover":sum(f["notional"] for f in fills)/initial,
        "commission":portfolio.total_commission,"network_fees":portfolio.total_gas,"total_fees":portfolio.total_fees,
        "slippage_cost":sum(f["slippage_cost"] for f in fills),
        "failed_attempts":sum(e["event"]=="failed_attempt" for e in events),
        "rejected_orders":sum(e["event"]=="rejected" for e in events),
        "blocked_exit_attempts":sum(e["event"]=="rejected" and e.get("side")=="sell" for e in events),
        "failed_exit_attempts":sum(e["event"]=="failed_attempt" and e.get("side")=="sell" for e in events),
        "exit_fill_guaranteed":False,
        "sample_days":len(equity_curve)*interval_s/86400,
        "unrealized_pnl":final-portfolio.cash-portfolio.cost_basis,
        "realized_pnl":portfolio.realized_pnl,
        "daily_returns":daily,
        "warnings":["OHLCV execution model; gas/slippage assumed; no current depth, MEV, reorg or depeg model", "Sharpe/Sortino are descriptive annualized daily ratios, not independent significance tests", "Open positions marked at close; no fabricated terminal liquidation", "Current-pool selection entails survivorship/selection bias"],
    }
