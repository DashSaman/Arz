import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import strat01_coinbase_hourly_aggregate as m
from scripts import strat01_native_anomaly_audit as anomaly

class CoinbaseAggregationTests(unittest.TestCase):
    def test_strict_ohlc_and_nonfinite(self):
        for row in ([m.START,0,10,1,1,1],[m.START,3,2,1,3,1],
                    [m.START,3,4,1,float("nan"),1],[m.START+1,3,4,1,3,1],
                    [m.START,3,4,1,3,-1]):
            with self.assertRaises(ValueError):m.bar(row)
    def test_zero_volume_is_preserved_but_not_aggregatable(self):
        t=m.START
        data={t+i*m.H:(10,12,9,11,1.) for i in range(4)}
        data[t+m.H]=m.bar([t+m.H,10,10,10,10,0])[1]
        with patch.object(m,"END",t+4*m.H):
            self.assertEqual(m.aggregate(data),{})
    def test_missing_hour_is_not_filled(self):
        t=m.START
        data={t+i*m.H:(10,12,9,11,1.) for i in (0,1,3)}
        with patch.object(m,"END",t+4*m.H):
            self.assertEqual(m.aggregate(data),{})
    def test_exact_bucket_ohlc(self):
        t=m.START
        data={t+i*m.H:(10+i,16+i,8-i,12+i,10.) for i in range(4)}
        with patch.object(m,"END",t+4*m.H):
            self.assertEqual(m.aggregate(data),{t:(10,19,5,15)})
    def test_multiple_contiguous_segments(self):
        t=m.START;a=m.segments([t+4*m.B,t+2*m.B,t,t+m.B,t+5*m.B])
        self.assertEqual(a,[[t,t+m.B,t+2*m.B],[t+4*m.B,t+5*m.B]])
    def test_anomaly_audit_pins_exact_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test";p.write_text("invalid")
            with self.assertRaisesRegex(ValueError,"exact source"):
                anomaly.run(p,p,p,p)
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileExistsError):m.run(Path(td),Path(td))
    def test_crosscheck_known_ratio(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"n.csv"
            p.write_text("asset,ts,open,high,low,close\nWETH,0,10,10,10,10\ncbBTC,0,20,20,20,20\n")
            res=m.crosscheck(p,{"WETH":{0:(11,11,11,11)},"cbBTC":{0:(20,20,20,20)}})
            self.assertAlmostEqual(res["WETH"]["fields"]["close"]["max_abs_ratio_difference"],.1)
            self.assertEqual(res["cbBTC"]["fields"]["close"]["max_abs_ratio_difference"],0)
if __name__=="__main__":unittest.main()
