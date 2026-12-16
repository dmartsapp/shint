//go:build linux || darwin || freebsd || aix

package disk

import "golang.org/x/sys/unix"

// space: the bytes free to an unprivileged user, and the filesystem's size.
func space(dir string) (free, total uint64, err error) {
	var s unix.Statfs_t
	if err := unix.Statfs(dir, &s); err != nil {
		return 0, 0, err
	}
	return nonNegative(int64(s.Bavail)) * uint64(s.Bsize), uint64(s.Blocks) * uint64(s.Bsize), nil //nolint:gosec // G115: block counts and sizes, signed on some systems, far below 2^63
}
