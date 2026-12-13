//go:build !linux && !darwin && !freebsd && !netbsd && !openbsd && !solaris

package disk

// fsType: this system's filesystems are not told apart.
func fsType(string) string { return "" }
