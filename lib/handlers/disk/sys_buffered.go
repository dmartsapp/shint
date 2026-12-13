//go:build !windows && !linux && !darwin && !freebsd && !netbsd && !solaris && !aix && !openbsd

package disk

import "os"

// Any other system shint is built for: no direct I/O, and a device's size from a seek.
func openFile(path string, create bool) (*os.File, bool, string, error) {
	return openWith(path, create, 0, "this system has no direct I/O")
}

func deviceInfo(f *os.File) (size int64, logical int, err error) {
	return seekSize(f), 0, nil
}
