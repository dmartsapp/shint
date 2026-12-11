package lib

import (
	"errors"
	"fmt"
	"net"
	"net/netip"
	"strings"
	"unicode"

	"github.com/dmartsapp/go-net/iface"
)

// --interface (#69): the checks' traffic leaves from a given interface, or a
// given address of this machine. It binds the source address - the portable,
// unprivileged way (curl --interface does the same) - and never binds a device
// by name, which needs privileges on some systems. Set once at startup with
// SetSourceInterface, like NetworkType with SetIPFamily.

var (
	sourceName  string       // what --interface named: an interface, or an address
	sourceAddrs []netip.Addr // the addresses to send from; nil without --interface
)

// NoSuchInterface is what shint says about an interface name that does not
// exist: the name, and the ones that do. On Windows and Solaris the names are
// long and easy to get wrong ("Ethernet 2", "Wi-Fi"), so the list is the help.
// The name is what the user typed, so it is printed escaped.
func NoSuchInterface(name string, available []string) string {
	return fmt.Sprintf("no such interface %s (available: %s)", printable(name), strings.Join(available, ", "))
}

// printable writes s with anything that is not printable escaped, so a name
// typed with control characters cannot act on the terminal.
func printable(s string) string {
	var b strings.Builder
	for _, r := range s {
		if unicode.IsPrint(r) {
			b.WriteRune(r)
		} else {
			fmt.Fprintf(&b, "\\x%02x", r)
		}
	}
	return b.String()
}

// SetSourceInterface applies --interface: value is an interface name (any
// case) or an address this machine has. An empty value turns it off. The error
// says plainly what is wrong: no such interface (and which there are), an
// address this machine does not have, or an interface with no address to send
// from. go-net's iface finds the interface - on Solaris and illumos with its
// logical interfaces (net0:1, ...), where those systems put some of its
// addresses.
func SetSourceInterface(value string) error {
	sourceName, sourceAddrs = "", nil
	if value == "" {
		return nil
	}
	ifc, err := iface.Find(value)
	if err != nil {
		var nf *iface.NotFoundError
		if errors.As(err, &nf) {
			return errors.New(NoSuchInterface(value, nf.Available))
		}
		if a, perr := netip.ParseAddr(value); perr == nil && strings.HasPrefix(err.Error(), "this machine has no address") {
			return fmt.Errorf("this machine has no address %s (shint ip lists its addresses)", a.Unmap())
		}
		return err
	}
	sourceName, sourceAddrs = ifc.Name, ifc.Addrs
	return nil
}

// SourceLabel is what --interface named, for input_params ("" without it).
func SourceLabel() string { return sourceName }

// SourceInterface is what --interface named ("" without it), and the
// addresses traffic leaves from.
func SourceInterface() (string, []netip.Addr) {
	return sourceName, sourceAddrs
}

// sourceFor picks the address to send from for a destination: one of its
// family, link-local for a link-local destination and otherwise not.
// wantFamily is 4 or 6 when the destination is a name the dialer resolves
// itself (the dialer then keeps to the family of the address picked here), 0
// for "IPv4 if the interface has an IPv4 address".
func sourceFor(dst netip.Addr, wantFamily int) (netip.Addr, error) {
	is4 := wantFamily == 4 || (wantFamily == 0 && dst.IsValid() && dst.Is4())
	if !dst.IsValid() && wantFamily == 0 {
		is4 = false
		for _, a := range sourceAddrs {
			if a.Is4() {
				is4 = true
			}
		}
	}
	linkLocal := dst.IsValid() && dst.Is6() && dst.IsLinkLocalUnicast()
	var fallback netip.Addr
	for _, a := range sourceAddrs {
		if a.Is4() != is4 {
			continue
		}
		if is4 || a.IsLinkLocalUnicast() == linkLocal {
			return a, nil
		}
		if !fallback.IsValid() {
			fallback = a
		}
	}
	if fallback.IsValid() {
		return fallback, nil
	}
	family := "IPv6"
	if is4 {
		family = "IPv4"
	}
	return netip.Addr{}, fmt.Errorf("--interface %s has no %s address to send from", sourceName, family)
}

// BindSource sets a dialer's source address for --interface, given the
// network ("tcp", "udp6", ...) and the address it will dial ("host:port").
// Without --interface it does nothing.
func BindSource(d *net.Dialer, network, address string) error {
	if sourceAddrs == nil {
		return nil
	}
	host, _, err := net.SplitHostPort(address)
	if err != nil {
		host = address
	}
	dst, _ := netip.ParseAddr(host)
	want := 0
	switch {
	case strings.HasSuffix(network, "4"):
		want = 4
	case strings.HasSuffix(network, "6"):
		want = 6
	}
	src, err := sourceFor(dst.Unmap(), want)
	if err != nil {
		return err
	}
	if strings.HasPrefix(network, "udp") {
		d.LocalAddr = net.UDPAddrFromAddrPort(netip.AddrPortFrom(src, 0))
	} else {
		d.LocalAddr = net.TCPAddrFromAddrPort(netip.AddrPortFrom(src, 0))
	}
	return nil
}

// SourcePicker is --interface for a library that asks which local address to
// send to each destination from (go-net's Source func): nil without
// --interface, which leaves the choice to the system.
func SourcePicker() func(dst netip.Addr) (netip.Addr, error) {
	if sourceAddrs == nil {
		return nil
	}
	return func(dst netip.Addr) (netip.Addr, error) { return sourceFor(dst.Unmap(), 0) }
}
