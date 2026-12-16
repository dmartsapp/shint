//go:build !windows

package disk

import (
	"errors"
	"io"
	"os"
	"syscall"
)

// isDevicePath: on Unix-like systems a device is known by its file mode.
func isDevicePath(string) bool { return false }

// openWith opens path for disk's I/O with the system's direct-I/O open flag
// (0 where there is none). create: a directory run's own file, made new, read
// and written; otherwise a device, opened read only. When the filesystem refuses
// direct I/O (tmpfs refuses O_DIRECT with EINVAL), the file is opened buffered
// and refused says why - every write is then followed by fsync.
func openWith(path string, create bool, directFlag int, refused string) (f *os.File, direct bool, note string, err error) {
	flag := os.O_RDONLY
	if create {
		flag = os.O_RDWR | os.O_CREATE | os.O_EXCL
	}
	if directFlag != 0 {
		f, err = os.OpenFile(path, flag|directFlag, 0o600) //nolint:gosec // G304: the target the user named
		if err == nil {
			return f, true, "", nil
		}
		if !errors.Is(err, syscall.EINVAL) {
			return nil, false, "", err
		}
		if create {
			flag = os.O_RDWR | os.O_CREATE | os.O_TRUNC // the refused open may already have made it
		}
	}
	f, err = os.OpenFile(path, flag, 0o600) //nolint:gosec // G304: the target the user named
	if err != nil {
		return nil, false, "", err
	}
	return f, false, refused, nil
}

// seekSize is a device's size from seeking to its end - what Linux and the BSDs'
// block devices answer; 0 when the system does not say.
func seekSize(f *os.File) int64 {
	end, err := f.Seek(0, io.SeekEnd)
	if err != nil {
		return 0
	}
	_, _ = f.Seek(0, io.SeekStart)
	return end
}
