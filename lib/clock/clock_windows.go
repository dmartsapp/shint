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
	precise  = windows.LoadGetSystemTimePreciseAsFileTime() == nil // Windows 8 and later
)

func init() {
	if qpf.Find() != nil || qpc.Find() != nil {
		return
	}
	var f int64
	if r, _, _ := qpf.Call(uintptr(unsafe.Pointer(&f))); r != 0 && f > 0 { //nolint:gosec // G103: a pointer to a local, for the call to fill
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
	_, _, _ = qpc.Call(uintptr(unsafe.Pointer(&c))) //nolint:gosec // G103: a pointer to a local, for the call to fill
	// c*1e9 would overflow after about 15 minutes of a 10 MHz counter.
	return Stamp(c/freq*int64(time.Second) + c%freq*int64(time.Second)/freq)
}

// Wall is the time of day, to 100 ns: GetSystemTimePreciseAsFileTime, or
// time.Now (as coarse as the clock interrupt) before Windows 8. It carries no
// monotonic reading, so use Now and Since for the time between two events.
func Wall() time.Time {
	if !precise {
		return time.Now()
	}
	var ft windows.Filetime
	windows.GetSystemTimePreciseAsFileTime(&ft)
	return time.Unix(0, ft.Nanoseconds())
}
