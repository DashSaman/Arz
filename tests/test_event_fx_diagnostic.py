"""Synthetic checks of exact price arithmetic and causal source identity."""
from fractions import Fraction
import unittest
from scripts import strat01_event_fx_diagnostic as m
from scripts import strat01_public_pool_cost_sample as prior
from arz.follower_cost_evidence import MARKETS

TX="0x"+"ab"*32

def example(log_index=1):
    # Synthetic 1:1 atomic ratio -> 10^12 human USDC/ETH. No economic claim.
    log={"address":MARKETS["WETH"][1],"topics":[prior.SWAP_TOPIC],"data":"0x"+"".join(f"{n%2**256:064x}" for n in (-10**16,20_000_000,2**96,10**18,-1)),"index":log_index,"block_number":123,"transaction_hash":TX}
    selected={"tx_hash":TX,"block":123,"log_index":log_index,"timestamp_utc":"2026-12-28T00:00:00Z","side":"BUY","usdc_atomic":20_000_000,"provider_asset_amount":"0.01"}
    return log,selected

class Cases(unittest.TestCase):
    def test_exact_fraction_and_orientation(self):
        log,_=example();r,s,a,b=m.post_swap_rate(log);self.assertEqual(r,Fraction(10**12));self.assertEqual(s,2**96);self.assertLess(a,0);self.assertGreater(b,0)

    def test_prior_same_block_proxy_not_actual(self):
        log,s=example();t={**s,"log_index":3,"tx_hash":"0x"+"cd"*32};o=m.reconcile(log,s,t,10**12)
        self.assertEqual(Fraction(o["marginal_proxy_fee_usdc_exact_fraction"]),10**6);self.assertFalse(o["executable_conversion_verified"]);self.assertIsNone(o["paid_cost_usdc"])

    def test_reject_future_source_log(self):
        log,s=example(3);t={**s,"log_index":1}
        with self.assertRaises(ValueError):m.reconcile(log,s,t,1)

    def test_reject_different_block(self):
        log,s=example(); t={**s,"block":124}
        with self.assertRaises(ValueError):m.reconcile(log,s,t,1)

    def test_reject_different_timestamp(self):
        log,s=example();t={**s,"timestamp_utc":"2026-12-28T00:00:02Z"}
        with self.assertRaises(ValueError):m.reconcile(log,s,t,1)

    def test_reject_wrong_usdc_atoms(self):
        log,s=example();s["usdc_atomic"]+=1
        with self.assertRaises(ValueError):m.reconcile(log,s,s,1)

    def test_reject_wrong_pool(self):
        log,_=example();log["address"]=MARKETS["cbBTC"][1]
        with self.assertRaises(ValueError):m.post_swap_rate(log)

if __name__=="__main__": unittest.main()
