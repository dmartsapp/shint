package dns

import (
	"net/netip"
	"strings"
	"testing"

	"github.com/dmartsapp/shint/v4/lib"
)

// The part after @: what parseDNSServer accepts is an address - whose zone, if
// it has one, is an interface of this machine - or a name without spaces or
// slashes, and a valid port; what it refuses it says in a printable line.
func FuzzParseDNSServer(f *testing.F) {
	for _, s := range []string{"1.1.1.1", "1.1.1.1:5353", "[::1]", "[::1]:5353", "::1", "dns.google:5353", "dns.google:0", "a b", "[", ":53", "\x1b[2J"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, s string) {
		host, port, err := parseDNSServer(s)
		if err != nil {
			if msg := err.Error(); lib.Escape([]byte(msg)) != msg {
				t.Fatalf("parseDNSServer(%q): the error %q is not printable", s, msg)
			}
			return
		}
		if addr, err := netip.ParseAddr(host); err == nil {
			if zoneIsAnInterface(s, addr) != nil {
				t.Fatalf("parseDNSServer(%q) accepted %q, whose zone is no interface here", s, host)
			}
		} else if host == "" || strings.ContainsAny(host, " \t/") {
			t.Fatalf("parseDNSServer(%q) accepted the host %q", s, host)
		}
		if _, err := lib.ValidatePort(port); err != nil {
			t.Fatalf("parseDNSServer(%q) accepted the port %q: %v", s, port, err)
		}
	})
}
