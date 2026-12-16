package speed

import "testing"

// A rate ParseBitrate accepts is 0 to 1e15 bits a second - never negative, which
// "NaN" became on amd64 before it was refused.
func FuzzParseBitrate(f *testing.F) {
	for _, s := range []string{"100M", "1.5G", "800k", "2T", "0", "NaN", "-0", "1e15", "inf", "0x1p10", "1e-300M"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, v string) {
		n, err := ParseBitrate("--bitrate", v)
		if err == nil && (n < 0 || n > 1e15) {
			t.Fatalf("ParseBitrate(%q) = %d: outside 0-1e15", v, n)
		}
	})
}
