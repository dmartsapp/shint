//go:build !linux && !darwin && !freebsd && !netbsd && !openbsd && !solaris

package disk

// memoryFS: this system's filesystems in memory, if any, are not recognised.
func memoryFS(string) string { return "" }
