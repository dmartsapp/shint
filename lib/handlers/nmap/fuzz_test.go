package nmap

import (
	"net/netip"
	"testing"

	"github.com/dmartsapp/shint/v4/lib"
)

// Two targets, as typed. ParseTargets does not panic; what it refuses it says in a
// printable line; what it accepts is a host name, an address or a prefix with its
// host bits cleared, and the prefixes together sweep at most maxSweepAddresses.
func FuzzParseTargets(f *testing.F) {
	for _, p := range [][2]string{
		{"192.168.1.0/24", "example.com"}, {"10.0.0.0/8", "::1"}, {"2001:db8::/112", "2001:db8::/112"},
		{"fe80::1%eth0/64", "a"}, {"-rf", "1.2.3.4/33"}, {"host\x1b[2J", " "}, {"192.168.1.7/24", "_srv.example"},
	} {
		f.Add(p[0], p[1])
	}
	f.Fuzz(func(t *testing.T, a, b string) {
		targets, err := ParseTargets([]string{a, b})
		if err != nil {
			if msg := err.Error(); lib.Escape([]byte(msg)) != msg {
				t.Fatalf("ParseTargets(%q, %q): the error %q is not printable", a, b, msg)
			}
			return
		}
		var swept uint64
		for _, tg := range targets {
			if !tg.IsPrefix() {
				if _, err := netip.ParseAddr(tg.Input); err != nil && !hostNameShape(tg.Input) {
					t.Fatalf("accepted %q: not a host name, an address or a prefix", tg.Input)
				}
				continue
			}
			if tg.Prefix != tg.Prefix.Masked() {
				t.Fatalf("prefix %v of %q has host bits set", tg.Prefix, tg.Input)
			}
			swept += sweepSize(tg.Prefix)
		}
		if swept > maxSweepAddresses {
			t.Fatalf("ParseTargets(%q, %q) accepted %d addresses to sweep, more than %d", a, b, swept, maxSweepAddresses)
		}
	})
}
