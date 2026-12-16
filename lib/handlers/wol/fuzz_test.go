package wol

import (
	"bytes"
	"testing"
)

// What ParseMAC accepts is six bytes, and the address written back the usual way
// (aa:bb:cc:dd:ee:ff) parses to the same six bytes.
func FuzzParseMAC(f *testing.F) {
	for _, s := range []string{"aa:bb:cc:dd:ee:ff", "AA-BB-CC-DD-EE-FF", "aabb.ccdd.eeff", "aabbccddeeff", "aa:bb:cc:dd:ee:ff:00:11", "aabbccddeeé", ""} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, s string) {
		mac, err := ParseMAC(s)
		if err != nil {
			return
		}
		if len(mac) != 6 {
			t.Fatalf("ParseMAC(%q) = %v: not six bytes", s, mac)
		}
		again, err := ParseMAC(mac.String())
		if err != nil || !bytes.Equal(again, mac) {
			t.Fatalf("ParseMAC(%q) = %v, which does not read back: %v, %v", s, mac, again, err)
		}
	})
}
