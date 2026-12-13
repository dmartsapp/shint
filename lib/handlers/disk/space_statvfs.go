//go:build netbsd || solaris

package disk

import "golang.org/x/sys/unix"

func space(dir string) (free, total uint64, err error) {
	var s unix.Statvfs_t
	if err := unix.Statvfs(dir, &s); err != nil {
		return 0, 0, err
	}
	return uint64(s.Bavail) * uint64(s.Frsize), uint64(s.Blocks) * uint64(s.Frsize), nil
}
