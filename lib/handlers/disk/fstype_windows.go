package disk

import (
	"path/filepath"

	"golang.org/x/sys/windows"
)

// fsTypeName: the file system of the volume dir is on (NTFS, ReFS, FAT32 ...), and whether
// that volume is a network drive or share (\\server\share, a mapped drive).
func fsTypeName(dir string) (string, bool) {
	abs, err := filepath.Abs(dir)
	if err != nil {
		return "", false
	}
	p, err := windows.UTF16PtrFromString(abs)
	if err != nil {
		return "", false
	}
	root := make([]uint16, windows.MAX_PATH+1)
	if windows.GetVolumePathName(p, &root[0], uint32(len(root))) != nil { //nolint:gosec // G115: MAX_PATH+1
		return "", false
	}
	remote := windows.GetDriveType(&root[0]) == windows.DRIVE_REMOTE
	name := make([]uint16, windows.MAX_PATH+1)
	if windows.GetVolumeInformation(&root[0], nil, 0, nil, nil, nil, &name[0], uint32(len(name))) != nil { //nolint:gosec // G115: MAX_PATH+1
		return "", remote
	}
	return windows.UTF16ToString(name), remote
}
