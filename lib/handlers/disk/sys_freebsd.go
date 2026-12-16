package disk

import (
	"os"
	"syscall"
	"unsafe"

	"golang.org/x/sys/unix"
)

func openFile(path string, create bool) (*os.File, bool, string, error) {
	return openWith(path, create, unix.O_DIRECT, "the filesystem refused direct I/O (O_DIRECT)")
}

// deviceInfo: a disk's size (DIOCGMEDIASIZE) and sector size (DIOCGSECTORSIZE);
// FreeBSD's disks are character devices, which do not answer a seek to the end.
func deviceInfo(f *os.File) (size int64, logical int, err error) {
	fd := f.Fd()
	logical, _ = unix.IoctlGetInt(int(fd), unix.DIOCGSECTORSIZE)
	if _, _, e := syscall.Syscall(syscall.SYS_IOCTL, fd, uintptr(unix.DIOCGMEDIASIZE), uintptr(unsafe.Pointer(&size))); e != 0 { //nolint:gosec // G103: a pointer to a local, for the call to fill
		size = seekSize(f)
	}
	return size, logical, nil
}
