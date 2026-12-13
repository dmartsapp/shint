// Package clock times short intervals - one disk I/O, one round trip - as
// finely as the system can.
//
// Go's own monotonic clock is that fine on Linux, macOS, the BSDs, Solaris and
// AIX. On Windows it is not: it moves with the system's clock interrupt, every
// 0.5 to 15.6 ms, so an I/O that took 100 µs measures as 0 or as a whole tick.
// There, this package reads the performance counter instead
// (QueryPerformanceCounter, 100 ns or finer). Go's time of day on Windows is
// just as coarse, so Wall reads the precise system time there.
package clock

import "time"

// Stamp is a reading of the clock. Only the difference of two stamps means
// anything.
type Stamp int64

// Since is the time from s to now.
func Since(s Stamp) time.Duration { return time.Duration(Now() - s) }

// Sub is the time from s to t.
func (t Stamp) Sub(s Stamp) time.Duration { return time.Duration(t - s) }
