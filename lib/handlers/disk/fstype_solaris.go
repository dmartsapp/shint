package disk

import "golang.org/x/sys/unix"

// fsTypeName: the type statvfs gives for the mount dir is on (zfs, ufs, tmpfs, nfs ...).
// Solaris and illumos keep /tmp on tmpfs, in memory and swap.
func fsTypeName(dir string) (string, bool) {
	var s unix.Statvfs_t
	if unix.Statvfs(dir, &s) != nil {
		return "", false
	}
	var name []byte
	for _, c := range s.Basetype {
		if c == 0 {
			break
		}
		name = append(name, byte(c)) //nolint:gosec // G115: a C char, read back as a byte
	}
	return string(name), false
}
