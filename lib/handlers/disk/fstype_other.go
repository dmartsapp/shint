//go:build !linux && !darwin && !freebsd && !netbsd && !openbsd && !solaris && !windows

package disk

// fsTypeName: this system's filesystem types are not read.
func fsTypeName(string) (string, bool) { return "", false }
