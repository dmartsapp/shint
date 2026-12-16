package term

import (
	"strings"
	"testing"

	"github.com/dmartsapp/shint/v4/lib"
)

// A preview of whatever a stranger sent is one printable line, never much longer
// than its limit (an escaped byte takes up to six characters, and "..." follows a
// cut).
func FuzzPreview(f *testing.F) {
	for _, s := range []string{"hello\r\n", "\x1b[2J\nFAKE", strings.Repeat("é", 100), "\xff\xfe\x00", ""} {
		f.Add([]byte(s))
	}
	f.Fuzz(func(t *testing.T, b []byte) {
		got := Preview(b)
		if lib.Escape([]byte(got)) != got {
			t.Fatalf("Preview(%q) = %q: not printable", b, got)
		}
		if len(got) > 120*6+3 {
			t.Fatalf("Preview(%q) is %d characters long", b, len(got))
		}
	})
}
