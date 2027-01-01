package main

import (
	"archive/zip"
	"bytes"
	"testing"
	"time"
)

func TestTradedRangeValidationAcrossArchives(t *testing.T) {
	var b singleBound
	for i, v := range []struct {
		data string
		ok   bool
	}{
		{"0,10,11,9,10,1,59999,10,1,1,10,0\n", true},
		{"60000,12,15,12,14,1,119999,12,1,1,12,0\n", true},
		{"120000,1,400,1,10,0,179999,0,0,0,0,0\n", true},
		{"180000,10,8,9,10,1,239999,10,1,1,10,0\n", false},
	} {
		var buf bytes.Buffer
		z := zip.NewWriter(&buf)
		w, err := z.Create("test.csv")
		if err != nil {
			t.Fatal(err)
		}
		if _, err = w.Write([]byte(v.data)); err != nil {
			t.Fatal(err)
		}
		if err = z.Close(); err != nil {
			t.Fatal(err)
		}
		err = readPrices(buf.Bytes(), "test.zip", make([]row, 1), 0, time.Unix(int64(i)*60, 0), 1000, &b)
		if (err == nil) != v.ok {
			t.Fatal(v, err)
		}
	}
	if b.TradedMinutes != 2 || b.LowTicks != 900000000 || b.HighTicks != 1500000000 {
		t.Fatal(b)
	}
}

func TestShortTradeStaysInAdjacentMinutes(t *testing.T) {
	var b singleBound
	b.addPrint(0, 10, 13)
	b.addPrint(60, 20, 30)
	b.addPrint(180, 1000, 1200) // intervening no-trade minute
	if b.LowTicks != 10 || b.HighTicks != 30 || b.AdjacentPairs != 1 || b.TradedMinutes != 3 {
		t.Fatal(b)
	}
	if b.BuyMinuteUTC != time.Unix(0, 0).UTC() || b.SellMinuteUTC != time.Unix(60, 0).UTC() {
		t.Fatal("incorrect purchase or sale minute")
	}
}

func TestOneTradeHasNoBackwardSaleOrCompounding(t *testing.T) {
	var b singleBound
	b.addPrint(0, 7, 10)
	b.addPrint(60, 1, 3)
	b.addPrint(120, 3, 4)
	b.addPrint(180, 4, 10)
	if b.LowTicks != 1 || b.HighTicks != 4 {
		t.Fatal(b)
	}
}

func TestSingleMinuteAndExactTickProducts(t *testing.T) {
	var b singleBound
	const n = 1 << 52
	b.addPrint(0, n, n+1)
	b.addPrint(120, n-1, n)
	if b.LowTicks != n-1 || b.HighTicks != n || b.BuyMinuteUTC != b.SellMinuteUTC {
		t.Fatal("near-equal ratios require exact wide products", b)
	}
}
