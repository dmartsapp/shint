package udp

import (
	"bytes"
	"encoding/hex"
	"testing"
)

// What ParseHexPayload accepts fits one datagram and is exactly the bytes the hex
// digits say: written back as hex, it parses to the same bytes.
func FuzzParseHexPayload(f *testing.F) {
	for _, s := range []string{"00010203ff", "00 01 02 03 FF", "00:01:02:03:ff", "0x00", "abc", "", "zz"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, s string) {
		b, err := ParseHexPayload(s)
		if err != nil {
			return
		}
		if len(b) == 0 || len(b) > MaxUDPPayload {
			t.Fatalf("ParseHexPayload(%q) = %d bytes", s, len(b))
		}
		again, err := ParseHexPayload(hex.EncodeToString(b))
		if err != nil || !bytes.Equal(again, b) {
			t.Fatalf("ParseHexPayload(%q) = %x, which does not read back: %x, %v", s, b, again, err)
		}
	})
}
