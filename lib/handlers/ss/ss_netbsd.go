//go:build netbsd

package ss

import (
	"fmt"
	"math"

	"golang.org/x/sys/unix"

	"github.com/dmartsapp/shint/v4/lib"
)

// NetBSD's sysctl arguments: PCB_ALL, KERN_FILE_BYPID, KERN_PROC_ALL.
const (
	nbPcbAll       = 0
	nbFileByPID    = 2
	nbProcAll      = 0
	nbAllProcesses = -1
	nbMaxRecords   = math.MaxInt32
)

// platformSockets reads NetBSD's socket tables, as its sockstat does: the
// sockets from net.inet.tcp.pcblist, net.inet6.tcp6.pcblist and the UDP
// ones, and the processes holding them from kern.file2, joined on the
// socket's kernel address; names from kern.proc2. Each table is asked for in
// the record size shint knows.
func platformSockets() ([]lib.SSStats, error) {
	var sockets []bsdSocket
	for _, t := range []struct{ name, protocol, family string }{
		{"net.inet.tcp.pcblist", "tcp", "ipv4"},
		{"net.inet6.tcp6.pcblist", "tcp", "ipv6"},
		{"net.inet.udp.pcblist", "udp", "ipv4"},
		{"net.inet6.udp6.pcblist", "udp", "ipv6"},
	} {
		b, err := sysctlTable(t.name, nbPcbAll, 0, nbKinfoPcb, nbMaxRecords)
		if err != nil {
			return nil, err
		}
		got, err := parseNetBSDPcbs(b, t.protocol, t.family)
		if err != nil {
			return nil, err
		}
		sockets = append(sockets, got...)
	}
	b, err := sysctlTable("kern.file2", nbFileByPID, nbAllProcesses, nbKinfoFile, nbMaxRecords)
	if err != nil {
		return nil, err
	}
	owners, err := parseNetBSDFiles(b)
	if err != nil {
		return nil, err
	}
	if b, err = sysctlTable("kern.proc2", nbProcAll, 0, nbKinfoProc2, nbMaxRecords); err != nil {
		return nil, err
	}
	names, err := parseNetBSDProcs(b)
	if err != nil {
		return nil, err
	}
	for so, list := range owners {
		for i, o := range list {
			owners[so][i].name = names[o.pid]
		}
	}
	return bsdJoin(sockets, owners, userName), nil
}

// sysctlTable reads a table, which can grow between asking its size and
// reading it: then it is asked again.
func sysctlTable(name string, args ...int) ([]byte, error) {
	var err error
	for range 5 {
		var b []byte
		if b, err = unix.SysctlRaw(name, args...); err != unix.ENOMEM {
			if err != nil {
				return nil, fmt.Errorf("could not read %s: %w", name, err)
			}
			return b, nil
		}
	}
	return nil, fmt.Errorf("could not read %s: it kept growing while it was read", name)
}
