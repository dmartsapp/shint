package cidr

import (
	"testing"

	"github.com/dmartsapp/shint/v4/lib"
)

// Whatever is typed, ParseSubnets does not panic and what it refuses it says in a
// printable line; every prefix it accepts - a /0 of IPv6 too - can be described
// by subnetStats without a panic.
func FuzzParseSubnets(f *testing.F) {
	for _, s := range []string{"192.168.1.0/24", "10.1.2.3/8", "::/0", "0.0.0.0/0", "2001:db8::1/128", "1.2.3.4", "fe80::1%eth0/64", "1.2.3.4/33", "\x1b[2J", "::ffff:1.2.3.4/96"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, in string) {
		subnets, err := ParseSubnets([]string{in})
		if err != nil {
			if msg := err.Error(); lib.Escape([]byte(msg)) != msg {
				t.Fatalf("ParseSubnets(%q): the error %q is not printable", in, msg)
			}
			return
		}
		for _, s := range subnets {
			if !s.Prefix.IsValid() || s.Prefix.Addr().Zone() != "" {
				t.Fatalf("ParseSubnets(%q) accepted %v", in, s.Prefix)
			}
			_ = subnetStats(s)
		}
	})
}
