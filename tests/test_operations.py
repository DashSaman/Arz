import hashlib
import unittest,tempfile,json
from pathlib import Path
from dataclasses import replace
from arz.config import Config
from arz.data import Bar, read_csv, validate_bars, write_csv
from arz.__main__ import main
from contextlib import redirect_stdout
from io import StringIO
from arz.strategies import Strategy
try:
    from arz.economics import compound_months, target_capital, recovery_return, withdrawal_effect, roundtrip_cost
    from arz.connectors import parse_ohlcv, get_json
    from arz.paper import paper_step
except ImportError:
    compound_months=target_capital=recovery_return=withdrawal_effect=roundtrip_cost=parse_ohlcv=get_json=paper_step=None

WETH="0x4200000000000000000000000000000000000006"
USDC="0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
def payload(rows):return {"data":{"attributes":{"ohlcv_list":rows}},"meta":{"base":{"address":USDC},"quote":{"address":WETH}}}
def fixture(n=60,step=14400):return [Bar(i*step,10,10,10,10,100000) for i in range(n)]

class OperationsTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(paper_step,"Economic, connector and paper modules must exist")

    def test_hypothetical_growth_literal_periods(self):
        for rate,want in ((.01,70),(.02,36),(.03,24),(.05,15),(.1,8),(.2,4)):
            self.assertEqual(compound_months(100,200,rate),want)
        self.assertIsNone(compound_months(100,200,0))
        self.assertIsNone(compound_months(100,200,-.1))
        with self.assertRaises(ValueError):compound_months(0,200,.1)

    def test_target_income_and_withdrawal(self):
        self.assertAlmostEqual(target_capital(300,.02),15000)
        self.assertAlmostEqual(target_capital(300,.02,10),15500)
        self.assertEqual(withdrawal_effect(200,100,.02)["remaining_capital"],100)
        self.assertEqual(withdrawal_effect(200,100,.02)["monthly_income_hypothetical"],2)
        with self.assertRaises(ValueError):withdrawal_effect(90,100,.02)

    def test_loss_recovery_and_total_loss(self):
        self.assertAlmostEqual(recovery_return(.5),1)
        self.assertAlmostEqual(recovery_return(.3),.4285714285714286)
        self.assertIsNone(recovery_return(1))
        self.assertAlmostEqual(roundtrip_cost(20,5,10,.01),.08)
        for bad in (float("nan"),1.01,-.1):
            with self.assertRaises(ValueError):recovery_return(bad)

    def test_parse_sorts_completed_candles_and_removes_current(self):
        p=payload([[28800,10,10,10,10,1],[14400,10,10,10,10,1],[0,10,10,10,10,1]])
        b,quality=parse_ohlcv(p,Config(),now=28801)
        self.assertEqual([x.ts for x in b],[0,14400]);self.assertEqual(quality["incomplete_dropped"],1)

    def test_parse_rejects_wrong_market_duplicates_gaps(self):
        p=payload([[0,10,10,10,10,1]]);p["meta"]["base"]["address"]="0xBAD"
        with self.assertRaises(ValueError):parse_ohlcv(p,Config(),now=20000)
        for rows in ([[0,10,10,10,10,1]]*2,[[0,10,10,10,10,1],[28800,10,10,10,10,1]]):
            with self.assertRaises(ValueError):parse_ohlcv(payload(rows),Config(),now=50000)

    def test_invalid_cutoff_cannot_accept_unclosed_bars(self):
        for now in (float("nan"), float("inf"), True, -1):
            with self.subTest(now=now), self.assertRaises(ValueError):
                validate_bars(fixture(1), 14400, now)

    def test_duplicate_forming_bar_is_not_silently_removed(self):
        forming = [14400, 10, 10, 10, 10, 10]
        rows = [[0, 10, 10, 10, 10, 1], forming, forming]
        with self.assertRaises(ValueError):
            parse_ohlcv(payload(rows), Config(), now=14401)

    def test_duplicate_price_column_and_missing_field_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bars.csv"
            for data in ("ts,open,high,low,close,close,volume\n0,10,11,9,10,11,1\n",
                         "ts,open,high,low,close,volume\n0,10,11,9,10\n"):
                path.write_text(data, encoding="utf-8")
                with self.subTest(data=data), self.assertRaises(ValueError):
                    read_csv(path, 14400, now=14400)

    def test_backtest_reconciles_market_cutoff_and_raw_values_when_present(self):
        with tempfile.TemporaryDirectory() as d, redirect_stdout(StringIO()):
            path = Path(d) / "bars.csv"
            out = Path(d) / "result.json"
            raw = path.with_suffix(".raw.json")
            sidecar = path.with_suffix(".provenance.json")
            args = ["backtest", "--data", str(path), "--strategy", "trend", "--output", str(out)]
            write_csv(path, fixture(2))
            main(args)
            self.assertEqual(json.loads(out.read_bytes())["input_provenance"], "UNVERIFIED_CSV")
            config = Config()
            raw.write_text(json.dumps(payload([[14400,10,10,10,10,100000], [0,10,10,10,10,100000]])))
            meta = dict(network=config.network, token=config.token, pool=config.pool, interval_s=14400,
                        first_ts=0, last_ts=14400, completed_as_of=28800, observed_at=28801,
                        normalized_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        raw_sha256=hashlib.sha256(raw.read_bytes()).hexdigest())
            sidecar.write_text(json.dumps(meta))
            main(args)
            saved = out.read_bytes()
            self.assertEqual(json.loads(saved)["input_provenance"], "LOCAL_RAW_AND_CSV_RECONCILED")
            for change in ({"pool": "other"}, {"completed_as_of": 28799}, {"network": "other"},
                           {"normalized_sha256": "0"*64}, {"interval_s": 3600}, {"observed_at": 1}):
                sidecar.write_text(json.dumps({**meta, **change}))
                with self.subTest(change=change), self.assertRaises(ValueError):
                    main(args)
                self.assertEqual(out.read_bytes(), saved)
            raw.write_text(json.dumps(payload([[14400,11,11,11,11,1], [0,10,10,10,10,100000]])))
            meta["raw_sha256"] = hashlib.sha256(raw.read_bytes()).hexdigest()
            sidecar.write_text(json.dumps(meta))
            with self.assertRaises(ValueError):
                main(args)

    def test_backtest_never_overwrites_its_source_metadata(self):
        with tempfile.TemporaryDirectory() as d, redirect_stdout(StringIO()):
            path = Path(d) / "bars.csv"
            write_csv(path, fixture(2))
            for suffix in (".raw.json", ".provenance.json"):
                with self.assertRaises(ValueError):
                    main(["backtest", "--data", str(path), "--strategy", "trend",
                          "--output", str(path.with_suffix(suffix))])

    def test_regressed_feed_cannot_relabel_an_old_mark_as_latest(self):
        c = Config(mode="paper")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            paper_step(path, fixture(2), c, Strategy("trend"), now=28801)
            with self.assertRaisesRegex(ValueError, "regressed"):
                paper_step(path, fixture(1), c, Strategy("trend"), now=28802)
            report = paper_step(path, fixture(3), c, Strategy("trend"), now=43201)
            self.assertEqual(report["status"], "HALTED_REQUIRES_REVIEW")
            self.assertEqual(report["result"]["metrics"]["fills"], 0)

    def test_ambiguous_journal_keys_fail_before_overwrite(self):
        c = Config(mode="paper")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            paper_step(path, fixture(1), c, Strategy("trend"), now=14401)
            raw = path.read_bytes().replace(b'{', b'{"version":1,', 1)
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                paper_step(path, fixture(2), c, Strategy("trend"), now=28801)
            self.assertEqual(path.read_bytes(), raw)

    def test_repeated_fault_does_not_duplicate_a_halt_on_restart(self):
        from arz.paper import record_fault
        c = Config(mode="paper")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            for stamp in (14401, 14401, 14405):
                record_fault(path, c, Strategy("trend"), now=stamp)
            journal = json.loads(path.read_bytes())
            self.assertEqual(len(journal["engine"]["commands"]), 1)
            self.assertEqual(journal["observed_at"], 14405)
            self.assertEqual(journal["fault"], "network_or_data_error")

    def test_transport_rejects_arbitrary_hosts_before_network(self):
        for url in ("http://api.geckoterminal.com/a","https://evil.example/a","https://api.geckoterminal.com@evil.example/a"):
            with self.assertRaises(ValueError):get_json(url)

    def test_paper_warms_without_historical_fills_and_restarts_idempotently(self):
        c=Config(mode="paper");bs=fixture();now=bs[-1].ts+c.interval_s+1
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.json"
            a=paper_step(p,bs,c,Strategy("trend"),now=now)
            b=paper_step(p,bs,c,Strategy("trend"),now=now+1)
            self.assertEqual(a["status"],"WARMED_NO_HISTORICAL_TRADES")
            self.assertEqual(b["status"],"NO_NEW_COMPLETED_BAR")
            self.assertEqual(b["result"]["metrics"]["fills"],0)
            with self.assertRaises(ValueError):paper_step(p,bs,replace(c,target_order=21),Strategy("trend"),now=now+2)

    def test_paper_stale_fault_is_persistent_and_no_fake_gap_fills(self):
        c=Config(mode="paper");bs=fixture();now=bs[-1].ts+c.interval_s+1
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.json";paper_step(p,bs,c,Strategy("trend"),now=now)
            bad=paper_step(p,bs,c,Strategy("trend"),now=now+c.interval_s*2)
            self.assertEqual(bad["status"],"HALTED_DATA_STALE")
            self.assertTrue(json.loads(p.read_text())["fault"])
            more=fixture(63)
            resumed=paper_step(p,more,c,Strategy("trend"),now=more[-1].ts+c.interval_s+1)
            self.assertEqual(resumed["status"],"HALTED_REQUIRES_REVIEW")
            self.assertEqual(resumed["result"]["metrics"]["fills"],0)

    def test_paper_fill_uses_newly_observed_price_not_retrospective_open(self):
        class AlwaysLong:
            name="fixture_long"
            def signal(self,history,holding):return True
        c=Config(mode="paper",fee_bps=0,slippage_bps=0,gas_usd=0)
        bs=fixture();now=bs[-1].ts+c.interval_s+1
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.json";paper_step(p,bs,c,AlwaysLong(),now=now)
            new=Bar(60*c.interval_s,10,12,10,12,100000)
            result=paper_step(p,bs+[new],c,AlwaysLong(),now=new.ts+c.interval_s+1)
            fill=result["result"]["fills"][0]
            self.assertEqual(fill["reference_price"],12)
            self.assertEqual(fill["observed_at"],new.ts+c.interval_s+1)

    def test_paper_missing_one_or_more_observed_bars_halts(self):
        c=Config(mode="paper");bs=fixture();now=bs[-1].ts+c.interval_s+1
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.json";paper_step(p,bs,c,Strategy("trend"),now=now)
            newer=fixture(63)
            result=paper_step(p,newer,c,Strategy("trend"),now=newer[-1].ts+c.interval_s+1)
            self.assertEqual(result["status"],"HALTED_MISSED_BARS")
            self.assertEqual(result["result"]["metrics"]["fills"],0)

if __name__=="__main__":unittest.main()
