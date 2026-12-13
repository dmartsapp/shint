//go:build darwin || freebsd

package disk

import "golang.org/x/sys/unix"

func statfsTypeName(dir string) ([]byte, bool) {
	var s unix.Statfs_t
	if unix.Statfs(dir, &s) != nil {
		return nil, false
	}
	return s.Fstypename[:], true
}
