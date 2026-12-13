//go:build !windows && !linux && !darwin && !freebsd && !aix && !openbsd && !netbsd && !solaris

package disk

import "errors"

func space(string) (free, total uint64, err error) {
	return 0, 0, errors.New("this system's free space cannot be read")
}
