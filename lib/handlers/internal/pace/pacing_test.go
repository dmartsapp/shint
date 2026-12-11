package pace

import (
	"context"
	"testing"
	"time"
)

func TestGapFirstAttemptStartsAtOnce(t *testing.T) {
	g := NewGap(300, false)
	ctx := context.Background()
	start := time.Now()
	if !g.Wait(ctx) {
		t.Fatal("first Wait reported a stop")
	}
	if d := time.Since(start); d > 50*time.Millisecond {
		t.Errorf("first Wait took %v, want at once", d)
	}
	start = time.Now()
	if !g.Wait(ctx) {
		t.Fatal("second Wait reported a stop")
	}
	if d := time.Since(start); d < 300*time.Millisecond {
		t.Errorf("second Wait took %v, want the 300 ms delay", d)
	}
}

func TestGapStopsOnCancel(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	g := NewGap(30000, false)
	if !g.Wait(ctx) {
		t.Fatal("first Wait reported a stop")
	}
	time.AfterFunc(50*time.Millisecond, cancel)
	start := time.Now()
	if g.Wait(ctx) {
		t.Error("Wait after cancel reported go")
	}
	if d := time.Since(start); d > time.Second {
		t.Errorf("Wait took %v after cancel, want it cut short", d)
	}
	if NewGap(0, false).Wait(ctx) {
		t.Error("a first Wait on a cancelled context reported go")
	}
}

func TestOf(t *testing.T) {
	for _, c := range []struct {
		delay    int
		throttle bool
		want     Pacing
	}{
		{0, false, Pacing{Interval: -1}},
		{250, false, Pacing{FromEnd: true, Interval: 250 * time.Millisecond}},
		{250, true, Pacing{FromEnd: true, Interval: -1, Jitter: 10 * time.Second}},
	} {
		if got := Of(c.delay, c.throttle); got != c.want {
			t.Errorf("Of(%d, %v) = %+v, want %+v", c.delay, c.throttle, got, c.want)
		}
	}
}
