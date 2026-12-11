package pace

import (
	"context"
	"crypto/rand"
	"math/big"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
)

// maxInFlightAttempts is the most attempts telnet, web and udp run at once with
// --delay 0 (nmap has its own bound, maxConcurrentPortScans, of the same size):
// each one holds a socket, and --count 3000 --delay 0 would otherwise open
// three thousand.
const maxInFlightAttempts = 500

// Delay is how long to pause between two attempts: --delay milliseconds,
// or with --throttle a random 0-10 seconds instead, to imitate uneven traffic.
func Delay(delayMs int, throttle bool) time.Duration {
	if throttle {
		n, err := rand.Int(rand.Reader, big.NewInt(10000))
		if err == nil {
			return time.Duration(n.Int64()) * time.Millisecond
		}
	}
	return time.Duration(delayMs) * time.Millisecond
}

// Gap paces a run that does its attempts one at a time in its own loop (tls,
// ntp, rdns, dns, wol): no wait before the first attempt, then Delay before
// each next one, so it runs from the end of the previous attempt - the way
// go-net paces telnet, web and udp with any --delay but 0.
type Gap struct {
	delayMs  int
	throttle bool
	started  bool
}

// NewGap is the Gap for --delay and --throttle.
func NewGap(delayMs int, throttle bool) *Gap {
	return &Gap{delayMs: delayMs, throttle: throttle}
}

// Wait returns once the next attempt may start: at once for the first, after
// Delay for every later one. It reports false, without waiting further, once
// ctx is done (Ctrl+C): the run should stop.
func (g *Gap) Wait(ctx context.Context) bool {
	if ctx.Err() != nil {
		return false
	}
	if !g.started {
		g.started = true
		return true
	}
	return Pause(ctx, Delay(g.delayMs, g.throttle))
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
