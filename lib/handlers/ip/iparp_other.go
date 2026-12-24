//go:build !linux && !windows && !darwin && !dragonfly && !freebsd && !netbsd && !openbsd

package ip

import (
	"errors"

	"github.com/dmartsapp/shint/v4/lib"
)

// NeighboursAvailable says whether ip arp works in this build: it reads the
// neighbour tables of Linux, macOS, the BSDs and Windows so far, so shint does
// not offer it here (#151).
func NeighboursAvailable() error {
	return errors.New("ip arp is not in the " + lib.SystemName() + " build yet: it works on Linux, macOS, the BSDs and Windows")
}

// platformNeighbours is never reached here - main does not run ip arp where it
// is not available - but iparp.go needs one.
func platformNeighbours() ([]sysNeighbour, error) {
	return nil, NeighboursAvailable()
}
