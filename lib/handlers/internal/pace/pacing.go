package pace

import (
	"context"
	"crypto/rand"
	"math/big"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
)

// maxInFlightAttempts is the most attempts telnet, web and udp run at once (nmap
// has its own bound, maxConcurrentPortScans, of the same size): each one holds a
// socket, and --count 3000 --delay 0 would otherwise open three thousand.
const maxInFlightAttempts = 500

// Slots bounds how many attempts run at the same time. The launcher takes a
// slot before it starts an attempt and the attempt gives it back when it ends, so
// with --delay 0 the surplus simply waits its turn; lib.InFlightLimit lowers the
// bound where the process may open few files.
type Slots chan struct{}

func NewSlots() Slots {
	return make(Slots, lib.InFlightLimit(maxInFlightAttempts))
}

// acquire waits for a free slot, and reports false if Ctrl+C came first.
func (s Slots) Acquire(ctx context.Context) bool {
	select {
	case s <- struct{}{}:
		return true
	case <-ctx.Done():
		return false
	}
}

func (s Slots) Release() { <-s }

// Delay is how long to pause before an attempt: --delay milliseconds,
// or with --throttle a random 0-10 seconds instead, to imitate uneven traffic.
// Like every command, it is applied before each attempt, including the first
// (see "Flags shared by every command" in docs/src/usage.md).
func Delay(delayMs int, throttle bool) time.Duration {
	if throttle {
		n, err := rand.Int(rand.Reader, big.NewInt(10000))
		if err == nil {
			return time.Duration(n.Int64()) * time.Millisecond
		}
	}
	return time.Duration(delayMs) * time.Millisecond
}

// Pacing is how go-net paces a run of telnet, udp or web attempts (#86): its
// Checker's or Prober's FromEnd, Interval and Jitter.
type Pacing struct {
	FromEnd  bool
	Interval time.Duration
	Jitter   time.Duration
}

// Of is the pacing for --delay and --throttle. --delay 0 runs the attempts at
// once, as many as the in-flight limit allows: a load test. Any other delay
// runs them strictly one at a time, each starting --delay milliseconds after
// the previous one ended, so they never overlap however slow the target: a
// probe. --throttle is one at a time too, each wait a random 0-10 seconds. The
// first attempt starts at once.
func Of(delayMs int, throttle bool) Pacing {
	switch {
	case throttle:
		return Pacing{FromEnd: true, Interval: -1, Jitter: 10 * time.Second}
	case delayMs == 0:
		return Pacing{Interval: -1} // go-net reads 0 as its 1 second default
	default:
		return Pacing{FromEnd: true, Interval: time.Duration(delayMs) * time.Millisecond}
	}
}

// MaxInFlight is the most attempts a run with --delay 0 has waiting at once.
func MaxInFlight() int { return lib.InFlightLimit(maxInFlightAttempts) }
