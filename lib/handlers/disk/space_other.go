//go:build !windows && !linux && !darwin && !freebsd && !aix && !openbsd && !netbsd && !solaris

package disk

import (
	"errors"

	"github.com/dmartsapp/shint/v4/lib"
)

// Available says whether disk works in this build. It refuses a run that
// would leave a filesystem less than 10% free, so it needs to read the free
// space, which it cannot here: shint does not offer disk (#151).
func Available() error {
	return errors.New("disk is not in the " + lib.SystemName() + " build: shint cannot read a filesystem's free space here")
}

func space(string) (free, total uint64, err error) {
	return 0, 0, Available()
}
