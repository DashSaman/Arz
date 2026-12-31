// Independent, offline upper envelope on published Spot minute closes.
// Zero marks mean no trade is possible. They never represent a price.
package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"encoding/csv"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"math/bits"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const pinSHA = "fff57730f97c4196f93599cb91f0574597f385106d04e8e63e48ded45791407f"
const recentSHA = "719bd933afc2583c5e1db4aa2a379fc55ab184ecfbf7a7415a7a0536f1705778"
const width = 240

var start = time.Date(2023, 7, 1, 0, 0, 0, 0, time.UTC)
var names = [...]string{"ADAUSDT", "BNBUSDT", "DOGEUSDT", "XLMUSDT"}

type row [len(names)]float64
type sample struct {
	Windows            int
	Max                float64
	End                int
	OverTargetUpper    int
	AtLeastTargetUpper int `json:",omitempty"`
}
type report struct{ All, Complete sample }

// A purchase and sale less than a minute apart must fall in the same
// or adjacent UTC buckets. Ignore intrabar ordering and exact elapsed time
// to get a generous upper bound, never a claim of achievable execution.
type singleBound struct {
	TradedMinutes, AdjacentPairs int
	LowTicks, HighTicks          uint64
	BuyMinuteUTC, SellMinuteUTC  time.Time
	lastTime                     int64
	lastLow                      uint64
}

func (b *singleBound) addPrint(at int64, low, high uint64) {
	entry, buy := low, at
	if b.TradedMinutes > 0 && at-b.lastTime == 60 {
		b.AdjacentPairs++
		if b.lastLow < low {
			entry, buy = b.lastLow, b.lastTime
		}
	}
	b.TradedMinutes++
	b.lastTime, b.lastLow = at, low
	// Compare high/entry against the best previous rational exactly.
	ah, al := bits.Mul64(high, b.LowTicks)
	bh, bl := bits.Mul64(b.HighTicks, entry)
	if b.LowTicks == 0 || ah > bh || (ah == bh && al > bl) {
		b.LowTicks, b.HighTicks = entry, high
		b.BuyMinuteUTC, b.SellMinuteUTC = time.Unix(buy, 0).UTC(), time.Unix(at, 0).UTC()
	}
}

func ticks(s string) (float64, error) {
	whole, part, _ := strings.Cut(s, ".")
	if whole == "" || len(part) > 8 || strings.Trim(whole+part, "0123456789") != "" {
		return 0, fmt.Errorf("invalid decimal")
	}
	n, e := strconv.ParseUint(whole+part+strings.Repeat("0", 8-len(part)), 10, 53)
	if e != nil || n == 0 {
		return 0, fmt.Errorf("inexact or zero tick")
	}
	return float64(n), nil
}

func pinned(path, expected string) ([]byte, error) {
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() || info.Size() > 8000000 {
		return nil, fmt.Errorf("missing or invalid input")
	}
	data, err := os.ReadFile(path)
	if err != nil || fmt.Sprintf("%x", sha256.Sum256(data)) != expected {
		return nil, fmt.Errorf("digest mismatch")
	}
	return data, nil
}

func readMonth(data []byte, name string, rows []row, asset int, first time.Time) error {
	return readScaled(data, name, rows, asset, first, 1000)
}

func readScaled(data []byte, name string, rows []row, asset int, first time.Time, scale int64) error {
	return readPrices(data, name, rows, asset, first, scale, nil)
}

