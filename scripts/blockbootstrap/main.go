// Package main evaluates circular bootstrap order statistics for the offline
// Python diagnostic. Inputs are exact integer multiples of one common unit.
// Python supplies seeded random words, converts back to returns and applies gates.
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/big"
	"math/bits"
	"os"
	"sort"
)

type request struct {
	Values []big.Int
	Block  int
	Reps   int
	Ranks  []int
	Words  []byte `json:"-"` // aligned little-endian words from Random.randbytes
}

// One exact rolling sum for every possible circular start. big.Int keeps
// cancellation and overflow independent of partial block boundaries.
func windows(values []big.Int, size int) []big.Int {
	n := len(values)
	sums := make([]big.Int, n)
	for i := 0; i < size; i++ {
		sums[0].Add(&sums[0], &values[i])
	}
	for i := 1; i < n; i++ {
		sums[i].Sub(&sums[i-1], &values[i-1])
		sums[i].Add(&sums[i], &values[(i+size-1)%n])
	}
	return sums
}

func bounds(r request) ([]*big.Int, error) {
	n := len(r.Values)
	if n > 65536 || r.Block < 2 || r.Block > n || r.Reps < 1 || r.Reps > 1000000 || len(r.Ranks) == 0 {
		return nil, errors.New("invalid sample dimensions")
	}
	for _, rank := range r.Ranks {
		if rank < 0 || rank >= r.Reps {
			return nil, errors.New("rank out of range")
		}
	}
	blocks := (n + r.Block - 1) / r.Block
	if len(r.Words)%4 != 0 || int64(len(r.Words)/4) < int64(blocks)*int64(r.Reps) {
		return nil, errors.New("invalid random stream length")
	}
	shift := 32 - bits.Len(uint(n))
	full := windows(r.Values, r.Block)
	last := full
	if tail := n % r.Block; tail != 0 {
		last = windows(r.Values, tail)
	}
	totals := make([]big.Int, r.Reps)
	for i := range totals {
		for j := 0; j < blocks; j++ {
			// Match CPython randrange(n), including rejection for powers of two.
			start := n
			for start >= n {
				if len(r.Words) < 4 {
					return nil, errors.New("random stream exhausted")
				}
				start = int(binary.LittleEndian.Uint32(r.Words) >> shift)
				r.Words = r.Words[4:]
			}
			table := full
			if j == blocks-1 {
				table = last
			}
			totals[i].Add(&totals[i], &table[start])
		}
	}
	sort.Slice(totals, func(i, j int) bool { return totals[i].Cmp(&totals[j]) < 0 })
	selected := make([]*big.Int, len(r.Ranks))
	for k, rank := range r.Ranks {
		selected[k] = &totals[rank]
	}
	return selected, nil
}

func run() error {
	var r request
	in := bufio.NewReader(io.LimitReader(os.Stdin, (64<<20)+1))
	header, err := in.ReadBytes('\n')
	if err != nil {
		return err
	}
	if err = json.Unmarshal(header, &r); err != nil {
		return err
	}
	r.Words, err = io.ReadAll(in)
	if err != nil {
		return err
	}
	if len(header)+len(r.Words) > 64<<20 {
		return errors.New("request too large")
	}
	sums, err := bounds(r)
	if err != nil {
		return err
	}
	return json.NewEncoder(os.Stdout).Encode(map[string]any{"version": 2, "totals": sums})
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
