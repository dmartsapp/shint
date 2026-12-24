//go:build !linux && !windows && !freebsd && !netbsd && !openbsd

package ss

import (
	"errors"
	"runtime"

	"github.com/dmartsapp/shint/v4/lib"
)

// Available says whether ss works in this build: it reads the socket tables
// of Linux, Windows, FreeBSD, NetBSD and OpenBSD so far; macOS (#152), Solaris
// (#113) and illumos (#114) are not done yet, so shint does not offer ss there
// (#151). AIX builds this file too but never asks: the AIX binary has no ss
// command (main_ss.go).
func Available() error {
	issue := map[string]string{"darwin": " (#152)", "solaris": " (#113)", "illumos": " (#114)"}[runtime.GOOS]
	return errors.New("ss is not in the " + lib.SystemName() + " build yet: it works on Linux, Windows, FreeBSD, NetBSD and OpenBSD" + issue)
}

// platformSockets is never reached here - main does not run ss where it is
// not Available - but ss.go needs one.
func platformSockets() ([]lib.SSStats, error) {
	return nil, Available()
}
