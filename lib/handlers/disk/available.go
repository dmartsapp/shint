//go:build windows || linux || darwin || freebsd || aix || openbsd || netbsd || solaris

package disk

// Available says whether disk works in this build: here it does. A device
// still needs the right to open it, which a run checks before any work.
func Available() error { return nil }
