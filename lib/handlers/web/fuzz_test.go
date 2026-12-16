package web

import (
	"testing"

	"github.com/dmartsapp/shint/v4/lib"
)

// What ParseURL accepts is an http or https URL with a host; what it refuses it
// says in a printable line.
func FuzzParseURL(f *testing.F) {
	for _, s := range []string{"example.com", "https://example.com/a?b=c", "http://[::1]:8080/", "127.0.0.1:8080/status", "ftp://x", "http:example.com", "//host/path", "https://", "\x1b[2J"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, arg string) {
		u, err := ParseURL(arg)
		if err != nil {
			if msg := err.Error(); lib.Escape([]byte(msg)) != msg {
				t.Fatalf("ParseURL(%q): the error %q is not printable", arg, msg)
			}
			return
		}
		if (u.Scheme != "http" && u.Scheme != "https") || u.Hostname() == "" {
			t.Fatalf("ParseURL(%q) = %v: not an http(s) URL with a host", arg, u)
		}
	})
}
