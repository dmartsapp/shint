package lib

import (
	"slices"
	"strings"
	"testing"
)

// The fuzz tests. `go test` (and so make check) runs each over its seeds, like any
// other test; `.github/scripts/fuzz.sh` runs them on generated input as well, looking for what
// the seeds did not think of. An input that breaks one is saved under
// testdata/fuzz/<name>/ and is a seed from then on.

// Whatever comes in, Escape gives one printable line, escaping it again changes
// nothing, and text that was printable already is left as it is.
func FuzzEscape(f *testing.F) {
	for _, s := range []string{"plain", "\x1b[2J", "a\nb\r\tc", "\xff\xfe", "\u200b\u2028", "café", `back\slash`, "\x00", "\ufffd"} {
		f.Add([]byte(s))
	}
	f.Fuzz(func(t *testing.T, b []byte) {
		got := Escape(b)
		if !isPrintable(got) {
			t.Fatalf("Escape(%q) = %q: not printable", b, got)
		}
		if again := Escape([]byte(got)); again != got {
			t.Fatalf("Escape(%q) = %q, but escaping that again gives %q", b, got, again)
		}
		if isPrintable(string(b)) && got != string(b) {
			t.Fatalf("Escape(%q) = %q: printable text must be left as it is", b, got)
		}
	})
}

// A field is always printable, whatever its value, and a plain value - printable,
// no whitespace - is written as it is.
func FuzzFields(f *testing.F) {
	for _, s := range []string{"1.2.3.4", "200 OK", "\x1b[2J", "/a\nFAKE", "caf\xff", "tab\there", ""} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, v string) {
		got := Fields("k", v)
		if !strings.HasPrefix(got, "k=") || !isPrintable(got) {
			t.Fatalf("Fields(%q) = %q: not a printable k= field", v, got)
		}
		if isPrintable(v) && !strings.ContainsAny(v, " \t") && got != "k="+v {
			t.Fatalf("Fields(%q) = %q: a plain value must be written as it is", v, got)
		}
	})
}

// What ParsePorts accepts is ports, 1-65535, sorted, each once, and PortsText
// writes them back as a list ParsePorts reads to the same ports. What it refuses,
// it says in a printable line.
func FuzzParsePorts(f *testing.F) {
	for _, s := range []string{"22,80,443", "8000-8100", " 1 , 65535 ", "1-65535", "0", "65536", "5-1", "22,,80", "+22", "\x1b"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, spec string) {
		ports, err := ParsePorts("ports", spec)
		if err != nil {
			if !isPrintable(err.Error()) {
				t.Fatalf("ParsePorts(%q): the error %q is not printable", spec, err)
			}
			return
		}
		if len(ports) == 0 || ports[0] < 1 || ports[len(ports)-1] > 65535 {
			t.Fatalf("ParsePorts(%q) = %v: not ports", spec, ports)
		}
		for i := 1; i < len(ports); i++ {
			if ports[i] <= ports[i-1] {
				t.Fatalf("ParsePorts(%q) = %v: not sorted, each once", spec, ports)
			}
		}
		again, err := ParsePorts("ports", PortsText(ports))
		if err != nil || !slices.Equal(again, ports) {
			t.Fatalf("ParsePorts(PortsText(%v)) = %v, %v", ports, again, err)
		}
	})
}

// A size it accepts is 0 to MaxByteSize bytes.
func FuzzParseByteSize(f *testing.F) {
	for _, s := range []string{"0", "10485760", "10M", "512k", "1G", "1TiB", "1GiB", "-1", "9223372036854775807", "1024G"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, v string) {
		n, err := ParseByteSize("size", v)
		if err == nil && (n < 0 || n > MaxByteSize) {
			t.Fatalf("ParseByteSize(%q) = %d: outside 0-%d", v, n, int64(MaxByteSize))
		}
	})
}