func readPrices(data []byte, name string, rows []row, asset int, first time.Time, scale int64, bound *singleBound) error {
	if scale != 1000 && scale != 1000000 {
		return fmt.Errorf("unknown source clock")
	}
	z, e := zip.NewReader(bytes.NewReader(data), int64(len(data)))
	if e != nil || len(z.File) != 1 || z.File[0].Name != strings.TrimSuffix(name, ".zip")+".csv" || z.File[0].UncompressedSize64 > 16000000 {
		return fmt.Errorf("invalid archive")
	}
	f, e := z.File[0].Open()
	if e != nil {
		return e
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.FieldsPerRecord = 12
	r.ReuseRecord = true
	for i := range rows {
		fields, e := r.Read()
		if e != nil {
			return e
		}
		opened := (first.Unix() + int64(i)*60) * scale
		if fields[0] != strconv.FormatInt(opened, 10) || fields[6] != strconv.FormatInt(opened+60*scale-1, 10) {
			return fmt.Errorf("time gap or duplicate")
		}
		count, e := strconv.ParseUint(fields[8], 10, 64)
		if e != nil {
			return e
		}
		if count == 0 {
			for _, k := range []int{5, 7, 9, 10} {
				if fields[k] == "" || strings.Trim(fields[k], "0.") != "" || strings.Count(fields[k], ".") > 1 || fields[k][0] == '.' {
					return fmt.Errorf("contradictory zero-trade row")
				}
			}
			continue
		}
		rows[i][asset], e = ticks(fields[4])
		if e != nil {
			return e
		}
		if bound != nil {
			open, e1 := ticks(fields[1])
			high, e2 := ticks(fields[2])
			low, e3 := ticks(fields[3])
			if e1 != nil || e2 != nil || e3 != nil || low > min(open, rows[i][asset]) || high < max(open, rows[i][asset]) {
				return fmt.Errorf("invalid traded range")
			}
			bound.addPrint(opened/scale, uint64(low), uint64(high))
		}
	}
	if _, e = r.Read(); e != io.EOF {
		return fmt.Errorf("extra row or invalid stream")
	}
	return nil
}

func load(root string, recent bool, bounds *[len(names)]singleBound) ([]row, error) {
	first, months, scale := start, 6, int64(1000)
	path, digest := "research/strat01/2026-12-31-scalp-transfer-pins.json", pinSHA
	if recent {
		first, months, scale = time.Date(2026, 9, 1, 0, 0, 0, 0, time.UTC), 3, 1000000
		path, digest = "research/strat01/2026-12-31-scalp-horizons-pins.json", recentSHA
	}
	raw, e := pinned(path, digest)
	if e != nil {
		return nil, e
	}
	var manifest struct{ Files map[string]string }
	if e = json.Unmarshal(raw, &manifest); e != nil {
		return nil, e
	}
	rows := make([]row, int(first.AddDate(0, months, 0).Sub(first)/time.Minute))
	for m := 0; m < months; m++ {
		month := first.AddDate(0, m, 0)
		begin := int(month.Sub(first) / time.Minute)
		end := int(month.AddDate(0, 1, 0).Sub(first) / time.Minute)
		for s, pair := range names {
			name := pair + "-1m-" + month.Format("2006-01") + ".zip"
			data, e := pinned(filepath.Join(root, name), manifest.Files[name])
			if e != nil {
				return nil, fmt.Errorf("%s: %w", name, e)
			}
			var bound *singleBound
			if bounds != nil {
				bound = &bounds[s]
			}
			if e = readPrices(data, name, rows[begin:end], s, month, scale, bound); e != nil {
				return nil, fmt.Errorf("%s: %w", name, e)
			}
		}
	}
	return rows, nil
}

// Track alternative histories, never add them. Sell first, then buy.
// A missing print allows only carrying that asset. Round each operation up.
func ceiling(rows []row) float64 {
	cash := 10.0
	var units row
	for _, prices := range rows {
		for s, p := range prices {
			if p > 0 {
				cash = max(cash, math.Nextafter(units[s]*p, math.Inf(1)))
			}
		}
		for s, p := range prices {
			if p > 0 {
				units[s] = max(units[s], math.Nextafter(cash/p, math.Inf(1)))
			}
		}
	}
	return cash
}

func (s *sample) add(end int, v float64) {
	s.Windows++
	if v > s.Max {
		s.Max, s.End = v, end
	}
	if v > 18000 {
		s.OverTargetUpper++
	}
	if v >= 18000 {
		s.AtLeastTargetUpper++
	}
}

func measure(rows []row) report {
	return measureWidth(rows, width)
}

func measureWidth(rows []row, width int) report {
	var result report
	lastMissing := -1
	for i, prices := range rows {
		for _, p := range prices {
			if p == 0 {
				lastMissing = i
			}
		}
		if i < width {
			continue
		}
		v := ceiling(rows[i-width : i+1])
		result.All.add(i, v)
		if lastMissing < i-width {
			result.Complete.add(i, v)
		}
	}
	return result
}

func main() {
	dual := len(os.Args) == 3 && (os.Args[1] == "--both-2023" || os.Args[1] == "--both-2026")
	single := len(os.Args) == 3 && (os.Args[1] == "--single-2023" || os.Args[1] == "--single-2026")
	if len(os.Args) != 2 && !dual && !single {
		fmt.Fprintln(os.Stderr, "usage: gridbound [--both-2023|--both-2026|--single-2023|--single-2026] ARCHIVES")
		os.Exit(2)
	}
	var bounds *[len(names)]singleBound
	if single {
		bounds = new([len(names)]singleBound)
	}
	rows, e := load(os.Args[len(os.Args)-1], (dual || single) && strings.HasSuffix(os.Args[1], "-2026"), bounds)
	if e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
	var out any
	if single {
		pairs := make(map[string]singleBound)
		for s, name := range names {
			if bounds[s].TradedMinutes == 0 {
				fmt.Fprintln(os.Stderr, "no traded range", name)
				os.Exit(1)
			}
			pairs[name] = bounds[s]
		}
		out = map[string]any{"sample": os.Args[1], "minutes": len(rows), "gross_upper_only": pairs}
	} else {
		out = measure(rows)
		if dual {
			out = map[string]any{"four": out, "day": measureWidth(rows, 1440), "sample": os.Args[1], "minutes": len(rows)}
		}
	}
	if e = json.NewEncoder(os.Stdout).Encode(out); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
