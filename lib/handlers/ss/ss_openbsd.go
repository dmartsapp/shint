//go:build openbsd

package ss

import (
	"fmt"
	"math"

	"golang.org/x/sys/unix"

	"github.com/dmartsapp/shint/v4/lib"
)

// OpenBSD's sysctl arguments: KERN_FILE_BYFILE of DTYPE_SOCKET, and
// KERN_FILE_BYPID of every process.
const (
	obFileByFile   = 1
	obDtypeSocket  = 2
	obFileByPID    = 2
	obAllProcesses = -1
	obMaxRecords   = math.MaxInt32
)

// platformSockets reads OpenBSD's kern.file twice, as its netstat and fstat
// do: by file, every TCP and UDP socket once, and by process, who holds
// them (parseOpenBSD). Both are asked for in the record size shint knows.
func platformSockets() ([]lib.SSStats, error) {
	sockets, err := kernFile(obFileByFile, obDtypeSocket)
	if err != nil {
		return nil, err
	}
	owners, err := kernFile(obFileByPID, obAllProcesses)
	if err != nil {
		return nil, err
	}
	return parseOpenBSD(sockets, owners, userName)
}

// kernFile reads one view of kern.file, which can grow between asking its
// size and reading it: then it is asked again.
func kernFile(op, arg int) ([]byte, error) {
	var b []byte
	var err error
	for range 5 {
		if b, err = unix.SysctlRaw("kern.file", op, arg, obKinfoFile, obMaxRecords); err != unix.ENOMEM {
			break
		}
	}
	if err != nil {
		return nil, fmt.Errorf("could not read kern.file: %w", err)
	}
	return b, nil
}
