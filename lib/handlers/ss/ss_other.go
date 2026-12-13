//go:build !linux && !windows && !freebsd && !netbsd && !openbsd

package ss

import (
	"fmt"
	"runtime"

	"github.com/dmartsapp/shint/v4/lib"
)

// platformSockets: ss reads the socket tables of Linux, Windows, FreeBSD,
// NetBSD and OpenBSD so far; macOS, Solaris and illumos (#113, #114) are not
// done yet. AIX builds this file too but never reaches it: the AIX binary has
// no ss command (main_ss.go).
func platformSockets() ([]lib.SSStats, error) {
	return nil, fmt.Errorf("ss is not supported on %s yet: it reads the socket tables of Linux, Windows, FreeBSD, NetBSD and OpenBSD", runtime.GOOS)
}
