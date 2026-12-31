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
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const pinSHA = "fff57730f97c4196f93599cb91f0574597f385106d04e8e63e48ded45791407f"
const width = 240

var start = time.Date(2023, 7, 1, 0, 0, 0, 0, time.UTC)
var names = [...]string{"ADAUSDT", "BNBUSDT", "DOGEUSDT", "XLMUSDT"}

type row [len(names)]float64
type sample struct {
	Windows         int
	Max             float64
	End             int
	OverTargetUpper int
}
type report struct{ All, Complete sample }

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
		ms := first.UnixMilli() + int64(i)*60000
		if fields[0] != strconv.FormatInt(ms, 10) || fields[6] != strconv.FormatInt(ms+59999, 10) {
			return fmt.Errorf("time gap or duplicate")
		}
		count, e := strconv.ParseUint(fields[8], 10, 64)
		if e != nil {
			return e
		}
		if count == 0 {
			continue
		}
		rows[i][asset], e = ticks(fields[4])
		if e != nil {
			return e
		}
	}
	if _, e = r.Read(); e != io.EOF {
		return fmt.Errorf("extra row or invalid stream")
	}
	return nil
}

func load(root string) ([]row, error) {
	raw, e := pinned("research/strat01/2026-12-31-scalp-transfer-pins.json", pinSHA)
	if e != nil {
		return nil, e
	}
	var manifest struct{ Files map[string]string }
	if e = json.Unmarshal(raw, &manifest); e != nil {
		return nil, e
	}
	rows := make([]row, int(start.AddDate(0, 6, 0).Sub(start)/time.Minute))
	for m := 0; m < 6; m++ {
		month := start.AddDate(0, m, 0)
		begin := int(month.Sub(start) / time.Minute)
		end := int(month.AddDate(0, 1, 0).Sub(start) / time.Minute)
		for s, pair := range names {
			name := pair + "-1m-" + month.Format("2006-01") + ".zip"
			data, e := pinned(filepath.Join(root, name), manifest.Files[name])
			if e != nil {
				return nil, fmt.Errorf("%s: %w", name, e)
			}
			if e = readMonth(data, name, rows[begin:end], s, month); e != nil {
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
}

func measure(rows []row) report {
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
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "expected one private archive directory")
		os.Exit(2)
	}
	rows, e := load(os.Args[1])
	if e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
	out := measure(rows)
	if e = json.NewEncoder(os.Stdout).Encode(out); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
