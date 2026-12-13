//go:build !windows

package clock

import "time"

var base = time.Now()

// Now reads the clock, in nanoseconds from an arbitrary start.
func Now() Stamp { return Stamp(time.Since(base)) }
