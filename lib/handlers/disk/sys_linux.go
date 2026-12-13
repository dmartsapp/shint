package disk

import (
	"os"

	"golang.org/x/sys/unix"
)

func openFile(path string, create bool) (*os.File, bool, string, error) {
	return openWith(path, create, unix.O_DIRECT, "the filesystem refused direct I/O (O_DIRECT)")
}

// deviceInfo: the size and logical block size (BLKSSZGET) of a block device.
func deviceInfo(f *os.File) (size int64, logical int, err error) {
	logical, _ = unix.IoctlGetInt(int(f.Fd()), unix.BLKSSZGET)
	return seekSize(f), logical, nil
}
