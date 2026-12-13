//go:build darwin || freebsd || netbsd || openbsd

package disk

import "bytes"

// memoryFS names the filesystem dir is on when it lives in memory, or is "".
func memoryFS(dir string) string {
	name, ok := fsTypeName(dir)
	if !ok {
		return ""
	}
	if i := bytes.IndexByte(name, 0); i >= 0 {
		name = name[:i]
	}
	switch string(name) {
	case "tmpfs", "mfs":
		return string(name)
	}
	return ""
}
