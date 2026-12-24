package ping

import (
	"errors"
	"runtime"

	"golang.org/x/net/icmp"

	"github.com/dmartsapp/shint/v4/lib"
)

// Available says whether this process can ping here, by trying what a ping
// opens - the unprivileged ICMP datagram socket where the system has one,
// else a raw socket - and closing it at once: nothing is sent. What decides
// it is what the process holds, not who the user is: root, CAP_NET_RAW (from
// root or setcap), a group in Linux's net.ipv4.ping_group_range, an
// elevated Windows token. shint offers ping only when it can (#151); the same
// binary run with sudo may offer it where a normal user's run does not.
func Available() error {
	return available(openAndClose)
}

// openAndClose opens one ICMP socket and closes it.
func openAndClose(network, address string) error {
	c, err := icmp.ListenPacket(network, address)
	if err == nil {
		_ = c.Close()
	}
	return err
}

func available(open func(network, address string) error) error {
	tries := [][2]string{{"udp4", "0.0.0.0"}, {"ip4:icmp", "0.0.0.0"}, {"udp6", "::"}, {"ip6:ipv6-icmp", "::"}}
	for _, t := range tries {
		if runtime.GOOS == "windows" && (t[0] == "udp4" || t[0] == "udp6") {
			continue // no datagram ICMP socket on Windows
		}
		if open(t[0], t[1]) == nil {
			return nil
		}
	}
	return errors.New(needs(runtime.GOOS))
}

// needs is what it takes to ping on goos, said as one line.
func needs(goos string) string {
	switch goos {
	case "linux", "android":
		return "ping needs root here, or CAP_NET_RAW, or a group in net.ipv4.ping_group_range: run it with sudo, or see " + permissionsPage
	case "windows":
		return "ping cannot open an ICMP socket here: run it from an elevated (Administrator) prompt, or see " + permissionsPage
	}
	return "ping needs root on " + lib.SystemNameOf(goos) + ": run it as root (the system's own ping is set up to), or see " + permissionsPage
}
