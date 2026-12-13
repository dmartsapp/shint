//go:build windows

package clock

import (
	"time"
	"unsafe"

	"golang.org/x/sys/windows"
)

var (
	kernel32 = windows.NewLazySystemDLL("kernel32.dll")
	qpc      = kernel32.NewProc("QueryPerformanceCounter")
	qpf      = kernel32.NewProc("QueryPerformanceFrequency")
	freq     int64
	base     = time.Now()
)

func init() {
	if qpf.Find() != nil || qpc.Find() != nil {
		return
	}
	var f int64
	if r, _, _ := qpf.Call(uintptr(unsafe.Pointer(&f))); r != 0 && f > 0 {
		freq = f
	}
}

// Now reads the clock, in nanoseconds from an arbitrary start: the
// performance counter, or Go's clock where there is none (never, since
// Windows XP).
func Now() Stamp {
	if freq == 0 {
		return Stamp(time.Since(base))
	}
	var c int64
	_, _, _ = qpc.Call(uintptr(unsafe.Pointer(&c)))
	// c*1e9 would overflow after about 15 minutes of a 10 MHz counter.
	return Stamp(c/freq*int64(time.Second) + c%freq*int64(time.Second)/freq)
}
