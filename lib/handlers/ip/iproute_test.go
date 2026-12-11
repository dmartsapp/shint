package ip

import (
	"errors"
	"net/netip"
	"strings"
	"testing"

	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

func withRoutes(t *testing.T, routes []sysRoute, err error) {
	t.Helper()
	orig := readRoutes
	readRoutes = func() ([]sysRoute, error) { return routes, err }
	t.Cleanup(func() { readRoutes = orig })
}

func withKernelRoute(t *testing.T, iface, source string, err error) {
	t.Helper()
	orig := kernelRoute
	kernelRoute = func(dst netip.Addr) (string, netip.Addr, error) {
		if err != nil {
			return "", netip.Addr{}, err
		}
		return iface, netip.MustParseAddr(source), nil
	}
	t.Cleanup(func() { kernelRoute = orig })
}

func rt(prefix, gateway, iface string, metric int, scoped bool) sysRoute {
	r := sysRoute{Prefix: netip.MustParsePrefix(prefix), Iface: iface, Metric: metric, HasMetric: metric >= 0, Scoped: scoped}
	if gateway != "" {
		r.Gateway = netip.MustParseAddr(gateway)
	}
	return r
}

func routeTable() []sysRoute {
	return []sysRoute{
		rt("192.168.1.0/24", "", "en0", 100, false),
		rt("fe80::/64", "", "en0", -1, false),
		rt("0.0.0.0/0", "", "utun4", -1, true),
		rt("::/0", "fe80::1%en0", "en0", -1, false),
		rt("10.8.0.0/16", "192.168.1.1", "en0", 50, false),
		rt("0.0.0.0/0", "192.168.1.254", "en0", 100, false),
		{Prefix: netip.MustParsePrefix("10.66.0.0/16"), Reject: true},
	}
}

func TestIPRouteList(t *testing.T) {
	withRoutes(t, routeTable(), nil)
	asText := false
	out := testutil.CaptureStdout(t, func() {
		if !Routes(&asText, "") {
			t.Error("want ok")
		}
	})
	want := []string{
		"route destination=default family=ipv4 gateway=192.168.1.254 interface=en0 metric=100\n",
		"route destination=default family=ipv4 interface=utun4 scoped=true\n",
		"route destination=10.8.0.0/16 family=ipv4 gateway=192.168.1.1 interface=en0 metric=50\n",
		"route destination=10.66.0.0/16 family=ipv4 unreachable=true\n",
		"route destination=192.168.1.0/24 family=ipv4 interface=en0 metric=100\n",
		"route destination=default family=ipv6 gateway=fe80::1%en0 interface=en0\n",
		"route destination=fe80::/64 family=ipv6 interface=en0\n",
		"done routes=7 ipv4=5 ipv6=2 total_time=",
	}
	last := -1
	for _, w := range want {
		i := strings.Index(out, w)
		if i < 0 || i < last {
			t.Errorf("want %q, in this order, in:\n%s", w, out)
		}
		last = i
	}

	asJSON := true
	testutil.UseFamily(t, false, true)
	out = testutil.CaptureStdout(t, func() { Routes(&asJSON, "") })
	for _, w := range []string{`"module_name": "ip-route"`, `"destination": "::/0"`, `"default": true`, `"gateway": "fe80::1%en0"`} {
		if !strings.Contains(out, w) {
			t.Errorf("-6 --json: want %s in:\n%s", w, out)
		}
	}
	if strings.Contains(out, `"ipv4"`) || strings.Contains(out, `"metric"`) {
		t.Errorf("-6: no IPv4 route, and no metric where none was given:\n%s", out)
	}
}

func TestIPRouteLookup(t *testing.T) {
	withRoutes(t, routeTable(), nil)
	asText := false
	// The kernel picks en0: the default through 192.168.1.254 matches, not
	// utun4's scoped default.
	withKernelRoute(t, "en0", "192.168.1.20", nil)
	out := testutil.CaptureStdout(t, func() { Routes(&asText, "8.8.8.8") })
	if !strings.Contains(out, "route destination=8.8.8.8 route=0.0.0.0/0 gateway=192.168.1.254 interface=en0 source=192.168.1.20\n") {
		t.Errorf("default:\n%s", out)
	}
	// The longest prefix wins.
	out = testutil.CaptureStdout(t, func() { Routes(&asText, "10.8.3.4") })
	if !strings.Contains(out, "route=10.8.0.0/16 gateway=192.168.1.1 interface=en0") {
		t.Errorf("longest prefix:\n%s", out)
	}
	// On a directly reached network there is no gateway.
	out = testutil.CaptureStdout(t, func() { Routes(&asText, "192.168.1.77") })
	if !strings.Contains(out, "route destination=192.168.1.77 route=192.168.1.0/24 interface=en0 source=192.168.1.20\n") || strings.Contains(out, "gateway=") {
		t.Errorf("on-link:\n%s", out)
	}
	// The kernel picked utun4: its scoped default is the route.
	withKernelRoute(t, "utun4", "100.96.70.128", nil)
	out = testutil.CaptureStdout(t, func() { Routes(&asText, "1.1.1.1") })
	if !strings.Contains(out, "route=0.0.0.0/0 interface=utun4 source=100.96.70.128") {
		t.Errorf("scoped:\n%s", out)
	}

	// The system sends from an interface no listed route covers (Linux's
	// loopback routes live in the local table): no route, and no gateway taken
	// from another interface's route.
	withKernelRoute(t, "lo", "127.0.0.1", nil)
	out = testutil.CaptureStdout(t, func() { Routes(&asText, "127.0.0.1") })
	if !strings.Contains(out, "route destination=127.0.0.1 interface=lo source=127.0.0.1\n") || strings.Contains(out, "gateway=") || strings.Contains(out, "route=") {
		t.Errorf("local:\n%s", out)
	}

	withKernelRoute(t, "", "", errors.New("dial udp 10.66.1.1:9: connect: network is unreachable"))
	asJSON := true
	out = testutil.CaptureStdout(t, func() {
		if Routes(&asJSON, "10.66.1.1") {
			t.Error("no route: want a failure")
		}
	})
	if !strings.Contains(out, `"error": "no route to 10.66.1.1: network is unreachable"`) || !strings.Contains(out, `"stats": []`) {
		t.Errorf("unreachable:\n%s", out)
	}
}

func TestIPRouteNotReadable(t *testing.T) {
	withRoutes(t, nil, errors.New("ip route is not supported on plan9 yet"))
	asText := false
	out := testutil.CaptureStdout(t, func() {
		if Routes(&asText, "") {
			t.Error("want a failure")
		}
	})
	if !strings.Contains(out, `[ip-route] ERROR failed error="ip route is not supported on plan9 yet"`) {
		t.Errorf("%s", out)
	}
	withRoutes(t, nil, nil)
	out = testutil.CaptureStdout(t, func() { Routes(&asText, "") })
	if !strings.Contains(out, "this machine reports no routes") {
		t.Errorf("empty table:\n%s", out)
	}
}

func TestMatchRoutePrefersUnscopedThenMetric(t *testing.T) {
	rs := []sysRoute{rt("0.0.0.0/0", "10.0.0.2", "en0", 200, false), rt("0.0.0.0/0", "10.0.0.3", "en0", 100, true), rt("0.0.0.0/0", "10.0.0.1", "en0", 100, false)}
	r, ok := matchRoute(rs, netip.MustParseAddr("8.8.8.8"), "en0")
	if !ok || r.Gateway.String() != "10.0.0.1" {
		t.Errorf("got %+v", r)
	}
	if _, ok := matchRoute(nil, netip.MustParseAddr("8.8.8.8"), ""); ok {
		t.Error("no routes: no match")
	}
}
