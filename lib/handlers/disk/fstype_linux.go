package disk

import "golang.org/x/sys/unix"

// zfsSuperMagic is OpenZFS's statfs type on Linux (not in x/sys/unix).
const zfsSuperMagic = 0x2fc12fc1

// fsType names the filesystem dir is on when it changes what a run measures
// (see fsWarning), or is "". Linux 6.6 and later accept O_DIRECT on tmpfs and
// do nothing with it, so the run cannot tell from its I/O that no disk is there.
func fsType(dir string) string {
	var s unix.Statfs_t
	if unix.Statfs(dir, &s) != nil {
		return ""
	}
	switch uint32(s.Type) {
	case unix.TMPFS_MAGIC:
		return "tmpfs"
	case unix.RAMFS_MAGIC:
		return "ramfs"
	case zfsSuperMagic:
		return "zfs"
	}
	return ""
}
