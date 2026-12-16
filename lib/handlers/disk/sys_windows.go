package disk

import (
	"errors"
	"os"
	"strings"
	"unsafe"

	"golang.org/x/sys/windows"
)

// isDevicePath: \\.\PhysicalDrive0 and the like, which cannot be stat'ed.
func isDevicePath(path string) bool {
	return strings.HasPrefix(path, `\\.\`) || strings.HasPrefix(path, `//./`)
}

// openFile asks for unbuffered, write-through I/O (FILE_FLAG_NO_BUFFERING |
// FILE_FLAG_WRITE_THROUGH); a filesystem that refuses it gets a buffered file,
// every write then followed by FlushFileBuffers.
func openFile(path string, create bool) (*os.File, bool, string, error) {
	name, err := windows.UTF16PtrFromString(path)
	if err != nil {
		return nil, false, "", err
	}
	access, disposition := uint32(windows.GENERIC_READ), uint32(windows.OPEN_EXISTING)
	if create {
		access |= windows.GENERIC_WRITE
		disposition = windows.CREATE_NEW
	}
	share := uint32(windows.FILE_SHARE_READ | windows.FILE_SHARE_WRITE)
	h, err := windows.CreateFile(name, access, share, nil, disposition, windows.FILE_FLAG_NO_BUFFERING|windows.FILE_FLAG_WRITE_THROUGH, 0)
	if err == nil {
		return os.NewFile(uintptr(h), path), true, "", nil
	}
	if !errors.Is(err, windows.ERROR_INVALID_PARAMETER) {
		return nil, false, "", &os.PathError{Op: "open", Path: path, Err: err}
	}
	if create {
		disposition = windows.OPEN_ALWAYS
	}
	h, err = windows.CreateFile(name, access, share, nil, disposition, windows.FILE_ATTRIBUTE_NORMAL, 0)
	if err != nil {
		return nil, false, "", &os.PathError{Op: "open", Path: path, Err: err}
	}
	return os.NewFile(uintptr(h), path), false, "the filesystem refused unbuffered I/O (FILE_FLAG_NO_BUFFERING)", nil
}

const (
	ioctlDiskGetLengthInfo    = 0x0007405C
	ioctlDiskGetDriveGeometry = 0x00070000
)

// deviceInfo: a disk's length (IOCTL_DISK_GET_LENGTH_INFO) and bytes per sector.
func deviceInfo(f *os.File) (size int64, logical int, err error) {
	h := windows.Handle(f.Fd())
	var n uint32
	if err := windows.DeviceIoControl(h, ioctlDiskGetLengthInfo, nil, 0, (*byte)(unsafe.Pointer(&size)), 8, &n, nil); err != nil { //nolint:gosec // G103: a pointer to a local, for the call to fill
		return 0, 0, err
	}
	var geometry struct {
		Cylinders         int64
		MediaType         uint32
		TracksPerCylinder uint32
		SectorsPerTrack   uint32
		BytesPerSector    uint32
	}
	if windows.DeviceIoControl(h, ioctlDiskGetDriveGeometry, nil, 0, (*byte)(unsafe.Pointer(&geometry)), uint32(unsafe.Sizeof(geometry)), &n, nil) == nil { //nolint:gosec // G103: a pointer to a local, for the call to fill
		logical = int(geometry.BytesPerSector)
	}
	return size, logical, nil
}

func space(dir string) (free, total uint64, err error) {
	name, err := windows.UTF16PtrFromString(dir)
	if err != nil {
		return 0, 0, err
	}
	var all uint64
	if err := windows.GetDiskFreeSpaceEx(name, &free, &total, &all); err != nil {
		return 0, 0, err
	}
	return free, total, nil
}
