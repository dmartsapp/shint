package disk

import "golang.org/x/sys/unix"

func space(dir string) (free, total uint64, err error) {
	var s unix.Statfs_t
	if err := unix.Statfs(dir, &s); err != nil {
		return 0, 0, err
	}
	return nonNegative(s.F_bavail) * uint64(s.F_bsize), s.F_blocks * uint64(s.F_bsize), nil
}
