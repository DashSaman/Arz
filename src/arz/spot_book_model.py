"""Venue-neutral offline spot order-book arithmetic, never an execution engine.

All book walks use Fraction arithmetic. Immediate liquidity removal assumes
hypothetical taker fills at displayed depth, not maker execution or guarantees.
The caller supplies observed market constraints; fee/rounding scenarios remain
explicit hypotheses and never represent actual account debits.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import re

MAX_LEVELS = 100
MAX_RESEARCH_BUDGET = Fraction(100)  # quote units; not USD or capital approval


class ModelError(ValueError):
    pass


def require(c, label):
    if not c:
        raise ModelError(label)


def number(x):
    require(type(x) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,23})(?:\.[0-9]{1,18})?",x),"INVALID_DECIMAL_STRING")
    return Fraction(x)


def aligned(x,step): return step>0 and (x/step).denominator==1

def floorq(x,step): return (x//step)*step

def ceilq(x,step): return -((-x)//step)*step


def exact(x):
    """Fractions authoritative; decimal display rounded to 18 places only."""
    with localcontext() as ctx:
        ctx.prec=120
        d=Decimal(x.numerator)/Decimal(x.denominator)
        return {"fraction":str(x),"decimal_display":format(d,".18f")}


@dataclass(frozen=True)
class Rules:
    symbol: str
    base_asset: str
    quote_asset: str
    minimum_price: Fraction
    maximum_price: Fraction
    tick: Fraction
    minimum_qty: Fraction
    maximum_qty: Fraction
    qty_step: Fraction
    min_notional: Fraction
    max_notional: Fraction
    min_buy_price: Fraction
    base_quantum: Fraction
    quote_quantum: Fraction
    market_reference_up_rate: Fraction|None
    market_reference_down_rate: Fraction|None
    market_time_gate_present: bool

    def __post_init__(self):
        require(type(self.symbol) is str and type(self.base_asset) is str and type(self.quote_asset) is str
                and self.symbol and self.base_asset and self.quote_asset and self.base_asset!=self.quote_asset,"INVALID_SPOT_IDENTITY")
        vals=(self.minimum_price,self.maximum_price,self.tick,self.minimum_qty,self.maximum_qty,self.qty_step,
              self.min_notional,self.max_notional,self.min_buy_price,self.base_quantum,self.quote_quantum)
        require(all(type(v) is Fraction and v>0 for v in vals),"UNSUPPORTED_ZERO_OR_INVALID_MARKET_RULE")
        require(self.minimum_price<=self.maximum_price and self.minimum_qty<=self.maximum_qty and self.min_notional<=self.max_notional,"INCONSISTENT_MARKET_RULES")
        require(aligned(self.minimum_price,self.tick) and aligned(self.maximum_price,self.tick)
                and aligned(self.minimum_qty,self.qty_step) and aligned(self.maximum_qty,self.qty_step)
                and aligned(self.qty_step,self.base_quantum),"UNALIGNED_MARKET_RULES")
        require(type(self.market_time_gate_present) is bool,"INVALID_MARKET_TIME_GATE")
        for r in (self.market_reference_up_rate,self.market_reference_down_rate):
            require(r is None or type(r) is Fraction and 0<=r<=1,"INVALID_MARKET_REFERENCE_BAND")


@dataclass(frozen=True)
class Book:
    rules: Rules
    bids: tuple[tuple[Fraction,Fraction],...]
    asks: tuple[tuple[Fraction,Fraction],...]

    def __post_init__(self):
        require(type(self.rules) is Rules,"INVALID_BOOK_RULES")
        for side,descending in ((self.bids,True),(self.asks,False)):
            require(type(side) is tuple and 0<len(side)<=MAX_LEVELS,"INVALID_OR_EMPTY_DEPTH")
            previous=None
            for level in side:
                require(type(level) is tuple and len(level)==2,"INVALID_BOOK_LEVEL")
                p,q=level
                require(type(p) is Fraction and type(q) is Fraction and self.rules.minimum_price<=p<=self.rules.maximum_price
                        and aligned(p,self.rules.tick) and q>0 and aligned(q,self.rules.qty_step),"INVALID_BOOK_LEVEL")
                require(previous is None or (p<previous if descending else p>previous),"UNSORTED_OR_DUPLICATE_DEPTH")
                previous=p
        require(self.bids[0][0]<self.asks[0][0],"CROSSED_OR_LOCKED_BOOK")

    @property
    def mid(self): return (self.bids[0][0]+self.asks[0][0])/2

    def spread(self):
        return {"best_bid":exact(self.bids[0][0]),"best_ask":exact(self.asks[0][0]),"mid":exact(self.mid),
                "absolute_spread_quote_per_base":exact(self.asks[0][0]-self.bids[0][0]),
                "relative_spread_bps":exact((self.asks[0][0]-self.bids[0][0])/self.mid*10_000),
                "bid_level_count":len(self.bids),"ask_level_count":len(self.asks)}


def make_book(rules,bids,asks):
    def levels(raw,descending):
        require(type(raw) is list and 0<len(raw)<=MAX_LEVELS,"INVALID_OR_EMPTY_DEPTH")
        parsed=[];seen=set()
        for level in raw:
            require(type(level) is list and len(level)==2,"INVALID_BOOK_LEVEL")
            p,q=map(number,level)
            require(rules.minimum_price<=p<=rules.maximum_price and aligned(p,rules.tick),"OFF_TICK_OR_INVALID_BOOK_PRICE")
            require(q>0 and aligned(q,rules.qty_step),"ZERO_OR_OFF_LOT_BOOK_QUANTITY")
            require(p not in seen,"DUPLICATE_BOOK_PRICE")
            seen.add(p);parsed.append((p,q))
        return tuple(sorted(parsed,key=lambda x:x[0],reverse=descending))
    b,a=levels(bids,True),levels(asks,False)
    require(b[0][0]<a[0][0],"CROSSED_OR_LOCKED_BOOK")
    return Book(rules,b,a)


def walk(levels,quantity):
    require(type(quantity) is Fraction and quantity>0,"INVALID_WALK_QUANTITY")
    remainder=quantity;gross=Fraction(0);used=[]
    for p,q in levels:
        use=min(q,remainder);gross+=p*use;used.append((p,use));remainder-=use
        if remainder==0:return gross,used
    raise ModelError("INSUFFICIENT_DISPLAYED_DEPTH")


def rule_check(book,quantity,gross,side,used):
    r=book.rules
    require(r.minimum_qty<=quantity<=r.maximum_qty and aligned(quantity,r.qty_step),"ORDER_QUANTITY_FILTER_FAIL")
    require(r.min_notional<=gross<=r.max_notional,"ORDER_NOTIONAL_FILTER_FAIL")
    if side=="BUY": require(all(p>=r.min_buy_price for p,_ in used),"MIN_BUY_PRICE_FILTER_FAIL")
    # MARKET_TRADING reference/latest-price and OPEN_QUOTE rules require
    # independent venue engine context not inferable from a book snapshot.
    # This is intentionally only a subset of basic rule compatibility.


def _shortfall(book,side,quantity,gross,used):
    top=book.asks[0][0] if side=="BUY" else book.bids[0][0]
    if side=="BUY": total=gross-book.mid*quantity;spread=(top-book.mid)*quantity;impact=gross-top*quantity
    else: total=book.mid*quantity-gross;spread=(book.mid-top)*quantity;impact=top*quantity-gross
    require(total>=0 and spread>=0 and impact>=0 and total==spread+impact,"BOOK_COST_ARITHMETIC_INCONSISTENT")
    return {"gross_quote_before_commission":exact(gross),"filled_base_quantity_assumed":exact(quantity),"vwap_quote_per_base":exact(gross/quantity),
            "worst_consumed_price":exact(used[-1][0]),"depth_levels_consumed":len(used),"spread_cost_vs_snapshot_mid":exact(spread),
            "depth_impact_beyond_best_quote":exact(impact),"total_book_shortfall_vs_mid":exact(total)}


def _buy_budget(book,budget,rate,buy_fee_asset):
    r=book.rules;step=r.qty_step;all_lots=sum((q//step for _,q in book.asks));upper=min(all_lots,r.maximum_qty//step)
    require(upper>0,"NO_AFFORDABLE_DISPLAYED_LOT")
    def cost(g):
        # Hypothetical total-per-leg rounding to supplied quote quantum; actual
        # fill/fee precision and per-fill rounding may differ at the venue.
        return ceilq(g,r.quote_quantum)+(ceilq(g*rate,r.quote_quantum) if buy_fee_asset=="QUOTE" else Fraction(0))
    l,h=0,upper
    while l<h:
        mid=(l+h+1)//2;g,_=walk(book.asks,step*mid)
        if g<=r.max_notional and cost(g)<=budget:l=mid
        else:h=mid-1
    require(l>0,"BUDGET_CANNOT_BUY_MINIMUM_LOT")
    qty=l*step;gross,used=walk(book.asks,qty);rule_check(book,qty,gross,"BUY",used)
    # Never present a depth-/max-quantity-capped fragment as the target budget.
    # If the next known/minimum possible ask lot remains affordable but order
    # rules or displayed depth prevent it, reject the target budget diagnostic.
    if l<all_lots:
        nxt,_=walk(book.asks,(l+1)*step)
    else:
        nxt=gross+book.asks[-1][0]*step
    if cost(nxt)<=budget: raise ModelError("DEPTH_OR_MAX_ORDER_RULE_PREVENTS_TARGET_BUDGET")
    base_fee=ceilq(qty*rate,r.base_quantum) if buy_fee_asset=="BASE" else Fraction(0)
    quote_fee=ceilq(gross*rate,r.quote_quantum) if buy_fee_asset=="QUOTE" else Fraction(0)
    require(qty>base_fee,"BUY_COMMISSION_EXHAUSTS_QUANTITY")
    return qty,gross,used,base_fee,quote_fee,cost(gross)


def paired_taker(book_buy,book_sell,budget,rate_buy,rate_sell,buy_fee_asset,sell_fee_asset="QUOTE"):
    """Hypothetical paired taker model; no real venue quote, order, fill or net proof."""
    require(type(book_buy) is Book and type(book_sell) is Book,"INVALID_SPOT_BOOK_INPUT")
    rb,rs=book_buy.rules,book_sell.rules
    require((rb.symbol,rb.base_asset,rb.quote_asset)==(rs.symbol,rs.base_asset,rs.quote_asset),"PAIR_IDENTITY_MISMATCH")
    require(type(budget) is Fraction and 0<budget<=MAX_RESEARCH_BUDGET and aligned(budget,rb.quote_quantum),"INVALID_OR_UNALIGNED_RESEARCH_BUDGET")
    require(all(type(x) is Fraction and 0<=x<=Fraction(1,10) for x in (rate_buy,rate_sell)),"UNBOUNDED_HYPOTHETICAL_FEE")
    require(buy_fee_asset in ("BASE","QUOTE") and sell_fee_asset in ("BASE","QUOTE"),"UNKNOWN_HYPOTHETICAL_FEE_ASSET")
    qty,gross,used,bfee,qfee,debit=_buy_budget(book_buy,budget,rate_buy,buy_fee_asset)
    shadow=qty-bfee
    # A base-denominated sell fee must come from the remaining inventory.
    # First round the available balance down to the sell precision. Since a
    # lot is a multiple of that quantum, ceil(fee) then still fits exactly.
    base_rate=rate_sell if sell_fee_asset=="BASE" else Fraction(0)
    sqty=floorq(floorq(shadow,rs.base_quantum)/(1+base_rate),rs.qty_step)
    sell_base_fee=ceilq(sqty*base_rate,rs.base_quantum)
    dust=shadow-sqty-sell_base_fee
    require(dust>=0,"INSUFFICIENT_BASE_FOR_SELL_FEE")
    require(sqty>0,"SELL_DUST_BELOW_LOT")
    sg,sused=walk(book_sell.bids,sqty);rule_check(book_sell,sqty,sg,"SELL",sused)
    sf=ceilq(sg*rate_sell,rs.quote_quantum) if sell_fee_asset=="QUOTE" else Fraction(0)
    scredit=floorq(sg,rs.quote_quantum)-sf
    require(scredit>=0,"SELL_FEE_EXCEEDS_PROCEEDS")
    final_cash=budget-debit+scredit;conditional_delta=final_cash-budget
    return {"classification":"HYPOTHETICAL_TAKER_BOOK_WALK_NOT_FILL_OR_VERIFIED_COST", "buy_fee_asset_assumption":buy_fee_asset,
            "sell_fee_asset_assumption":sell_fee_asset,"rate_buy_fraction":str(rate_buy),"rate_sell_fraction":str(rate_sell),
            "rounding_assumption":"Per-leg gross quote rounded up BUY/down SELL and scenario commissions rounded up to supplied quanta; actual fee asset/rounding unknown.",
            "budget_quote":exact(budget),"buy":{**_shortfall(book_buy,"BUY",qty,gross,used),
                "modeled_gross_quote_debit_before_commission":exact(ceilq(gross,rb.quote_quantum)),
                "modeled_quote_commission":exact(qfee),"modeled_base_commission":exact(bfee),"modeled_total_quote_debit":exact(debit),
                "quoted_shadow_base_after_assumed_buy_fee":exact(shadow)},
            "sell":{**_shortfall(book_sell,"SELL",sqty,sg,sused),"modeled_gross_quote_credit_before_commission":exact(floorq(sg,rs.quote_quantum)),
                "modeled_base_commission":exact(sell_base_fee),"modeled_quote_commission":exact(sf),"modeled_quote_credit_after_commission":exact(scredit)},
            "unspent_quote_after_buy":exact(budget-debit),"remaining_base_dust_unvalued":exact(dust),"hypothetical_quote_cash_after_pair":exact(final_cash),
            "hypothetical_quote_cash_delta_after_modeled_commissions_not_all_costs":exact(conditional_delta),
            "basic_price_lot_notional_filters_compatible":True,"full_market_order_rules_verified":False,
            "spread_and_depth_embedded_in_gross_not_readded":True,"actual_commission":None,"net_after_all_costs":None,"fill_verified":False}
