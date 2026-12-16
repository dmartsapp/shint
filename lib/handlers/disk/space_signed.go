//go:build linux || darwin || freebsd || aix || openbsd

package disk

// nonNegative is a count of free blocks as uint64. Some systems keep it signed
// (FreeBSD, OpenBSD), and a negative count - more blocks reserved than free -
// is no room at all.
func nonNegative(v int64) uint64 {
	if v < 0 {
		return 0
	}
	return uint64(v)
}
