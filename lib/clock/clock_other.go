//go:build !windows

package clock

import "time"

var base = time.Now()

// Now reads the clock, in nanoseconds from an arbitrary start.
func Now() Stamp { return Stamp(time.Since(base)) }

// Wall is the time of day: time.Now, which is already fine here.
func Wall() time.Time { return time.Now() }
