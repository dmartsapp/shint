package disk

import "golang.org/x/sys/unix"

// fsType names the filesystem dir is on when it changes what a run measures
// (see fsWarning), or is "". Solaris and illumos keep /tmp on tmpfs, in memory
// and swap, and most of everything else on ZFS.
func fsType(dir string) string {
	var s unix.Statvfs_t
	if unix.Statvfs(dir, &s) != nil {
		return ""
	}
	var name []byte
	for _, c := range s.Basetype {
		if c == 0 {
			break
		}
		name = append(name, byte(c))
	}
	switch string(name) {
	case "tmpfs", "zfs":
		return string(name)
	}
	return ""
}
