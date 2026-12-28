#!/usr/bin/env python3
"""Manual signal journaling + bounded read-only delayed Quoter diagnostics.

No background service or scheduler. CLI never writes a transaction; capture
requires explicit separate provider authority review. No retry or endpoint
rotation. Run only on an approved host with independently lawful RPC access.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import time

from arz.causal_quote_journal import (BASE_RPC, QUOTER, Journal, MARKETS, USDC, digest, fields, require, integer, sha)
from arz.follower_cost_evidence import FOLLOWER_MIN, FOLLOWER_MAX, strict_loads
from scripts.strat01_base_identity_forward import Probe


def hexint(x):
    require(type(x) is str and re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})",x),"Noncanonical RPC quantity")
    return int(x,16)


def calldata(asset,side,amount):
    require(asset in MARKETS and side in ("BUY","SELL"),"Unknown route")
    integer(amount,1,2**256-1,"Amount in")
    if side=="BUY": require(amount==20_000_000,"Exact 20 USDC BUY required")
    token=MARKETS[asset][0];tin,tout=(USDC,token) if side=="BUY" else (token,USDC)
    # QuoterV2 quoteExactInputSingle((address,address,uint256,uint24,uint160))
    return "0xc6a5026a"+"".join(f"{v:064x}" for v in (int(tin,16),int(tout,16),amount,500,0))


def authority_review(raw):
    d=strict_loads(raw.decode("utf-8"))
    fields(d,{"schema","provider","status","authorized_methods","provider_authority_source_sha256"},"Authority review")
    require(d["schema"]=="ARZ_LOCAL_RPC_AUTHORITY_REVIEW_V1" and d["provider"]==BASE_RPC
            and d["status"]=="EXPLICITLY_AUTHORIZED_READ_ONLY_CURRENT_PROVIDER_ACCESS"
            and d["authorized_methods"]==["eth_chainId","eth_getBlockByNumber","eth_call"],"Provider access not affirmatively reviewed")
    sha(d["provider_authority_source_sha256"])
    # This digest only binds locally recorded review bytes; cannot grant access.
    return digest(raw)


class QuoterReader:
    def __init__(self,probe=None): self.probe=probe if probe is not None else Probe(max_calls=3);self.calls=0

    def _rpc(self,method,params,clock,deadline):
        require(int(clock())<=deadline,"Deadline passed before request")
        require(self.calls<3,"Call budget exhausted")
        self.calls+=1
        # All calls exclusively created by capture(), no arbitrary request CLI.
        body=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params},separators=(",",":")).encode()
        raw,at,source_hash=self.probe.fetch(BASE_RPC,body)
        require(digest(raw)==source_hash,"Response digest mismatch")
        require(type(at) is int and at<=deadline and at<=int(clock()),"Response outside deadline")
        x=strict_loads(raw.decode("utf-8"))
        if type(x) is not dict or x.get("error") is not None: raise RuntimeError("Invalid/refused RPC response")
        require(x.get("jsonrpc")=="2.0" and type(x.get("id")) is int and x["id"]==1 and "result" in x,"JSON-RPC response not bound to request")
        return x["result"],at,source_hash

    def capture(self,asset,side,amount,signal_seen,clock=time.time):
        earliest=signal_seen+FOLLOWER_MIN;deadline=signal_seen+FOLLOWER_MAX
        require(self.calls==0 and earliest<=int(clock())<=deadline,"Reader must be fresh and in follower window")
        token,pool=MARKETS[asset];tin,tout=(USDC,token) if side=="BUY" else (token,USDC)
        payload=calldata(asset,side,amount)
        cid,chain_at,chain_sha=self._rpc("eth_chainId",[],clock,deadline)
        require(hexint(cid)==8453,"Wrong chain")
        header,header_at,header_sha=self._rpc("eth_getBlockByNumber",["latest",False],clock,deadline)
        require(type(header) is dict,"Missing latest block")
        h=header["hash"];require(type(h) is str and re.fullmatch(r"0x[0-9a-f]{64}",h) and h!="0x"+"0"*64,"Invalid block hash")
        b,bt,basefee=map(hexint,(header["number"],header["timestamp"],header["baseFeePerGas"]))
        require(earliest<=bt<=header_at and 0<b<2**63 and 0<basefee<=10**14,"Block is stale or header invalid")
        # EIP-1898 canonical block-hash selector. Refusal/unsupported => stop;
        # never silently fall back to a later latest tag or block number.
        q,seen,qsha=self._rpc("eth_call",[{"to":QUOTER,"data":payload},{"blockHash":h,"requireCanonical":True}],clock,deadline)
        require(type(q) is str and re.fullmatch(r"0x[0-9a-fA-F]{256}",q),"Invalid exact Quoter return ABI")
        a,sqrt,ticks,gas=[int(q[i:i+64],16) for i in range(2,258,64)]
        integer(a,1,10**12 if side=="SELL" else 2**256-1,"Quote amount out")
        integer(sqrt,4295128739,1461446703485210103287273052203988822378723970341,"sqrtPriceX96")
        integer(ticks,0,2**32-1,"Ticks crossed");integer(gas,1,20_000_000,"Quoter gas")
        return {"asset":asset,"side":side,"kind":"QUOTER_SIMULATION_NOT_ORDER","chain_id":8453,"pool":pool,
                "token_in":tin,"token_out":tout,"fee_ppm":500,"amount_in_atomic":amount,"amount_out_atomic":a,
                "block_number":b,"block_hash":h,"block_timestamp_unix":bt,"observed_at_unix":seen,
                "chain_read_at_unix":chain_at,"header_read_at_unix":header_at,"chain_response_sha256":chain_sha,
                "header_response_sha256":header_sha,"quote_response_sha256":qsha,"quoter_estimated_gas_units":gas,
                "l2_header_base_fee_wei":basefee,"sqrt_price_x96_after":sqrt,"initialized_ticks_crossed":ticks,
                "canonical_blockhash_query_requested":True}


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    signal=sub.add_parser("signal");signal.add_argument("--journal",required=True,type=Path);signal.add_argument("--intent",required=True,type=Path)
    show=sub.add_parser("status");show.add_argument("--journal",required=True,type=Path)
    capture=sub.add_parser("capture");capture.add_argument("--journal",required=True,type=Path);capture.add_argument("--asset",choices=tuple(MARKETS),required=True)
    capture.add_argument("--authority-review",required=True,type=Path);capture.add_argument("--authorize-read-only-rpc",action="store_true",required=True)
    a=p.parse_args();j=Journal(a.journal)
    if a.action=="signal": result=j.record(a.intent.read_bytes())
    elif a.action=="status": result=j.snapshot()
    else: result=j.capture(a.asset,authority_review(a.authority_review.read_bytes()),QuoterReader())
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))

if __name__=="__main__": main()
