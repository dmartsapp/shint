package ip

import (
	"errors"
	"net"
	"net/netip"
	"strings"
	"testing"

	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

func withNeighbours(t *testing.T, ns []sysNeighbour, err error) {
	t.Helper()
	orig := readNeighbours
	readNeighbours = func() ([]sysNeighbour, error) { return ns, err }
	t.Cleanup(func() { readNeighbours = orig })
}

func neighbourTable() []sysNeighbour {
	return []sysNeighbour{
		{Addr: netip.MustParseAddr("fe80::1%en0"), MAC: "60:d8:a4:35:8b:04", Iface: "en0", State: "STALE", Router: true},
		{Addr: netip.MustParseAddr("192.168.1.254"), MAC: "60:d8:a4:35:8b:04", Iface: "en0", State: "REACHABLE"},
		{Addr: netip.MustParseAddr("192.168.1.77"), Iface: "en0", State: "FAILED"},
		{Addr: netip.MustParseAddr("10.0.0.5"), MAC: "02:42:ac:11:00:02", Iface: "docker0"},
	}
}

func TestIPArp(t *testing.T) {
	withNeighbours(t, neighbourTable(), nil)
	withRoutes(t, []sysRoute{rt("0.0.0.0/0", "192.168.1.254", "en0", 0, false), rt("::/0", "fe80::1%en0", "en0", 0, false)}, nil)
	fakeInterfaces(t, []ifaceInfo{{Name: "lo0"}, {Name: "en0"}, {Name: "docker0"}}, nil)
	asText := false
	out := testutil.CaptureStdout(t, func() {
		if !Neighbours(&asText, "") {
			t.Error("want ok")
		}
	})
	want := []string{
		"neighbour address=10.0.0.5 family=ipv4 mac=02:42:ac:11:00:02 interface=docker0\n",
		"neighbour address=192.168.1.77 family=ipv4 interface=en0 state=FAILED\n",
		"neighbour address=192.168.1.254 family=ipv4 mac=60:d8:a4:35:8b:04 interface=en0 state=REACHABLE gateway=true\n",
		"neighbour address=fe80::1%en0 family=ipv6 mac=60:d8:a4:35:8b:04 interface=en0 state=STALE router=true gateway=true\n",
		"done neighbours=4 ipv4=3 ipv6=1 total_time=",
	}
	last := -1
	for _, w := range want {
		i := strings.Index(out, w)
		if i < 0 || i < last {
			t.Errorf("want %q, in this order, in:\n%s", w, out)
		}
		last = i
	}

	// One interface, one family, JSON.
	asJSON := true
	testutil.UseFamily(t, true, false)
	out = testutil.CaptureStdout(t, func() { Neighbours(&asJSON, "EN0") })
	for _, w := range []string{`"module_name": "ip-arp"`, `"address": "192.168.1.254"`, `"gateway": true`, `"state": "FAILED"`} {
		if !strings.Contains(out, w) {
			t.Errorf("want %s in:\n%s", w, out)
		}
	}
	if strings.Contains(out, "docker0") || strings.Contains(out, "fe80::") || strings.Contains(out, `"mac": ""`) {
		t.Errorf("en0, IPv4 only, and no empty MAC:\n%s", out)
	}
}

func TestIPArpFailures(t *testing.T) {
	withNeighbours(t, neighbourTable(), nil)
	withRoutes(t, nil, errors.New("no routing table here")) // marks nothing, fails nothing
	fakeInterfaces(t, []ifaceInfo{{Name: "lo0"}, {Name: "Ethernet 2"}, {Name: "Wi-Fi"}}, nil)
	asText := false
	out := testutil.CaptureStdout(t, func() {
		if Neighbours(&asText, "Ethernet9") {
			t.Error("an unknown interface: want a failure")
		}
	})
	if !strings.Contains(out, `[ip-arp] ERROR failed error="no such interface Ethernet9 (available: lo0, Ethernet 2, Wi-Fi)"`) {
		t.Errorf("unknown interface:\n%s", out)
	}
	out = testutil.CaptureStdout(t, func() { Neighbours(&asText, "Wi-Fi") })
	if !strings.Contains(out, `error="no neighbours known on Wi-Fi"`) {
		t.Errorf("an interface with no neighbours:\n%s", out)
	}
	withNeighbours(t, nil, errors.New("ip arp is not supported on plan9 yet"))
	out = testutil.CaptureStdout(t, func() { Neighbours(&asText, "") })
	if !strings.Contains(out, `error="ip arp is not supported on plan9 yet"`) {
		t.Errorf("unsupported:\n%s", out)
	}
}

func TestMACText(t *testing.T) {
	for in, want := range map[string]string{"\x60\xd8\xa4\x35\x8b\x04": "60:d8:a4:35:8b:04", "": "", "\x00\x00\x00\x00\x00\x00": ""} {
		if got := macText([]byte(in)); got != want {
			t.Errorf("macText(% x) = %q, want %q", in, got, want)
		}
	}
	if got := macText(net.HardwareAddr{0, 0x1b, 0x21, 0x3a, 0x4f, 0x5e, 0x60, 0x71}); got != "00:1b:21:3a:4f:5e:60:71" {
		t.Errorf("an EUI-64: %q", got)
	}
}
