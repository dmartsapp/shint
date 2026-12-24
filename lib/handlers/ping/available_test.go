package ping

import (
	"errors"
	"runtime"
	"strings"
	"testing"
)

// Any one socket that opens is enough; none, and the reason says what it
// takes on this system.
func TestAvailableTriesEachSocketAndSaysWhatItTakes(t *testing.T) {
	var tried []string
	refuse := func(network, _ string) error { tried = append(tried, network); return errors.New("no") }
	err := available(refuse)
	if err == nil {
		t.Fatal("available with every socket refused")
	}
	want := []string{"udp4", "ip4:icmp", "udp6", "ip6:ipv6-icmp"}
	if runtime.GOOS == "windows" {
		want = []string{"ip4:icmp", "ip6:ipv6-icmp"}
	}
	if strings.Join(tried, ",") != strings.Join(want, ",") {
		t.Errorf("tried %v, want %v", tried, want)
	}
	if !strings.HasPrefix(err.Error(), "ping ") || !strings.Contains(err.Error(), permissionsPage) {
		t.Errorf("the reason: %v", err)
	}

	rawOnly := func(network, _ string) error {
		if network == "ip6:ipv6-icmp" {
			return nil
		}
		return errors.New("no")
	}
	if err := available(rawOnly); err != nil {
		t.Errorf("one socket opened, still: %v", err)
	}
	for goos, part := range map[string]string{"freebsd": "ping needs root on FreeBSD", "linux": "ping_group_range", "windows": "elevated"} {
		if !strings.Contains(needs(goos), part) {
			t.Errorf("needs(%q) = %q, want it to say %q", goos, needs(goos), part)
		}
	}
}
