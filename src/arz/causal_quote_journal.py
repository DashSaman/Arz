"""Append-only local diagnostic journal for actual-clock +60..90s Quoter reads.

Not a strategy engine, wallet, paper fill, independent attestation or financial
approval. One journal cohort, one strategy digest, repeated per-asset pairs.
Reports preserve local failures and never infer unknown costs as zero.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import re
import os
import stat
import time

from arz.follower_cost_evidence import MARKETS, USDC, BAR_SECONDS, FOLLOWER_MIN, FOLLOWER_MAX, MAX_SIGNAL_LAG, strict_loads

FIRST = "0" * 64
INTENT_KEYS = {"schema", "asset", "side", "bar_closed_unix", "strategy_sha256", "bar_source_sha256", "decision_source_sha256"}
SIGNAL_KEYS = INTENT_KEYS | {"intent_bytes_sha256", "first_seen_unix"}
QUOTE_KEYS = {"asset", "side", "kind", "chain_id", "pool", "token_in", "token_out", "fee_ppm", "amount_in_atomic",
              "amount_out_atomic", "block_number", "block_hash", "block_timestamp_unix", "observed_at_unix",
              "chain_read_at_unix", "header_read_at_unix", "chain_response_sha256","header_response_sha256",
              "quote_response_sha256", "quoter_estimated_gas_units", "l2_header_base_fee_wei", "sqrt_price_x96_after",
              "initialized_ticks_crossed", "canonical_blockhash_query_requested"}
QUOTER = "0x3d4e44eb1374240ce5f1b871ab261cd16335b76a"
BASE_RPC = "https://mainnet.base.org"
MAX_ENTRY = 4096
MAX_FILE = 16*1024*1024


def require(c, err):
    if not c:
        raise ValueError(err)


def fields(x, keys, label):
    require(type(x) is dict and set(x)==set(keys), label+": schema mismatch")


def integer(v, lo, hi, label):
    require(type(v) is int and lo<=v<=hi, label+": invalid integer")
    return v


def sha(v):
    require(type(v) is str and re.fullmatch(r"[0-9a-f]{64}",v) and v != FIRST,"Invalid nonzero SHA256")
    return v


def digest(raw): return hashlib.sha256(raw).hexdigest()

def encode(x): return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("utf-8")

def epoch(x): return integer(x,1,2**63-1,"Unix time")


def signal_check(s):
    fields(s,SIGNAL_KEYS,"Signal")
    require(s["schema"]=="ARZ_CAUSAL_QUOTE_INTENT_V1" and type(s["asset"]) is str and s["asset"] in MARKETS
            and s["side"] in ("BUY","SELL"), "Unknown signal market or side")
    for key in ("strategy_sha256","bar_source_sha256","decision_source_sha256","intent_bytes_sha256"):
        sha(s[key])
    bar,seen=epoch(s["bar_closed_unix"]),epoch(s["first_seen_unix"])
    require(bar % BAR_SECONDS == 0 and bar<=seen<=bar+MAX_SIGNAL_LAG,"Not a timely aligned completed candle")


def amount_for(s, book):
    return 20_000_000 if s["side"]=="BUY" else book["open_buy"]["quote"]["amount_out_atomic"]


def validate_quote(q,s,start,book):
    fields(q,QUOTE_KEYS,"Quote")
    token,pool=MARKETS[s["asset"]]; tin,tout=(USDC,token) if s["side"]=="BUY" else (token,USDC)
    require((q["asset"],q["side"],q["kind"],q["chain_id"],q["pool"],q["token_in"],q["token_out"],q["fee_ppm"])
            ==(s["asset"],s["side"],"QUOTER_SIMULATION_NOT_ORDER",8453,pool,tin,tout,500),"Quote chain/route/direction mismatch")
    require(q["canonical_blockhash_query_requested"] is True,"Need canonical hash-scoped read")
    require(integer(q["amount_in_atomic"],1,2**256-1,"Amount in")==amount_for(s,book),"Incorrect quote quantity")
    integer(q["amount_out_atomic"],1,10**12 if s["side"]=="SELL" else 2**256-1,"Amount out")
    block=integer(q["block_number"],1,2**63-1,"Block")
    require(type(q["block_hash"]) is str and re.fullmatch(r"0x[0-9a-f]{64}",q["block_hash"]) and q["block_hash"]!="0x"+FIRST,"Invalid block hash")
    chain_at,header_at,seen,block_at=map(epoch,(q["chain_read_at_unix"],q["header_read_at_unix"],q["observed_at_unix"],q["block_timestamp_unix"]))
    earliest=s["first_seen_unix"]+FOLLOWER_MIN; latest=s["first_seen_unix"]+FOLLOWER_MAX
    require(earliest<=start<=chain_at<=header_at<=seen<=latest and earliest<=block_at<=header_at,"Quote or block outside causal follower window")
    for key in ("chain_response_sha256","header_response_sha256","quote_response_sha256"):
        sha(q[key])
    integer(q["quoter_estimated_gas_units"],1,20_000_000,"Quoter gas")
    integer(q["l2_header_base_fee_wei"],1,10**14,"Header base fee")
    integer(q["sqrt_price_x96_after"],4295128739,1461446703485210103287273052203988822378723970341,"sqrtPriceX96")
    integer(q["initialized_ticks_crossed"],0,2**32-1,"Crossed ticks")
    if s["side"]=="SELL":
        buy=book["open_buy"]["quote"]
        require(block>buy["block_number"] and block_at>buy["block_timestamp_unix"] and q["block_hash"]!=buy["block_hash"], "SELL quote block not later than BUY")


class State:
    def __init__(self):
        self.books={a:{"pending":None,"attempt":None,"open_buy":None,"last_bar":0} for a in MARKETS}
        self.strategy=None; self.stop=False; self.pairs=[]; self.events=0; self.last_time=0; self.last_hash=FIRST

    def apply(self,e):
        fields(e,{"schema","seq","previous_sha256","event","at_unix","payload"},"Entry")
        require(e["schema"]=="ARZ_CAUSAL_QUOTE_JOURNAL_V1" and type(e["seq"]) is int and e["seq"]==self.events+1 and e["previous_sha256"]==self.last_hash,"Broken journal chain")
        at=epoch(e["at_unix"]); require(at>=self.last_time,"Journal time reversed"); p=e["payload"]; typ=e["event"]
        require(not self.stop,"No entries allowed after terminal failure")
        require(type(p) is dict and type(p.get("asset")) is str and p["asset"] in self.books,"Unknown asset")
        book=self.books[p["asset"]]
        # An interrupted in-flight attempt blocks all remaining market requests.
        in_flight=[a for a,b in self.books.items() if b["attempt"] is not None]
        if in_flight: require(typ in ("QUOTE","ABORT") and in_flight==[p["asset"]],"Unresolved attempt; no retry or other signal")
        if typ=="SIGNAL":
            signal_check(p); require(p["first_seen_unix"]==at,"Signal clock mismatch")
            require(self.strategy in (None,p["strategy_sha256"]),"Strategy changed; new reviewed cohort required")
            require(book["pending"] is None and p["bar_closed_unix"]>book["last_bar"],"Duplicate/older/pending signal")
            require((p["side"]=="BUY")== (book["open_buy"] is None),"Side inconsistent with quote-only shadow position")
            if p["side"]=="SELL":
                require(p["first_seen_unix"]>=book["open_buy"]["quote"]["observed_at_unix"],"SELL before BUY quote")
            self.strategy=p["strategy_sha256"];book["pending"]=p;book["last_bar"]=p["bar_closed_unix"]
        elif typ=="ATTEMPT":
            fields(p,{"asset","provider","authority_review_sha256","amount_in_atomic","signal_intent_sha256","request_budget"},"Attempt")
            s=book["pending"]; require(s is not None and book["attempt"] is None,"No unattempted signal")
            require(s["first_seen_unix"]+FOLLOWER_MIN<=at<=s["first_seen_unix"]+FOLLOWER_MAX,"Attempt outside follower window")
            sha(p["authority_review_sha256"]); require(p["provider"]==BASE_RPC and p["request_budget"]==3 and p["amount_in_atomic"]==amount_for(s,book) and p["signal_intent_sha256"]==s["intent_bytes_sha256"],"Invalid request budget, provider or quantity")
            book["attempt"]={"at":at,"payload":p}
        elif typ=="MISSED":
            fields(p,{"asset","signal_intent_sha256","reason"},"Missed")
            s=book["pending"]; require(s is not None and book["attempt"] is None and at>s["first_seen_unix"]+FOLLOWER_MAX and p["reason"]=="MISSED_WINDOW_NO_REQUEST" and p["signal_intent_sha256"]==s["intent_bytes_sha256"],"Invalid expiry record")
            self.stop=True
        elif typ=="ABORT":
            fields(p,{"asset","signal_intent_sha256","reason","calls_made"},"Abort")
            s=book["pending"]; require(s is not None and book["attempt"] is not None and p["signal_intent_sha256"]==s["intent_bytes_sha256"],"Abort without matching attempt")
            integer(p["calls_made"],0,3,"Calls made");require(p["reason"] in ("PROVIDER_REFUSED_OR_UNAVAILABLE","RESPONSE_OR_TIME_INVALID","TRANSPORT_OR_OTHER_FAILURE"),"Unknown abort reason")
            self.stop=True;book["attempt"]=None
        elif typ=="QUOTE":
            fields(p,{"asset","signal_intent_sha256","quote"},"Quote event")
            s=book["pending"]; require(s is not None and book["attempt"] is not None and p["signal_intent_sha256"]==s["intent_bytes_sha256"],"Quote without attempted matching signal")
            q=p["quote"];validate_quote(q,s,book["attempt"]["at"],book);require(at==q["observed_at_unix"],"Quote completion clock mismatch")
            if s["side"]=="BUY": book["open_buy"]={"signal":s,"quote":q}
            else:
                self.pairs.append({"asset":s["asset"],"buy_signal_intent_sha256":book["open_buy"]["signal"]["intent_bytes_sha256"],
                   "sell_signal_intent_sha256":s["intent_bytes_sha256"],"buy_quote_response_sha256":book["open_buy"]["quote"]["quote_response_sha256"],
                   "sell_quote_response_sha256":q["quote_response_sha256"],"buy_input_usdc_atomic":20_000_000,
                   "token_atomic_quoted_buy_and_sell":q["amount_in_atomic"],"sell_quoted_usdc_atomic":q["amount_out_atomic"],
                   "quoted_output_minus_input_usdc_atomic_before_additional_costs":q["amount_out_atomic"]-20_000_000,
                   "net_after_all_costs_usdc_atomic":None,"firm_quote_or_fill":False,"qualified_follower_pair":False})
                book["open_buy"]=None
            book["pending"]=None;book["attempt"]=None
        else: raise ValueError("Unknown event")
        self.events+=1;self.last_time=at;self.last_hash=digest(encode(e))

    def status(self):
        return {"classification":"LOCAL_UNAUTHENTICATED_CAUSAL_QUOTE_JOURNAL_NOT_EXECUTION_PROOF","events":self.events,
                "strategy_sha256":self.strategy,"last_entry_sha256":self.last_hash,"terminal_stop":self.stop,
                "unresolved_attempt_blocks_all_requests":any(b["attempt"] is not None for b in self.books.values()),
                "books":self.books,"quote_only_pairs":self.pairs,"qualifying_executed_pairs":0,
                "authenticated_signal_or_provider_time_verified":False,"complete_executable_costs_verified":False,
                "unknown_additional_costs":["actual_router_gas_and_size","L1","L2_priority_and_actual_usage","operator_fee","executable_ETH_USDC","approval","failed_attempts","postquote_slippage_MEV","operations"],
                "actual_own_wallet_costs_proven":False,"realized_pnl_usdc":None,"financial_decision":"NO-GO",
                "real_capital_authorized_usdc":0,"live_trading":"DISABLED"}


class Journal:
    """Append under a process lock. A partial write or altered entry fails closed."""
    def __init__(self,path:Path): self.path=path

    @contextmanager
    def locked(self,*,create=False):
        require(not self.path.is_symlink(),"Journal symlink refused")
        flags=os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK|(os.O_CREAT if create else 0)
        fd=os.open(self.path,flags,0o600)
        try:
            with os.fdopen(fd,"r+b",closefd=False) as f:
                fcntl.flock(fd,fcntl.LOCK_EX)
                info=os.fstat(fd); require(stat.S_ISREG(info.st_mode) and info.st_size<=MAX_FILE and info.st_nlink==1,"Journal must be bounded regular unlinked-copy-safe file")
                state=State(); total=0
                while True:
                    line=f.readline(MAX_ENTRY+1)
                    if not line: break
                    total+=len(line); require(len(line)<=MAX_ENTRY and total<=MAX_FILE and line.endswith(b"\n"),"Oversized/truncated journal")
                    e=strict_loads(line.decode("utf-8")); require(encode(e)==line,"Noncanonical or modified serialization")
                    state.apply(e)
                yield state,f
        finally: os.close(fd)

    def append(self,state,f,typ,payload,at):
        e={"schema":"ARZ_CAUSAL_QUOTE_JOURNAL_V1","seq":state.events+1,"previous_sha256":state.last_hash,"event":typ,"at_unix":at,"payload":payload}
        raw=encode(e);require(len(raw)<=MAX_ENTRY and f.tell()+len(raw)<=MAX_FILE,"Journal capacity reached")
        state.apply(e); f.seek(0,os.SEEK_END); f.write(raw);f.flush();os.fsync(f.fileno())

    def record(self,raw,clock=time.time):
        require(len(raw)<=MAX_ENTRY,"Oversized signal intent")
        s=strict_loads(raw.decode("utf-8"));fields(s,INTENT_KEYS,"Intent")
        with self.locked(create=True) as (state,f):
            at=int(clock());s={**s,"intent_bytes_sha256":digest(raw),"first_seen_unix":at}
            self.append(state,f,"SIGNAL",s,at);return state.status()

    def snapshot(self):
        with self.locked() as (state,_): return state.status()

    def capture(self,asset,authority_hash,reader,clock=time.time):
        """Reader is a dependency-injected three-call read-only Quoter adapter."""
        sha(authority_hash);require(asset in MARKETS,"Wrong asset")
        with self.locked() as (state,f):
            book=state.books[asset];s=book["pending"]
            require(not state.stop and not any(b["attempt"] is not None for b in state.books.values()) and s is not None,"Terminal, unresolved or no signal; no request")
            at=int(clock()); intent=s["intent_bytes_sha256"]
            require(at>=s["first_seen_unix"]+FOLLOWER_MIN,"Too early: no request")
            if at>s["first_seen_unix"]+FOLLOWER_MAX:
                self.append(state,f,"MISSED",{"asset":asset,"signal_intent_sha256":intent,"reason":"MISSED_WINDOW_NO_REQUEST"},at);return state.status()
            amount=amount_for(s,book);self.append(state,f,"ATTEMPT",{"asset":asset,"provider":BASE_RPC,"authority_review_sha256":authority_hash,"amount_in_atomic":amount,"signal_intent_sha256":intent,"request_budget":3},at)
            try:
                q=reader.capture(asset,s["side"],amount,s["first_seen_unix"],clock)
                validate_quote(q,s,at,book)
                require(reader.calls==3 and q["observed_at_unix"]<=int(clock()),"Reader call count or future observation invalid")
            except Exception as exc:
                # No provider details/PII or response bodies in logs. No retry.
                reason="RESPONSE_OR_TIME_INVALID" if isinstance(exc,(ValueError,TypeError,KeyError)) else "PROVIDER_REFUSED_OR_UNAVAILABLE" if isinstance(exc,RuntimeError) else "TRANSPORT_OR_OTHER_FAILURE"
                calls=min(3,max(0,int(getattr(reader,"calls",0))))
                self.append(state,f,"ABORT",{"asset":asset,"signal_intent_sha256":intent,"reason":reason,"calls_made":calls},max(at,int(clock())));return state.status()
            self.append(state,f,"QUOTE",{"asset":asset,"signal_intent_sha256":intent,"quote":q},q["observed_at_unix"]);return state.status()
