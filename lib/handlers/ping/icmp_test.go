package ping

import (
	"context"
	"encoding/json"
	"errors"
	"net/netip"
	"strings"
	"testing"
	"time"

	"github.com/dmartsapp/go-net/ping"
	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

func TestHandleICMPTextMode(t *testing.T) {
	jsonOutput, throttle := false, false
	out := testutil.CaptureStdout(t, func() {
		Run(context.Background(), "127.0.0.1", &jsonOutput, 2, 0, &throttle, 3, 4)
	})
	if !strings.Contains(out, "[icmp] OK dns resolved") {
		t.Errorf("expected a dns-resolved log line, got:\n%s", out)
	}
	if !strings.Contains(out, "icmp STATISTICS") {
		t.Errorf("expected an icmp statistics banner, got:\n%s", out)
	}
}

func TestHandleICMPJSONMode(t *testing.T) {
	jsonOutput, throttle := true, false
	out := testutil.CaptureStdout(t, func() {
		Run(context.Background(), "127.0.0.1", &jsonOutput, 1, 0, &throttle, 3, 4)
	})

	var result lib.JSONOutput
	if err := json.Unmarshal([]byte(out), &result); err != nil {
		t.Fatalf("failed to unmarshal JSON output: %v\noutput:\n%s", err, out)
	}
	if result.ModuleName != "icmp" {
		t.Errorf("module_name = %q, want %q", result.ModuleName, "icmp")
	}
	if !result.DNSLookup.Success {
		t.Error("expected DNS lookup to succeed for 127.0.0.1")
	}

	statsJSON, _ := json.Marshal(result.Stats)
	var stats []lib.ICMPStats
	if err := json.Unmarshal(statsJSON, &stats); err != nil {
		t.Fatalf("failed to unmarshal stats: %v", err)
	}
	if len(stats) == 0 {
		t.Fatal("expected at least one ICMP packet stat entry")
	}
	anySuccess := false
	for _, s := range stats {
		if s.Success {
			anySuccess = true
		}
	}
	if !anySuccess {
		// Some sandboxes/CI runners restrict unprivileged ICMP sockets
		// (see net.ipv4.ping_group_range in the README's Platform notes);
		// treat total packet loss there as an environment limitation
		// rather than a shint bug, since dns/JSON plumbing above already
		// verified the handler itself worked correctly.
		t.Skip("no ICMP packets succeeded; unprivileged ICMP is likely unavailable in this environment")
	}
}

// TestNewPinger: the shared flags reach go-net. --timeout is whole seconds;
// --delay 0 means no wait (go-net reads 0 as its 1 second default, so it must
// arrive negative); --throttle replaces the delay with a random 0-10 seconds.
func TestNewPinger(t *testing.T) {
	for _, seconds := range []int{1, 3, 10} {
		p := newPinger(2, 250, false, seconds, 16)
		if p.Timeout != time.Duration(seconds)*time.Second {
			t.Errorf("--timeout %d gave Timeout %v", seconds, p.Timeout)
		}
		if p.Count != 2 || p.Interval != 250*time.Millisecond || p.Size != 16 || p.Jitter != 0 {
			t.Errorf("other flags were not applied: %+v", p)
		}
	}
	if p := newPinger(1, 0, false, 1, 0); p.Interval >= 0 {
		t.Errorf("--delay 0 gave Interval %v, want negative (no wait)", p.Interval)
	}
	if p := newPinger(1, 500, true, 1, 0); p.Interval >= 0 || p.Jitter != 10*time.Second {
		t.Errorf("--throttle gave Interval %v Jitter %v, want no fixed wait and up to 10s random", p.Interval, p.Jitter)
	}
	if p := newPinger(1, 0, false, 1, 0); p.Source != nil {
		t.Error("without --interface the system picks the source")
	}
}

func TestValidatePingPayload(t *testing.T) {
	max := MaxPingPayload()
	if max != 1448 {
		t.Fatalf("MaxPingPayload() = %d, want 1448", max)
	}
	for _, ok := range []int{0, 4, max} {
		if err := ValidatePayload(ok); err != nil {
			t.Errorf("payload %d should be valid: %v", ok, err)
		}
	}
	for _, bad := range []int{-1, max + 1, 65535} {
		if err := ValidatePayload(bad); err == nil {
			t.Errorf("payload %d should be rejected", bad)
		}
	}
}

// Each outcome has its own line: a reply (with the payload size, as bytes=N),
// a request nothing or an ICMP error came back for, and one that could not be
// sent. The last two are failed checks, logged at ERROR level.
func TestReplyLine(t *testing.T) {
	v4, v6 := netip.MustParseAddr("192.0.2.1"), netip.MustParseAddr("2001:db8::1")
	for _, tc := range []struct {
		r    ping.Reply
		want string
		lost bool
	}{
		{ping.Reply{Addr: v4, Seq: 1, Size: 56, RTT: 31 * time.Millisecond}, "received reply for request #1 from 192.0.2.1 (ipv4) in 31ms bytes=56", false},
		{ping.Reply{Addr: v6, Seq: 2, Size: 4, RTT: 300 * time.Microsecond}, "received reply for request #2 from 2001:db8::1 (ipv6) in 0ms bytes=4", false},
		{ping.Reply{Addr: v4, Seq: 3, Err: ping.ErrNoReply}, "no reply for request #3 from 192.0.2.1: no reply within 2s", true},
		{ping.Reply{Addr: v4, Seq: 4, Err: &ping.ICMPError{Type: 3, Code: 1, From: netip.MustParseAddr("198.51.100.1")}}, "no reply for request #4 from 192.0.2.1: ", true},
		{ping.Reply{Addr: v6, Seq: 5, Err: errors.New("sendto: no route to host")}, "error sending request #5 to 2001:db8::1: sendto: no route to host", true},
	} {
		line, lost := replyLine(tc.r, 2*time.Second)
		if !strings.HasPrefix(line, tc.want) || lost != tc.lost {
			t.Errorf("replyLine(%+v) = %q, %v; want %q..., %v", tc.r, line, lost, tc.want, tc.lost)
		}
	}
}

// TestHandleICMPShowsPayloadSize: every reply line carries the payload size
// (bytes=N, like the size on a real ping reply) and the JSON stats carry it as
// payload_size_bytes - a field that used to be 0 in every document.
func TestHandleICMPShowsPayloadSize(t *testing.T) {
	const payload = 32
	throttle := false

	jsonOutput := false
	text := testutil.CaptureStdout(t, func() {
		Run(context.Background(), "127.0.0.1", &jsonOutput, 2, 0, &throttle, 3, payload)
	})
	replies := 0
	for _, line := range strings.Split(text, "\n") {
		if strings.Contains(line, "received reply") {
			replies++
			if !strings.HasSuffix(line, " bytes=32") {
				t.Errorf("reply line does not end with the payload size:\n%s", line)
			}
		}
	}
	if replies == 0 {
		t.Skip("no ICMP replies; unprivileged ICMP is likely unavailable in this environment")
	}

	jsonOutput = true
	out := testutil.CaptureStdout(t, func() {
		Run(context.Background(), "127.0.0.1", &jsonOutput, 2, 0, &throttle, 3, payload)
	})
	var result lib.JSONOutput
	if err := json.Unmarshal([]byte(out), &result); err != nil {
		t.Fatalf("failed to unmarshal JSON output: %v\n%s", err, out)
	}
	statsJSON, _ := json.Marshal(result.Stats)
	var stats []lib.ICMPStats
	if err := json.Unmarshal(statsJSON, &stats); err != nil {
		t.Fatal(err)
	}
	if len(stats) == 0 {
		t.Fatal("no stats")
	}
	for i, s := range stats {
		if s.PayloadSize != payload {
			t.Errorf("stats[%d].payload_size_bytes = %d, want %d", i, s.PayloadSize, payload)
		}
	}
}

// -4/-6 keep to their family, and a name with nothing of it fails like a
// lookup failure.
func TestResolveKeepsFamily(t *testing.T) {
	old := lib.NetworkType
	defer func() { lib.NetworkType = old }()
	lib.NetworkType = "ip4"
	addrs, err := lib.ResolveAddrs(context.Background(), "127.0.0.1")
	if err != nil || len(addrs) != 1 || addrs[0] != netip.MustParseAddr("127.0.0.1") {
		t.Errorf("-4 127.0.0.1: %v %v", addrs, err)
	}
	lib.NetworkType = "ip6"
	if _, err := lib.ResolveAddrs(context.Background(), "127.0.0.1"); err == nil {
		t.Error("-6 with an IPv4 address must fail")
	}
}

// A link-local address keeps its zone - the resolver used to drop it, and the
// send then failed with "invalid argument" - and one without a zone says what
// is missing.
func TestResolveLinkLocal(t *testing.T) {
	addrs, err := lib.ResolveAddrs(context.Background(), "fe80::1%lo0")
	if err != nil || len(addrs) != 1 || addrs[0].Zone() != "lo0" {
		t.Errorf("fe80::1%%lo0: %v %v, want the zone kept", addrs, err)
	}
	if _, err := lib.ResolveAddrs(context.Background(), "fe80::1"); err == nil || !strings.Contains(err.Error(), "link-local") {
		t.Errorf("fe80::1 without a zone: %v, want a link-local error", err)
	}
	if addrs, err := lib.ResolveAddrs(context.Background(), "::ffff:127.0.0.1"); err != nil || addrs[0] != netip.MustParseAddr("127.0.0.1") {
		t.Errorf("a mapped address: %v %v, want 127.0.0.1", addrs, err)
	}
}

// Ctrl+C stops the run and still reports how far it got (#25).
func TestHandleICMPInterruptedPrintsStats(t *testing.T) {
	jsonOutput, throttle := false, false
	ctx, cancel := context.WithTimeout(context.Background(), 350*time.Millisecond)
	defer cancel()
	var ok bool
	start := time.Now()
	out := testutil.CaptureStdout(t, func() {
		ok = Run(ctx, "127.0.0.1", &jsonOutput, 50, 100, &throttle, 3, 4)
	})
	if took := time.Since(start); took > 2*time.Second {
		t.Errorf("an interrupted run took %v to stop", took)
	}
	if ok {
		t.Error("an interrupted run reported success")
	}
	// Where no ICMP socket opens (GitHub's runners, a hardened Linux), every
	// request fails at once (#153) and the run is over before the interrupt:
	// there is nothing to interrupt here.
	if strings.Contains(out, "could not open an ICMP socket") {
		t.Skip("no ICMP socket on this machine: the run ended before the interrupt (#153)")
	}
	if !strings.Contains(out, "interrupted attempts_completed=") || !strings.Contains(out, "icmp STATISTICS") {
		t.Errorf("no interrupted line or statistics:\n%s", out)
	}
}

// A socket that would not open is reported once per distinct reason; timeouts
// and send errors are not socket errors (each has its own line) (#111).
func TestSocketErrors(t *testing.T) {
	sock := func(raw string) ping.Reply {
		return ping.Reply{Err: &ping.SocketError{Family: "IPv4", Err: errors.New("protocol not supported"), RawErr: errors.New(raw)}}
	}
	got := socketErrors([]ping.Reply{
		sock("operation not permitted"),
		{},
		sock("operation not permitted"),
		sock("permission denied"),
		{Err: ping.ErrNoReply},
	})
	if len(got) != 2 || !strings.Contains(got[0], "operation not permitted") || !strings.Contains(got[1], "permission denied") {
		t.Errorf("socketErrors = %q", got)
	}
	if got := socketErrors(nil); got != nil {
		t.Errorf("socketErrors(nil) = %q, want nil", got)
	}
}

// A reply's time is its round trip; a request without a reply has no receive
// time, so its time is 0 and its error says why (#111).
func TestICMPStat(t *testing.T) {
	dst := netip.MustParseAddr("127.0.0.1")
	sent := time.UnixMilli(1795042613612)
	reply := icmpStat(ping.Reply{Addr: dst, Seq: 1, Size: 4, Sent: sent, RTT: 3 * time.Millisecond}, time.Second)
	if !reply.Success || reply.TimeTaken != 3 || reply.Error != "" || reply.Address != "127.0.0.1" || reply.PayloadSize != 4 ||
		reply.SentTime != 1795042613612 || reply.RecvTime != 1795042613615 {
		t.Errorf("reply = %+v", reply)
	}
	lost := icmpStat(ping.Reply{Addr: dst, Seq: 2, Sent: sent, Err: ping.ErrNoReply}, time.Second)
	if lost.Success || lost.TimeTaken != 0 || lost.RecvTime != 0 || lost.Error != "no reply within 1s" || lost.Sequence != 2 {
		t.Errorf("lost = %+v", lost)
	}
	b, _ := json.Marshal(reply)
	if strings.Contains(string(b), `"error"`) {
		t.Errorf("a reply's JSON has an error field: %s", b)
	}
}
