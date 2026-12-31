"""Synthetic NEGATIVE fixtures only; no provider, account or execution evidence."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import unittest

from scripts import strat01_candidate_evidence_intake as m


def utc(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


class SyntheticNegative:
    def __init__(self,root):
        self.root=Path(root)
        (self.root/"artifacts").mkdir()
        (self.root/"evidence").mkdir()
        self.c={"id":"SYNTHETIC_NEGATIVE_ONLY","family":"H1","venue":"BASE_DEX","market":"WETH/USDC","quote_unit":"USDC"}
        self.p={}
        start=datetime(2025,1,2,tzinfo=timezone.utc)
        end=start+120*m.DAY
        ps=end+2*m.DAY
        pe=ps+120*m.DAY
        self.p["protocol"]={"registered_utc":utc(start-m.DAY),"oos_start":utc(start),"oos_end":utc(end),
                           "paper_registered_utc":utc(end+m.DAY),"paper_start":utc(ps),"paper_end":utc(pe),
                           "initial_equity":"100","stress_factor":2,"block_days":[7,30],"bootstrap_reps":20000,
                           "comparison_denominator":8,"planned_candidate_count":1,"planned_windows":1,
                           "registration_receipt_sha256":self.proof("synthetic_registration")}
        self.p["runtime"]={k:self.proof("synthetic_"+k) for k in ("code_sha256","config_sha256","review_receipt_sha256")}
        self.p["native_source"]={"source_scope":"NATIVE_SAME_VENUE_OBSERVATION",
                                 "permission_sha256":self.proof("synthetic_permission"),
                                 "clock_sha256":self.proof("synthetic_clock"), "records":[]}
        for phase,label,s,e in (("OOS","oos_ledger",start,end),("PAPER","paper_journal",ps,pe)):
            cycle=phase+"-cycle"
            refs=[]
            for side,notional,seconds in (("BUY","20",3600),("SELL","19",7200)):
                signal=s+timedelta(seconds=seconds)
                proof=self.proof(phase+"-"+side+"-cost")
                costs={k:{"state":"MEASURED" if k=="trade_fee" else "NOT_APPLICABLE_VERIFIED",
                          "amount":"0.1" if k=="trade_fee" else "0","provenance_sha256":proof} for k in m.COSTS}
                q={"id":phase+"-"+side,"phase":phase,"cycle_id":cycle,"side":side,"signal_utc":utc(signal),
                   "observed_utc":utc(signal+timedelta(seconds=60)),"notional":notional,"quantity":"1",
                   "source_sha256":self.proof(phase+"-"+side+"-quote"),"costs":costs}
                refs.append(q["id"])
                self.p["native_source"]["records"].append(q)
            days=[]
            for i in range(120):
                d=s+i*m.DAY
                days.append({"day_utc":utc(d),"first_seen_utc":utc(d+m.DAY+timedelta(seconds=10)),
                             "source_receipt_sha256":self.proof(phase+"-day-"+str(i)),
                             "base":{"low":"98.8","high":"100" if i==0 else "98.8","close":"98.8"},
                             "stress":{"low":"98.6","high":"100" if i==0 else "98.6","close":"98.6"}})
            self.p[label]={"phase":phase,"start_utc":utc(s),"end_utc":utc(e),"cycles":[
                {"id":cycle,"buy_quote_id":refs[0],"sell_quote_id":refs[1]}],"days":days}
        self.p["paper_journal"]["paper_registration"]={"registered_utc":utc(end+m.DAY),
            "historical_reviewed_utc":utc(end+timedelta(seconds=30)),"oos_ledger_sha256":None,
            "historical_review_receipt_sha256":self.proof("synthetic_oos_review"),
            "paper_registration_receipt_sha256":self.proof("synthetic_paper_registration")}
        self.p["independent_review"]={"reviewer_id":"SYNTHETIC_SELF_ATTESTATION","reviewed_utc":utc(pe+m.DAY),
                                      **{k:self.proof("synthetic_"+k) for k in ("review_receipt_sha256","source_clock_receipt_sha256","operational_receipt_sha256")}}

    def proof(self,label):
        raw=("TEST FIXTURE ONLY; NOT MARKET DATA OR INDEPENDENT ATTESTATION:"+label).encode()
        h=hashlib.sha256(raw).hexdigest()
        (self.root/"evidence"/(h+".blob")).write_bytes(raw)
        return h

    def write(self, altered_candidate_role=None):
        roles={}
        for i,k in enumerate(m.ROLES):
            for dependency in ({"runtime":("protocol",),"native_source":("protocol","runtime"),
                              "oos_ledger":("protocol","runtime","native_source"),
                              "paper_journal":("protocol","runtime","native_source"),
                              "independent_review":m.ROLES[:-1]}.get(k,())):
                self.p[k][dependency+"_sha256"]=roles[dependency]["sha256"]
            if k=="paper_journal":
                self.p[k]["paper_registration"]["oos_ledger_sha256"]=roles["oos_ledger"]["sha256"]
            c=deepcopy(self.c)
            if k==altered_candidate_role:
                c.update(venue="TOOBIT_SPOT",market="BTC/USDT",quote_unit="USDT")
            raw=json.dumps({"role":k,"candidate":c,"payload":self.p[k]},sort_keys=True).encode()
            (self.root/"artifacts"/(k+".json")).write_bytes(raw)
            roles[k]={"file":k+".json","sha256":hashlib.sha256(raw).hexdigest()}
        (self.root/"manifest.json").write_text(json.dumps({"schema_version":1,"candidate":self.c,"artifacts":roles}))


class TestIntake(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fixture=SyntheticNegative(self.tmp.name)

    def rejected(self,code,**kw):
        self.fixture.write(**kw)
        r=m.intake(self.fixture.root)
        self.assertEqual(r["intake_state"],"REJECTED_MALFORMED_OR_UNSUPPORTED_EVIDENCE")
        self.assertIn(code,r["errors"])
        self.assertFalse(r["capital_authorization"])
        self.assertEqual(r["qualified_prospective_days"],0)
        self.assertEqual(r["live_trading"],"DISABLED")
        self.assertIsNone(r["oos_diagnostics"])

    def test_self_attested_consistent_120_day_negative_fixture_not_accepted(self):
        self.fixture.write()
        r=m.intake(self.fixture.root)
        self.assertEqual(r["intake_state"],"STRUCTURE_RECONCILED_BUT_INDEPENDENT_AUTHENTICATION_MISSING")
        self.assertEqual(r["structural_paper_days"],120)
        self.assertEqual(r["qualified_prospective_days"],0)
        self.assertEqual(r["independent_closed_cycles_verified"],0)
        self.assertFalse(r["independent_review_authenticated"])
        self.assertFalse(r["profitability_proved"])
        self.assertFalse(r["capital_authorization"])
        self.assertEqual(r["oos_diagnostics"]["base"]["ending_marked_equity"],"98.8")
        self.assertEqual(r["paper_diagnostics"]["stress"]["ending_marked_equity"],"98.6")
        self.assertEqual(r["oos_diagnostics"]["base"]["closed_cycle_profit_factor"],"0E+1")
        self.assertAlmostEqual(float(r["paper_diagnostics"]["stress"]["conservative_possible_drawdown"]),.014)
        self.assertFalse(r["paper_diagnostics"]["stress"]["numeric_diagnostics_pass"])
        self.assertGreater(r["local_provenance_receipt_bytes_verified"],240)
        self.assertEqual(m.INDEPENDENT_REVIEW_DIGESTS,frozenset())

    def test_same_candidate_not_cross_venue(self):
        self.rejected("CANDIDATE_OR_VENUE_MISMATCH",altered_candidate_role="native_source")

    def test_proxy_venue_rejected(self):
        self.fixture.c["venue"]="COINBASE_PROXY"
        self.rejected("UNSUPPORTED_OR_PROXY_VENUE")

    def test_quote_unit_mismatch(self):
        self.fixture.c["quote_unit"]="USDT"
        self.rejected("MARKET_OR_UNIT_MISMATCH")

    def test_source_mode_not_synthetic(self):
        self.fixture.p["native_source"]["source_scope"]="SYNTHETIC"
        self.rejected("PROXY_OR_SYNTHETIC_SOURCE_FORBIDDEN")

    def test_unknown_cost_not_zero(self):
        self.fixture.p["native_source"]["records"][0]["costs"]["l1"]["state"]="UNKNOWN"
        self.fixture.p["native_source"]["records"][0]["costs"]["l1"]["amount"]=None
        self.rejected("UNKNOWN_OR_ASSUMED_COST")

    def test_missing_cost_rejected(self):
        del self.fixture.p["native_source"]["records"][0]["costs"]["failed_attempt"]
        self.rejected("MISSING_OR_EXTRA_COST_COMPONENT")

    def test_not_applicable_nonzero_rejected(self):
        self.fixture.p["native_source"]["records"][0]["costs"]["l1"]["amount"]="0.01"
        self.rejected("NONZERO_NOT_APPLICABLE")

    def test_invalid_decimal_and_unknown(self):
        self.assertRaises(ValueError,m.amount,None)
        for value in (True,0,"NaN","-1","1e3","1.0000000000001"):
            with self.assertRaises(ValueError): m.amount(value)

    def test_plus_60_not_current_bar_substitution(self):
        row=self.fixture.p["native_source"]["records"][0]
        row["observed_utc"]=row["signal_utc"]
        self.rejected("NOT_CAUSAL_EXACT_SIGNAL_PLUS_60")

    def test_duplicate_quote_evidence_rejected(self):
        records=self.fixture.p["native_source"]["records"]
        records[1]["source_sha256"]=records[0]["source_sha256"]
        self.rejected("REUSED_SOURCE_QUOTE_PROOF")

    def test_cycle_quantity_must_match(self):
        self.fixture.p["native_source"]["records"][1]["quantity"]="2"
        self.rejected("CYCLE_QUOTE_IDENTITY_OR_QUANTITY_MISMATCH")

    def test_repeated_cycle_not_independence(self):
        cycles=self.fixture.p["oos_ledger"]["cycles"]
        cycles.append(deepcopy(cycles[0]))
        self.rejected("DUPLICATE_CYCLE")

    def test_stress_cap_enforced(self):
        self.fixture.p["native_source"]["records"][0]["notional"]="24.85"
        self.rejected("ACCOUNT_CAP_RESERVE_OR_PROCEEDS")

    def two_intraday_cycles(self):
        # A loss followed by a recovery. Both ledgers end close to their opening cash.
        p = self.fixture.p
        quotes = p["native_source"]["records"]
        quotes[1]["notional"] = "10"
        book = p["oos_ledger"]
        again = {"id": "second", "buy_quote_id": "buy2", "sell_quote_id": "sell2"}
        book["cycles"].append(again)
        for leg, amount in zip(quotes[:2], ("10", "20")):
            item = deepcopy(leg)
            item["id"] = again[item["side"].lower() + "_quote_id"]
            item["cycle_id"] = again["id"]
            item["notional"] = amount
            item["source_sha256"] = self.fixture.proof(item["id"])
            for clock in ("signal_utc", "observed_utc"):
                item[clock] = utc(m.utc(item[clock]) + timedelta(hours=2))
            quotes.append(item)
        for day in book["days"]:
            for mode, value in (("base", "99.6"), ("stress", "99.2")):
                day[mode] = {"low": value, "high": value, "close": value}
        first = book["days"][0]
        for mode in ("base", "stress"):
            first[mode]["high"] = "100"
        return first

    def test_base_cannot_hide_intraday_loss_behind_recovery(self):
        self.two_intraday_cycles()
        self.rejected("REALIZED_EQUITY_OUTSIDE_DAILY_ENVELOPE")

    def test_stress_must_cover_its_own_settlements(self):
        first = self.two_intraday_cycles()
        first["base"]["low"] = "89.8"
        first["stress"]["low"] = "89.8"
        self.rejected("REALIZED_EQUITY_OUTSIDE_DAILY_ENVELOPE")

    def test_recovered_loss_is_in_drawdown_even_with_near_flat_close(self):
        first = self.two_intraday_cycles()
        first["base"]["low"] = "89.8"
        first["stress"]["low"] = "89.6"
        self.fixture.write()
        out = m.intake(self.fixture.root)
        self.assertFalse(out["capital_authorization"])
        self.assertEqual(out["qualified_prospective_days"], 0)
        for mode, frac in (("base", ".102"), ("stress", ".104")):
            row = out["oos_diagnostics"][mode]
            self.assertEqual(m.Decimal(row["conservative_possible_drawdown"]), m.Decimal(frac))

    def test_midnight_settlement_belongs_to_next_day(self):
        sale = self.fixture.p["native_source"]["records"][1]
        days = self.fixture.p["oos_ledger"]["days"]
        midnight = days[1]["day_utc"]
        sale["observed_utc"] = midnight
        sale["signal_utc"] = utc(m.utc(midnight) - timedelta(seconds=60))
        days[0]["inventory_mark"]={"observed_utc":midnight,"price_quote_per_base":"20",
                                   "source_sha256":self.fixture.proof("oos-midnight")}
        for mode,value in (("base","99.9"),("stress","99.8")):
            days[0][mode].update(low=value, close=value)
            days[1][mode]["high"] = value
        self.fixture.write()
        result = m.intake(self.fixture.root)
        self.assertEqual(result["oos_diagnostics"]["base"]["ending_marked_equity"], "98.8")
        self.assertFalse(result["capital_authorization"])

    def test_false_flat_mark_rejected(self):
        d=self.fixture.p["oos_ledger"]["days"][0]["base"]
        d["close"]="99"
        self.rejected("FLAT_ACCOUNT_MARK_RECONCILIATION")

    def test_drawdown_envelope_rejects_bad_high_low(self):
        self.fixture.p["oos_ledger"]["days"][0]["base"]["high"]="98.8"
        self.rejected("INVALID_ACCOUNT_MARK_ENVELOPE")

    def test_stress_weakening_rejected(self):
        self.fixture.p["protocol"]["stress_factor"]=1
        self.rejected("UNSUPPORTED_OR_WEAKENED_PROTOCOL")

    def test_multiplicity_weakening_rejected(self):
        self.fixture.p["protocol"]["comparison_denominator"]=1
        self.rejected("UNJUSTIFIED_MULTIPLICITY")

    def test_backfilled_paper_chronology_rejected(self):
        p=self.fixture.p
        p["paper_journal"]["days"][0]["first_seen_utc"]=p["independent_review"]["reviewed_utc"]
        self.rejected("LATE_OR_BACKDATED_DAILY_RECEIPT")

    def test_paper_registered_before_oos_end_not_qualified(self):
        p=self.fixture.p
        p["protocol"]["paper_registered_utc"]=p["protocol"]["oos_start"]
        self.rejected("OOS_OR_PROSPECTIVE_CHRONOLOGY")

    def test_paper_review_must_precede_registration(self):
        p=self.fixture.p
        p["paper_journal"]["paper_registration"]["historical_reviewed_utc"]=p["protocol"]["paper_start"]
        self.rejected("PAPER_PREREQUISITE_REVIEW_CHRONOLOGY")

    def test_h4_requires_180_days(self):
        self.fixture.c["family"]="H4"
        self.rejected("INSUFFICIENT_ELAPSED_PAPER_DAYS")

    def test_paper_day_receipt_not_reusable_across_phases(self):
        p=self.fixture.p
        p["paper_journal"]["days"][0]["source_receipt_sha256"]=p["oos_ledger"]["days"][0]["source_receipt_sha256"]
        self.rejected("REUSED_DAILY_RECEIPT")

    def test_fake_review_pass_extra_field_rejected(self):
        self.fixture.p["independent_review"]["approved"]=True
        self.rejected("INVALID_REVIEW_SCHEMA")

    def test_idle_cash_day_cannot_have_a_fictitious_range(self):
        self.fixture.p["paper_journal"]["days"][1]["base"]["high"]="1000"
        self.rejected("UNEXPLAINED_FLAT_DAY_RANGE")

    def test_review_cannot_precede_the_last_observed_oos_close(self):
        p=self.fixture.p
        p["paper_journal"]["paper_registration"]["historical_reviewed_utc"]=p["protocol"]["oos_end"]
        self.rejected("PAPER_PREREQUISITE_REVIEW_CHRONOLOGY")

    def overnight(self):
        p=self.fixture.p
        days=p["paper_journal"]["days"]
        end=m.utc(days[1]["day_utc"])
        sell=p["native_source"]["records"][3]
        sell.update(signal_utc=utc(end+timedelta(seconds=30)),
                    observed_utc=utc(end+timedelta(seconds=90)))
        for key,value in (("base","99.9"),("stress","99.8")):
            days[0][key].update(close=value,low=value)
            days[1][key]["high"]=value
        return days[0]

    def test_open_inventory_needs_native_price(self):
        self.overnight()
        self.rejected("MISSING_OR_UNEXPECTED_INVENTORY_MARK")

    def add_mark(self):
        day=self.overnight()
        day["inventory_mark"]={"observed_utc":self.fixture.p["paper_journal"]["days"][1]["day_utc"],
                               "price_quote_per_base":"20","source_sha256":self.fixture.proof("mark")}
        return day

    def test_overnight_reconciles_both_costs_without_day_credit(self):
        self.add_mark()
        self.fixture.write()
        output=m.intake(self.fixture.root)
        self.assertEqual(output["qualified_prospective_days"],0)
        for key in ("base","stress"):
            diag=output["paper_diagnostics"][key]
            self.assertEqual(diag["marked_inventory_days"],1)
            self.assertEqual(diag["flat_inactive_days"],118)

    def test_unreconciled_held_stress_mark_rejected(self):
        self.add_mark()["stress"]["close"]="99.9"
        self.rejected("INVENTORY_MARK_RECONCILIATION")

    def test_repeated_mark_source_rejected(self):
        day=self.add_mark()
        day["inventory_mark"]["source_sha256"]=day["source_receipt_sha256"]
        self.rejected("REUSED_INVENTORY_RECEIPT")

    def test_late_inventory_mark_rejected(self):
        day=self.add_mark()
        day["inventory_mark"]["observed_utc"]=day["first_seen_utc"]
        self.rejected("INVALID_INVENTORY_MARK_CLOCK")

    def test_missing_proof_bytes_rejected(self):
        h=self.fixture.p["protocol"]["registration_receipt_sha256"]
        (self.fixture.root/"evidence"/(h+".blob")).unlink()
        self.rejected("PROVENANCE_RECEIPT_BYTES_MISSING")

    def test_tampered_proof_bytes_rejected(self):
        h=self.fixture.p["protocol"]["registration_receipt_sha256"]
        (self.fixture.root/"evidence"/(h+".blob")).write_bytes(b"bad")
        self.rejected("PROVENANCE_RECEIPT_HASH_MISMATCH")

    def test_manifest_digest_tamper(self):
        self.fixture.write()
        p=self.fixture.root/"artifacts"/"protocol.json"
        p.write_bytes(p.read_bytes()+b" ")
        self.assertIn("ARTIFACT_HASH_MISMATCH",m.intake(self.fixture.root)["errors"])

    def test_duplicate_json_and_overflow_rejected(self):
        for raw in (b'{"x":0,"x":1}',b'{"x":NaN}',b'{"x":1e400}'):
            with self.assertRaises(ValueError): m.strict_json(raw)

    def test_corrected_block_lower_bound_and_short_window(self):
        self.assertIsNone(m.bootstrap([0.001]*119,8,30,reps=1000))
        self.assertAlmostEqual(m.bootstrap([0.001]*120,8,30,reps=1000),math.expm1(.001))
        self.assertIsNone(m.bootstrap([0.001]*120,10000,30,reps=1000))

    def test_baseline_exact_current_report_pins(self):
        root=Path(os.environ.get("ARZ_EVIDENCE_BASELINE_ROOT",m.ROOT))
        r=m.baseline(root)
        self.assertEqual(r["intake_state"],"PINNED_MAIN_NEGATIVE_BASELINE")
        self.assertEqual(len(r["pinned_artifacts"]),6)
        self.assertEqual(r["retained_status"]["actual_qualified_days"],0)
        self.assertEqual(r["retained_status"]["unobserved_source_slots"],2)
        self.assertEqual(r["retained_status"]["supplemental_shock"]["heavy_negative"],6)

    def test_missing_baseline_refuses_all_numeric_status(self):
        r=m.baseline(self.fixture.root)
        self.assertEqual(r["intake_state"],"BASELINE_INSUFFICIENT_EVIDENCE")
        self.assertIsNone(r["retained_status"])
        self.assertEqual(r["financial_decision"],"NO-GO")


if __name__=="__main__":
    unittest.main()
