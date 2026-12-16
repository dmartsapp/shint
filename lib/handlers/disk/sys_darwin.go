package disk

import (
	"os"
	"syscall"
	"unsafe"

	"golang.org/x/sys/unix"
)

// macOS has no O_DIRECT: F_NOCACHE on the open file keeps its I/O out of the
// unified buffer cache.
func openFile(path string, create bool) (*os.File, bool, string, error) {
	f, _, _, err := openWith(path, create, 0, "")
	if err != nil {
		return nil, false, "", err
	}
	if _, err := unix.FcntlInt(f.Fd(), unix.F_NOCACHE, 1); err != nil {
		return f, false, "F_NOCACHE was refused (" + err.Error() + ")", nil
	}
	return f, true, "", nil
}

// <sys/disk.h>: _IOR('d', 24, uint32_t) and _IOR('d', 25, uint64_t).
const (
	dkiocGetBlockSize  = 0x40046418
	dkiocGetBlockCount = 0x40086419
)

// deviceInfo: a disk's block size and count - /dev/rdiskN is a character device,
// which does not answer a seek to the end.
func deviceInfo(f *os.File) (size int64, logical int, err error) {
	fd := f.Fd()
	var bs uint32
	var count uint64
	if _, _, e := syscall.Syscall(syscall.SYS_IOCTL, fd, dkiocGetBlockSize, uintptr(unsafe.Pointer(&bs))); e != 0 { //nolint:gosec // G103: a pointer to a local, for the call to fill
		return seekSize(f), 0, nil
	}
	if _, _, e := syscall.Syscall(syscall.SYS_IOCTL, fd, dkiocGetBlockCount, uintptr(unsafe.Pointer(&count))); e != 0 { //nolint:gosec // G103: a pointer to a local, for the call to fill
		return seekSize(f), int(bs), nil
	}
	return int64(count) * int64(bs), int(bs), nil
}
