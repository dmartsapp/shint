//go:build !linux && !windows && !darwin && !dragonfly && !freebsd && !netbsd && !openbsd

package ip

import (
	"errors"

	"github.com/dmartsapp/shint/v4/lib"
)

// RoutesAvailable says whether ip route works in this build: it reads the
// routing tables of Linux, macOS, the BSDs and Windows so far, so shint does
// not offer it here (#151).
func RoutesAvailable() error {
	return errors.New("ip route is not in the " + lib.SystemName() + " build yet: it works on Linux, macOS, the BSDs and Windows")
}

// platformRoutes is never reached here - main does not run ip route where it
// is not available - but iproute.go needs one.
func platformRoutes() ([]sysRoute, error) {
	return nil, RoutesAvailable()
}
