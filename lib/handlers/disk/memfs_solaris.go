package disk

import "golang.org/x/sys/unix"

// memoryFS names the filesystem dir is on when it lives in memory, or is "".
// Solaris and illumos keep /tmp on tmpfs, in memory and swap.
func memoryFS(dir string) string {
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
	if string(name) == "tmpfs" {
		return "tmpfs"
	}
	return ""
}
