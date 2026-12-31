package main

import (
	"archive/zip"
	"bytes"
	"math"
	"math/big"
	"testing"
	"time"
)

func TestArchiveClockAndPrints(t *testing.T) {
	record := "0,10,10,10,10,0,59999,0,0,0,0,0\n"
	for _, tc := range []struct {
		csv string
		ok  bool
	}{
		{record, true},
		{record + record, false},
		{"60000,10,10,10,10,0,119999,0,0,0,0,0\n", false},
		{"0,10,10,10,0,1,59999,10,1,0,0,0\n", false},
	} {
		var buf bytes.Buffer
		z := zip.NewWriter(&buf)
		w, err := z.Create("fixture.csv")
		if err != nil {
			t.Fatal(err)
		}
		if _, err = w.Write([]byte(tc.csv)); err != nil {
			t.Fatal(err)
		}
		if err = z.Close(); err != nil {
			t.Fatal(err)
		}
		rows := make([]row, 1)
		err = readMonth(buf.Bytes(), "fixture.zip", rows, 0, time.Unix(0, 0))
		if (err == nil) != tc.ok || rows[0][0] != 0 {
			t.Fatal(tc.csv, err, rows)
		}
	}
}

func TestNoFutureQuotesOrEmptyMinuteTransactions(t *testing.T) {
	for _, tc := range []struct {
		rows []row
		want float64
	}{
		{[]row{{5}, {0}, {10}}, 20}, // holding is possible through silence
		{[]row{{0}, {5}, {1}}, 10},  // no purchase at the first missing observation
		{[]row{{5, 10}, {10, 5}, {10, 10}}, 40},
		{[]row{{5, 10}, {0, 5}, {10, 10}}, 20}, // cannot sell the first asset in time to rotate
		{[]row{{}, {}, {}}, 10},
	} {
		got := ceiling(tc.rows)
		if got < tc.want || got > tc.want+1e-10 {
			t.Fatalf("got %g, expected upper near %g", got, tc.want)
		}
	}
}

func TestRoundingAndCoverage(t *testing.T) {
	rows := make([]row, 242)
	exact := big.NewRat(10, 1)
	for i := range rows {
		rows[i] = row{101, 103, 101, 103}
		if i%2 == 1 {
			rows[i] = row{103, 101, 103, 101}
		}
		if i > 0 {
			exact.Mul(exact, big.NewRat(103, 101))
		}
	}
	got := ceiling(rows)
	if new(big.Rat).SetFloat64(got).Cmp(exact) < 0 {
		t.Fatal("inward rounding")
	}
	rows[0][1] = 0
	a := measure(rows)
	if a.All.Windows != 2 || a.Complete.Windows != 1 || a.Complete.End != 241 || math.Abs(a.All.Max-a.Complete.Max) > 1e-9 {
		t.Fatal(a)
	}
}

func TestTickValidation(t *testing.T) {
	for _, s := range []string{"NaN", "-1", "0", "0.000000001", "1e10", "90071993.00", "0.a", "1.2.3"} {
		if _, err := ticks(s); err == nil {
			t.Fatalf("invalid tick %q", s)
		}
	}
	if n, e := ticks("12.00000002"); e != nil || n != 1200000002 {
		t.Fatal(n, e)
	}
}

func TestExtendedWindowClockAndThreshold(t *testing.T) {
	var s sample
	s.add(10, 18000)
	s.add(11, 18001)
	if s.AtLeastTargetUpper != 2 || s.OverTargetUpper != 1 {
		t.Fatal(s)
	}
	rows := make([]row, 1442)
	for i := range rows {
		rows[i] = row{10, 10, 10, 10}
	}
	rows[0][0] = 0
	rows[1441][1] = 20
	got := measureWidth(rows, 1440)
	if got.All.Windows != 2 || got.Complete.Windows != 1 || got.All.End != 1441 ||
		got.All.Max < 20 || got.All.Max > 20.000000001 {
		t.Fatal(got)
	}
	if measureWidth(rows[:1440], 1440).All.Windows != 0 {
		t.Fatal("counted an incomplete day")
	}
}

func TestMicrosecondBoundaryAndSilence(t *testing.T) {
	for _, tc := range []struct {
		end   string
		valid bool
	}{{"59999999", true}, {"59999", false}, {"60000000", false}} {
		var buf bytes.Buffer
		z := zip.NewWriter(&buf)
		w, err := z.Create("test.csv")
		if err != nil {
			t.Fatal(err)
		}
		if _, err := w.Write([]byte("0,1,1,1,1,1," + tc.end + ",1,1,1,1,0\n")); err != nil {
			t.Fatal(err)
		}
		if err := z.Close(); err != nil {
			t.Fatal(err)
		}
		err = readScaled(buf.Bytes(), "test.zip", make([]row, 1), 0, time.Unix(0, 0), 1000000)
		if (err == nil) != tc.valid {
			t.Fatal(tc, err)
		}
	}
}
