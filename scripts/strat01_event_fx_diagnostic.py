"""Exact Q96 post-event marginal FX proxies from pinned indexed public logs.

Not executable ETH/USDC conversion, complete network cost or actual payment.
No network calls. Reuses source hashes and token/event decoding from PR106.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from decimal import Decimal, localcontext
from pathlib import Path

from arz.follower_cost_evidence import MARKETS, strict_loads
from scripts import strat01_public_pool_cost_sample as prior

NEW_PIN = "a3a6e5c766ea73ef338bcd40e4b6b94bbcf79c3364df9b79869e10a0a4fe2f4a"
SOURCE = "https://base.blockscout.com/api/v2/transactions/0x019fcbaafd8e1d20970f2b026a9b5e462033049792b056b4e956a6f91f1d7179/logs"


def require(c, error):
    if not c:
        raise ValueError(error)


def post_swap_rate(log):
    require(log["address"].lower() == MARKETS["WETH"][1], "Not pinned WETH/USDC pool")
    a, b = prior.decode_swap(log)
    sq = int(log["data"][130:194], 16)
    require(4295128739 <= sq < 1461446703485210103287273052203988822378723970342, "sqrtPriceX96 range")
    # WETH is token0 (18 decimals), USDC token1 (6 decimals).
    return Fraction(sq * sq * 10**12, 2**192), sq, a, b


def fmt(value):
    # Exact fraction accompanies decimal rounded for reading only.
    with localcontext() as ctx:
        ctx.prec = 100
        return format(Decimal(value.numerator)/Decimal(value.denominator), ".18f")


def reconcile(log, chosen_weth, target, receipt_fee_wei):
    rate, sqrt, a, b = post_swap_rate(log)
    require(log["transaction_hash"] == chosen_weth["tx_hash"] and log["block_number"] == chosen_weth["block"]
            and log["index"] == chosen_weth["log_index"], "WETH source event identity mismatch")
    require(chosen_weth["usdc_atomic"] == abs(b) and chosen_weth["side"] == ("BUY" if b > 0 else "SELL"),
            "WETH event flow mismatch")
    amounts = prior.amount_reconciliation("WETH",chosen_weth["provider_asset_amount"],abs(a))
    require(chosen_weth["block"] == target["block"] and chosen_weth["timestamp_utc"] == target["timestamp_utc"],
            "Marginal source is not same block/time")
    require(chosen_weth["log_index"] <= target["log_index"], "Marginal source log after target")
    if chosen_weth["log_index"] == target["log_index"]:
        require(chosen_weth["tx_hash"] == target["tx_hash"], "Same log index different transaction")
    value = Fraction(receipt_fee_wei,10**18) * rate
    return {"source_event_tx_hash":chosen_weth["tx_hash"],"source_event_block":chosen_weth["block"],
            "source_event_log_index":chosen_weth["log_index"],"target_event_log_index":target["log_index"],
            "timestamp_utc":target["timestamp_utc"],"source_event_usdc_atomic_signed":b,
            "source_event_weth_atomic_signed":a,"source_amount_match":amounts["amount_match"],
            "source_provider_minus_abi_weth_atomic_exact_fraction":amounts["provider_minus_abi_atomic_exact_fraction"],
            "sqrt_price_x96":sqrt,"post_source_event_marginal_eth_usdc_exact_fraction":str(rate),
            "post_source_event_marginal_eth_usdc_decimal_display":fmt(rate),
            "indexed_target_l1_plus_l2_fee_wei":receipt_fee_wei,
            "marginal_proxy_fee_usdc_exact_fraction":str(value),"marginal_proxy_fee_usdc_decimal_display":fmt(value),
            "same_block_timestamp_and_nonlater_log_index":True,
            "state_at_target_log_independently_proven":False,"operator_fee_wei":None,
            "executable_conversion_verified":False,"paid_cost_usdc":None,
            "whole_tx_cost_not_one_leg":True}


def audit(trades_dir, explorer_dir, new_log_file):
    old = prior.audit(trades_dir, explorer_dir)
    rows = [prior.normalize_trade("WETH",strict_loads(line)) for line in prior.pinned_read(trades_dir / "WETH.jsonl").splitlines()]
    raw = new_log_file.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==NEW_PIN,"New normalized log digest mismatch")
    new = strict_loads(raw.decode("utf-8"))
    require(new["metadata"]["source_url"]==SOURCE and new["metadata"]["status_code"]==200 and new["asset"]=="WETH",
            "New explorer source mismatch")
    ev = new["event"]
    require(ev["topic"]==prior.SWAP_TOPIC,"Wrong new event topic")
    log = {k:v for k,v in ev.items() if k != "topic"}; log["topics"]=[ev["topic"]]
    results = {}
    for asset, side in (("WETH","SELL"),("cbBTC","BUY"),("cbBTC","SELL")):
        leg=old["assets"][asset][side]; target=leg["selected"]; fee=leg["reconciliation"]["explorer_reported_actual_fee_wei"]
        same = [w for w in rows if w["block"] == target["block"] and w["log_index"] <= target["log_index"]]
        if asset == "WETH":
            source=strict_loads(prior.pinned_read(explorer_dir / "WETH_SELL.json"))["log_matches"][0]
            results[asset+"_"+side]=reconcile(source,target,target,fee)
        elif side == "BUY":
            require(len(same)==1,"Expected one sampled same-block preceding WETH event")
            results[asset+"_"+side]=reconcile(log,same[0],target,fee)
        else:
            require(not same and all(w["block"]>target["block"] for w in rows),"Unexpected prior sampled WETH event for old cbBTC SELL")
            results[asset+"_"+side]={"status":"NO_RETAINED_SAME_OR_PRIOR_BLOCK_WETH_EVENT","paid_cost_usdc":None,
                                     "executable_conversion_verified":False,"marginal_proxy_fee_usdc":None}
    return {"classification":"INDEXED_POST_SWAP_MARGINAL_DIAGNOSTIC_NOT_EXECUTABLE_FX_OR_ACTUAL_USDC_COST", "chain_id":8453,
            "source_pins":{**prior.PINS,"WETH_sameblock_cbBTC_BUY.json":NEW_PIN},"new_log_source_metadata":new["metadata"],
            "new_public_explorer_reads":1,"new_read_metadata_other_log_count":new["reported_other_log_count"],
            "retained_sample_not_complete":True,"two_available_same_block_marginal_proxies":2,
            "one_no_asof_sample":1,"current_usd_rate_not_used":True,
            "operator_or_full_fee_proven":False,"real_strategy_pair_count":0,
            "financial_decision":"NO-GO","authorized_capital_usdc":0,"live_trading":"DISABLED","cases":results}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("trades-dir","explorer-dir","new-log-file","output"):
        p.add_argument("--"+x, type=Path,required=True)
    a=p.parse_args(); r=audit(a.trades_dir,a.explorer_dir,a.new_log_file)
    with a.output.open("x",encoding="utf-8") as f: json.dump(r,f,sort_keys=True,indent=2); f.write("\n")

if __name__ == "__main__": main()
