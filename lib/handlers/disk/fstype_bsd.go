//go:build darwin || freebsd || netbsd || openbsd

package disk

import "bytes"

// fsType names the filesystem dir is on when it changes what a run measures
// (see fsWarning), or is "".
func fsType(dir string) string {
	name, ok := fsTypeName(dir)
	if !ok {
		return ""
	}
	if i := bytes.IndexByte(name, 0); i >= 0 {
		name = name[:i]
	}
	switch string(name) {
	case "tmpfs", "mfs", "zfs":
		return string(name)
	}
	return ""
}
