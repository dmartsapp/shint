//go:build netbsd || solaris || aix

package disk

import (
	"os"

	"golang.org/x/sys/unix"
)

func openFile(path string, create bool) (*os.File, bool, string, error) {
	return openWith(path, create, unix.O_DIRECT, "the filesystem refused direct I/O (O_DIRECT)")
}

func deviceInfo(f *os.File) (size int64, logical int, err error) {
	return seekSize(f), 0, nil
}
