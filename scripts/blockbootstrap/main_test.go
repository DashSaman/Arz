package main

import (
	"math/big"
	"testing"
)

func example() request {
	// Four observations, one full block plus a tail. Both samples wrap.
	v := make([]big.Int, 4)
	for i, x := range []int64{2, -4, 9, 8} {
		v[i].SetInt64(x)
	}
	// CPython draws the top three bits for n=4. Reject 4 and 7 before
	// selecting the first valid offset 3.
	return request{Values: v, Block: 3, Reps: 2, Ranks: []int{1, 0},
		Words: []byte{0, 0, 0, 128, 0, 0, 0, 224, 0, 0, 0, 96, 0, 0, 0, 64, 0, 0, 0, 64, 0, 0, 0, 96}}
}

func TestWrappingAndRanks(t *testing.T) {
	got, err := bounds(example())
	if err != nil || len(got) != 2 || got[0].String() != "27" || got[1].String() != "15" {
		t.Fatalf("got %v, %v", got, err)
	}
}

func TestRejectMalformedStreams(t *testing.T) {
	for _, mutate := range []func(*request){
		func(r *request) { r.Words = r.Words[:len(r.Words)-4] },
		func(r *request) { r.Words = r.Words[1:] },
		func(r *request) { r.Ranks[0] = 2 },
		func(r *request) { r.Block = 0 },
		func(r *request) { r.Reps = -1 },
		func(r *request) { r.Values = nil },
	} {
		r := example()
		mutate(&r)
		if _, err := bounds(r); err == nil {
			t.Fatal("accepted invalid request")
		}
	}
}
