package clock

import (
	"testing"
	"time"
)

var sink uint64

// work is a fixed amount of computing, tens of microseconds: timed by its
// size, not by a clock, so a coarse clock cannot stretch it to a tick.
func work() {
	x := sink
	for i := uint64(0); i < 100_000; i++ {
		x = x*6364136223846793005 + i
	}
	sink = x
}

// Tens of microseconds of work must never measure as 0, as most would by
// Go's own clock on Windows - the bug this package exists for.
func TestTimesShortIntervals(t *testing.T) {
	zero := 0
	for i := 0; i < 50; i++ {
		s := Now()
		work()
		if Since(s) <= 0 {
			zero++
		}
	}
	if zero > 0 {
		t.Errorf("%d of 50 intervals of tens of microseconds measured as 0", zero)
	}
}

func TestKeepsTime(t *testing.T) {
	s, w := Now(), time.Now()
	time.Sleep(20 * time.Millisecond)
	got, want := Since(s), time.Since(w)
	if got < want-5*time.Millisecond || got > want+5*time.Millisecond {
		t.Errorf("the clock measured %s while Go's measured %s", got, want)
	}
	if e := Now(); e.Sub(s) < got {
		t.Errorf("the clock went back: %s after %s", e.Sub(s), got)
	}
}

// Wall tells the same time of day as Go's clock, to within that clock's
// coarseness on Windows.
func TestWallIsTimeOfDay(t *testing.T) {
	w, n := Wall(), time.Now()
	if d := w.Sub(n); d < -20*time.Millisecond || d > 20*time.Millisecond {
		t.Fatalf("Wall() = %v, time.Now() = %v: %v apart", w, n, d)
	}
}
