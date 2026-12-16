package ntp

import (
	"encoding/binary"
	"testing"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
)

// A reply is 48 bytes from whoever answers on port 123. Whatever they are,
// parseNTPReply does not panic, what it reports and says is printable (the
// reference code and the errors are printed), and a reply it accepts is a
// synchronized server's answer: stratum 1-15, version 1-4, a leap indicator that
// is not "unsynchronized", a transmit time.
func FuzzParseNTPReply(f *testing.F) {
	sent := toNTP(time.Date(2026, 12, 16, 12, 0, 0, 0, time.UTC))
	reply := func(stratum byte, ref string) []byte {
		b := make([]byte, ntpPacketSize)
		b[0], b[1] = 0<<6|4<<3|4, stratum // leap 0, version 4, mode 4 (server)
		copy(b[12:16], ref)
		binary.BigEndian.PutUint64(b[24:], uint64(sent))
		binary.BigEndian.PutUint64(b[32:], uint64(sent)+1<<20)
		binary.BigEndian.PutUint64(b[40:], uint64(sent)+2<<20)
		return b
	}
	f.Add(reply(1, "GPS"))
	f.Add(reply(2, "\xc0\x00\x02\x07"))
	f.Add(reply(0, "RATE"))
	f.Add(reply(1, "\x1b[2J"))
	f.Add(reply(0, "\x1b[2J"))
	f.Add([]byte{})
	f.Fuzz(func(t *testing.T, b []byte) {
		// The originate timestamp is the one field a stranger has to get right;
		// put it in, so the fuzzer gets past the match to everything after it.
		b = append([]byte(nil), b...)
		if len(b) >= 32 {
			binary.BigEndian.PutUint64(b[24:], uint64(sent))
		}
		r, err := parseNTPReply(b, sent)
		if printable := lib.Escape([]byte(r.referenceID)); printable != r.referenceID {
			t.Fatalf("reference code %q is not printable", r.referenceID)
		}
		if err != nil {
			if msg := err.Error(); lib.Escape([]byte(msg)) != msg {
				t.Fatalf("error %q is not printable", msg)
			}
			return
		}
		if r.stratum < 1 || r.stratum > 15 || r.version < 1 || r.version > 4 || r.leap == 3 || r.transmit.IsZero() {
			t.Fatalf("accepted a reply that is not a synchronized server's answer: %+v", r)
		}
	})
}
