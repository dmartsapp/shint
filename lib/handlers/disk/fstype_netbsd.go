package disk

import "golang.org/x/sys/unix"

func statfsTypeName(dir string) ([]byte, bool) {
	var s unix.Statvfs_t
	if unix.Statvfs(dir, &s) != nil {
		return nil, false
	}
	return s.Fstypename[:], true
}
