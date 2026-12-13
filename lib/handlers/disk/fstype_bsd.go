//go:build darwin || freebsd || netbsd || openbsd

package disk

import "bytes"

// fsTypeName: the type the kernel gives for the mount dir is on (apfs, ufs, zfs, nfs,
// smbfs, tmpfs ...).
func fsTypeName(dir string) (string, bool) {
	name, ok := statfsTypeName(dir)
	if !ok {
		return "", false
	}
	if i := bytes.IndexByte(name, 0); i >= 0 {
		name = name[:i]
	}
	return string(name), false
}
