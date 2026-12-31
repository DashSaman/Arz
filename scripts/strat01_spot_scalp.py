"""Offline decision kernel and receipt replay for the virtual four-hour challenge."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from decimal import Decimal as D, ROUND_CEILING, localcontext
import hashlib
import json
from pathlib import Path
import re

from scripts import strat01_binance_holdout as h
from scripts.strat01_four_hour_spot import pinned, write, ROOT

PLAN = h.PLAN.with_name("2026-12-31-spot-scalp.json")
PLAN_SHA = "784c8b850914af467e040c1efee6cd914bbbf014bb645dc6c4379aa92cfdf019"
STABLE = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "USDD", "USDE", "USD1", "BFUSD",
          "USDS", "BUSD", "EUR", "EURI", "AEUR", "XUSD", "USDF", "U", "RLUSD", "PYUSD"}


@dataclass(frozen=True)
class Book:
    bid: D
    ask: D
    bid_qty: D
    ask_qty: D

    @property
    def mid(self):
        return (self.bid+self.ask)/2

    def liquid(self):
        return ((self.ask-self.bid) <= self.mid*D(".002")
                and min(self.bid*self.bid_qty,self.ask*self.ask_qty) >= 50)


def book(row):
    x = Book(*(D(row[k]) for k in ("bidPrice","askPrice","bidQty","askQty")))
    h.require(all(v.is_finite() and v>0 for v in vars(x).values()) and x.bid < x.ask,
              "Missing, locked or crossed quote")
    return x


def quotes(rows, names):
    h.require(len(rows) == len(names) and set(x["symbol"] for x in rows) == set(names),
              "Missing or duplicate quote")
    return {x["symbol"]:book(x) for x in rows}


def candidates(tickers):
    seen = set()
    ranked = {}
    for x in tickers:
        s = x["symbol"]
        if not re.fullmatch(r"[A-Z0-9]{2,18}USDT",s):
            continue
        h.require(s not in seen, "Duplicate ticker")
        seen.add(s)
        if (s[:-4] in STABLE or s[:-4].endswith(("UP","DOWN","BULL","BEAR","3L","3S"))
                or x["closeTime"]-x["openTime"] < 23*3600000 or x["count"] < 5000
                or D(x["quoteVolume"]) < 5000000 or D(x["lowPrice"]) <= 0):
            continue
        try:
            q = book(x)
        except ValueError:
            continue
        ratio = D(x["highPrice"])/D(x["lowPrice"])
        if ratio >= D("1.02") and q.liquid():
            ranked[s] = ratio
    return sorted(ranked,key=lambda s:(-ranked[s],s))


def shortlist(tickers, info):
    ordered = candidates(tickers)
    by_name = {s["symbol"]:s for s in info["symbols"]}
    rules = {}
    for name in ordered:
        if name not in by_name:
            continue
        try:
            rule = h.rules_from({"symbols":[by_name[name]]}, (name,))[name]
        except (ValueError, KeyError):
            continue
        if rule.notional <= 9:
            rules[name] = rule
        if len(rules) == 8:
            break
    h.require(len(rules)>=2, "Insufficient eligible pairs")
    return rules


def choose(history):
    if len(history)<4:
        return None
    ranked = {}
    for s,q in sorted(history[-1].items()):
        ratio = q.mid/history[-4][s].mid
        if q.liquid() and ratio >= D("1.003") and q.mid>history[-2][s].mid:
            ranked[s] = ratio
    return max(ranked, key=ranked.get) if ranked else None


@dataclass
class Virtual:
    factor: int
    cash: D = D(10)
    held: str | None = None
    units: D = D(0)
    debit: D = D(0)
    entered: int = -1
    pending: str | None = None
    halted: bool = False
    peak: D = D(10)
    dd: D = D(0)
    events: list = field(default_factory=list)
    pnls: list = field(default_factory=list)
    equity: list = field(default_factory=list)

    def __post_init__(self):
        h.require(type(self.factor) is int and self.factor in (1,2), "Invalid cost case")

    def execute(self, q, rule, side):
        fee, slip = D(self.factor)/1000, D(self.factor)/2000
        if side == "buy":
            price = q.ask * (1+slip)
            units = h.affordable(rule,price,min(self.cash*D(".9"),D(20)),fee)
            valid = q.liquid() and units <= q.ask_qty and units*price >= 6
        else:
            price = q.bid * (1-slip)
            units = self.units
            valid = units <= q.bid_qty
        gross = units*price
        valid = valid and h.valid_lot(rule,units,price) and gross<=25
        charge = h.commission(rule,gross,fee)
        return units,gross,charge,valid

    def step(self, history, rules, passive=None):
        i = len(history)-1
        h.require(i == len(self.equity) and 0 <= i <= 240, "Duplicate or skipped observation")
        latest = history[-1]
        if self.pending:
            asset = self.pending
            side = "sell" if self.held else "buy"
            h.require(asset == (self.held or asset) and (side == "sell" or not self.halted), "Illegal transition")
            units,gross,fee,valid = self.execute(latest[asset], rules[asset],side)
            self.events.append({"step":i,"side":side,"symbol":asset,"filled":valid,
                                "units":str(units),"gross":str(gross),"fee_if_filled":str(fee)})
            self.pending = None
            if valid and side == "buy":
                self.entered, self.held, self.units = i, asset, units
                self.debit = gross+fee
                self.cash -= self.debit
            elif valid:
                self.pnls.append(gross-fee-self.debit)
                self.cash += gross-fee
                self.units, self.held = D(0), None
            elif side == "sell":
                self.pending = asset

        value = self.cash
        if self.held:
            _,gross,fee,_ = self.execute(latest[self.held],rules[self.held],"sell")
            net = gross-fee
            value += net
            if i>=239 or (not passive and (i-self.entered>=7 or net >= self.debit*D("1.012")
                                          or net <= self.debit*D(".993"))):
                self.pending = self.held
        self.equity.append(value)
        self.peak = max(self.peak,value)
        self.dd = max(self.dd,1-value/self.peak)
        if not passive and (value<=D("9.7") or self.dd>=D(".08")):
            self.halted = True
            self.pending = self.held
        if not self.held and not self.halted and i<=230:
            self.pending = (passive if i==0 else None) if passive else choose(history)
        h.require(self.cash>=0 and self.units>=0 and
                  abs(self.cash+(self.debit if self.held else 0)-10-sum(self.pnls))<D("1e-18"),
                  "Virtual cash mismatch")
        return {"step":i,"cash":str(self.cash),"net_mark":str(value),"held":self.held,
                "units":str(self.units),"pending":self.pending,"stopped":self.halted,
                "closed":len(self.pnls)}

    def summary(self):
        return {"factor":self.factor,"end_if_flat":str(self.cash) if not self.held else None,
                "equity":[str(v) for v in self.equity],"open_symbol":self.held,
                "pnl":[str(p) for p in self.pnls],"events":self.events,
                "stopped":self.halted,"drawdown":str(self.dd)}


def hindsight(history):
    """Frictionless full-wealth rotation at recorded mids, with upward rounding."""
    with localcontext() as ctx:
        ctx.prec = 48
        ctx.rounding = ROUND_CEILING
        cash = D(10)
        for previous,current in zip(history,history[1:]):
            cash *= max(D(1),max(q.mid/previous[s].mid for s,q in current.items()))
        return cash
