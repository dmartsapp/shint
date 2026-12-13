//go:build freebsd

package ss

import (
	"fmt"
	"os"

	"golang.org/x/sys/unix"

	"github.com/dmartsapp/shint/v4/lib"
)

func init() { platformWarnings = freebsdWarnings }

// platformSockets reads FreeBSD's socket tables, as its sockstat does: the
// sockets from net.inet.tcp.pcblist and net.inet.udp.pcblist (IPv6 too), and
// the processes holding them from kern.file, joined on the socket's kernel
// address. Any user may read them; what is listed is what the user may see
// (security.bsd.see_other_uids).
func platformSockets() ([]lib.SSStats, error) {
	var sockets []bsdSocket
	for _, protocol := range []string{"tcp", "udp"} {
		b, err := sysctlTable("net.inet." + protocol + ".pcblist")
		if err != nil {
			return nil, err
		}
		got, err := parseFreeBSDPcbs(b, protocol)
		if err != nil {
			return nil, err
		}
		sockets = append(sockets, got...)
	}
	b, err := sysctlTable("kern.file")
	if err != nil {
		return nil, err
	}
	owners, err := parseFreeBSDFiles(b)
	if err != nil {
		return nil, err
	}
	names := map[int]string{}
	for so, list := range owners {
		for i, o := range list {
			name, seen := names[o.pid]
			if !seen {
				pb, err := unix.SysctlRaw("kern.proc.pid", o.pid)
				if err == nil {
					if name, err = parseFreeBSDProc(pb); err != nil {
						return nil, err
					}
				}
				names[o.pid] = name
			}
			owners[so][i].name = name
		}
	}
	return bsdJoin(sockets, owners, userName), nil
}

// freebsdWarnings says when other users' sockets are left out.
func freebsdWarnings() []string {
	if os.Geteuid() == 0 {
		return nil
	}
	if v, err := unix.SysctlUint32("security.bsd.see_other_uids"); err == nil && v == 0 {
		return []string{"security.bsd.see_other_uids is 0, so other users' sockets are not listed at all; run as root to see them"}
	}
	return nil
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
