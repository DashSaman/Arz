"""Cross-resolution comparisons, synthetic only."""
from decimal import Decimal as D
import unittest
from scripts import strat01_primary_spot_cross_resolution_health as m

T=1514764800
def rows():
    return {T+i*3600:{"open":100+i,"high":111+i,"low":90-i,"close":101+i,"volume":"1.25000001"}
            for i in range(6)}

class Cases(unittest.TestCase):
    def test_exact_ohlcv_aggregation(self):
        self.assertEqual(m.aggregate(rows(),T),(D(100),D(116),D(85),D(106),D("7.50000006")))

    def test_exact_comparison(self):
        r=rows(); a=m.compare(r,{T:m.aggregate(r,T)})
        self.assertEqual(a["matched_complete_sixhour_windows"],1);self.assertEqual(a["mismatch_sixhour_opens_utc"],[])

    def test_incomplete_window_excluded(self):
        r=rows(); hist={T:m.aggregate(r,T)};del r[T+3600]
        self.assertEqual(m.compare(r,hist)["compared_complete_sixhour_windows"],0)
        with self.assertRaises(ValueError):m.aggregate(r,T)

    def test_mismatch_explicit(self):
        r=rows(); a=list(m.aggregate(r,T));a[-1]+=D("0.00000001")
        result=m.compare(r,{T:tuple(a)})
        self.assertEqual(result["matched_complete_sixhour_windows"],0);self.assertEqual(len(result["mismatch_sixhour_opens_utc"]),1)

    def test_unaligned_rejected(self):
        with self.assertRaises(ValueError):m.aggregate(rows(),T+3600)

    def test_invalid_ohlc_rejected(self):
        r=rows();r[T]["high"]=10
        with self.assertRaises(ValueError):m.aggregate(r,T)

if __name__=="__main__":unittest.main()
