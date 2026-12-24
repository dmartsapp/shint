package lib

import "testing"

func TestSystemName(t *testing.T) {
	for goos, want := range map[string]string{"darwin": "macOS", "illumos": "illumos", "freebsd": "FreeBSD", "plan9": "plan9"} {
		if got := SystemNameOf(goos); got != want {
			t.Errorf("SystemNameOf(%q) = %q, want %q", goos, got, want)
		}
	}
	if SystemName() == "" {
		t.Error("SystemName is empty")
	}
}
