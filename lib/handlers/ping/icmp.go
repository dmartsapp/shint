package ping

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/netip"
	"strconv"
	"strings"
	"time"

	"github.com/dmartsapp/go-net/ping"
	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/dns"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/pace"
)

const icmpModule = "icmp"

// maxPingPayload is the largest --payload: an echo request that still fits in
// one 1500 byte Ethernet frame over IPv6 (40 byte header, 8 byte ICMPv6
// header, 4 bytes to spare for a VLAN tag), so it is never fragmented on
// either family. go-net/ping itself takes up to ping.MaxSize, which
// fragments.
const maxPingPayload = 1448

// MaxPingPayload is the largest --payload ping accepts, in bytes.
func MaxPingPayload() int { return maxPingPayload }

// ValidatePayload rejects a --payload outside 0..MaxPingPayload. Called before
// anything is sent so misuse is a usage error, not a quietly different ping.
func ValidatePayload(size int) error {
	if size < 0 || size > maxPingPayload {
		return fmt.Errorf("--payload for ping must be between 0 and %d bytes (larger echo requests would fragment), got %d", maxPingPayload, size)
	}
	return nil
}

// permissionsPage is where the ping page explains which systems let a normal
// user open an ICMP socket.
const permissionsPage = "https://dmartsapp.github.io/shint/docs/ping.html#permissions"

// familyName is how a reply line names an address's family.
func familyName(a netip.Addr) string {
	if a.Is4() {
		return "ipv4"
	}
	return "ipv6"
}

// errorText is what a lost request's line and JSON entry say about it. A
// request that timed out says how long it waited.
func errorText(err error, timeout time.Duration) string {
	if errors.Is(err, ping.ErrNoReply) {
		return "no reply within " + timeout.String()
	}
	return err.Error()
}

// isSocketError is whether a request failed because no ICMP socket would
// open (#111). Those are reported once per reason at the end, with a pointer to
// the permissions page, rather than on every request's line.
func isSocketError(err error) bool {
	var se *ping.SocketError
	return errors.As(err, &se)
}

// replyLine is the line a request's outcome is logged with, and whether it was
// lost (logged at ERROR level). There are three kinds: "received reply for
// request #N from ADDR (ipv4) in Xms bytes=N" (the only good one; bytes is the
// payload, what --payload sets, as Windows ping's bytes=32 - Unix ping prints
// payload + 8), "no reply for request #N from ADDR: why" (nothing came back in
// time, or an ICMP error came back: destination unreachable, time exceeded)
// and "error sending request #N to ADDR: why" (the system refused to send it).
func replyLine(r ping.Reply, timeout time.Duration) (line string, lost bool) {
	seq := strconv.Itoa(r.Seq)
	var icmpErr *ping.ICMPError
	switch {
	case r.Err == nil:
		return "received reply for request #" + seq + " from " + r.Addr.String() + " (" + familyName(r.Addr) + ") in " +
			strconv.FormatInt(r.RTT.Milliseconds(), 10) + "ms " + lib.Fields("bytes", r.Size), false
	case errors.Is(r.Err, ping.ErrNoReply), errors.As(r.Err, &icmpErr):
		return "no reply for request #" + seq + " from " + r.Addr.String() + ": " + errorText(r.Err, timeout), true
	default:
		return "error sending request #" + seq + " to " + r.Addr.String() + ": " + errorText(r.Err, timeout), true
	}
}

// socketErrors is each distinct reason a request could not be sent at all
// because the ICMP socket would not open ("protocol not supported" on FreeBSD
// for a normal user, "permission denied" on Linux outside
// net.ipv4.ping_group_range), so a run that sent nothing still ends with an
// ERROR line saying why (#111).
func socketErrors(replies []ping.Reply) []string {
	seen := map[string]bool{}
	var out []string
	for _, r := range replies {
		if r.Err != nil && isSocketError(r.Err) && !seen[r.Err.Error()] {
			seen[r.Err.Error()] = true
			out = append(out, r.Err.Error())
		}
	}
	return out
}

// icmpStat is one request's JSON entry. A request without a reply has no
// receive time, so its time_taken_ms is 0 (#111), and its error says why.
func icmpStat(r ping.Reply, timeout time.Duration) lib.ICMPStats {
	stat := lib.ICMPStats{
		Address:     r.Addr.String(),
		Success:     r.Err == nil,
		Sequence:    r.Seq,
		PayloadSize: r.Size,
		SentTime:    r.Sent.UnixMilli(),
	}
	if r.Err != nil {
		stat.Error = errorText(r.Err, timeout)
	} else {
		stat.RecvTime = r.Sent.Add(r.RTT).UnixMilli()
		stat.TimeTaken = r.RTT.Milliseconds()
	}
	return stat
}

// newPinger turns the shared flags into a go-net Pinger. Rounds (one request
// to each address) start --delay milliseconds apart, the first at once; with
// --delay 0 they go out back to back, and --throttle makes the wait a random 0
// to 10 seconds instead. timeout (seconds) is how long each request waits for
// its reply before it counts as lost.
func newPinger(iterations, delay int, throttle bool, timeout, payloadSize int) *ping.Pinger {
	p := &ping.Pinger{
		Count:    iterations,
		Interval: time.Duration(delay) * time.Millisecond,
		Timeout:  time.Duration(timeout) * time.Second,
		Size:     payloadSize,
		Source:   lib.SourcePicker(),
	}
	if throttle {
		p.Interval, p.Jitter = 0, 10*time.Second
	}
	if p.Interval == 0 {
		p.Interval = -1 // go-net reads 0 as its 1 second default; shint's 0 means no wait
	}
	return p
}

// resolve looks host up within ctx, keeping to -4/-6, and returns each
// address once.
func resolve(ctx context.Context, host string) ([]netip.Addr, error) {
	// An address is used as given: the resolver would drop a link-local
	// address's zone (fe80::1%eth0), and without it the system cannot tell
	// which link to send on.
	if a, err := netip.ParseAddr(host); err == nil {
		a = a.Unmap()
		if !lib.FamilyAllows(net.IP(a.AsSlice())) {
			return nil, fmt.Errorf("%s has no %s address", host, lib.FamilyName())
		}
		if a.Is6() && a.IsLinkLocalUnicast() && a.Zone() == "" && lib.SourcePicker() == nil {
			return nil, fmt.Errorf("%s is a link-local address: name the interface it is on, as %s%%eth0 (shint ip lists them), or use --interface", host, host)
		}
		return []netip.Addr{a}, nil
	}
	ips, err := lib.ResolveNameToIPs(ctx, host)
	if err != nil {
		var dnsErr *net.DNSError
		if lib.NetworkType != "ip" && errors.As(err, &dnsErr) && strings.Contains(dnsErr.Err, "no suitable address") {
			return nil, fmt.Errorf("%s has no %s address", host, lib.FamilyName())
		}
		return nil, err
	}
	seen := map[netip.Addr]bool{}
	var out []netip.Addr
	for _, ip := range ips {
		a, ok := netip.AddrFromSlice(ip)
		if !ok || !lib.FamilyAllows(ip) {
			continue
		}
		if a = a.Unmap(); !seen[a] {
			seen[a] = true
			out = append(out, a)
		}
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("%s has no %s address", host, lib.FamilyName())
	}
	return out, nil
}

func addrStrings(addrs []netip.Addr) []string {
	out := make([]string, len(addrs))
	for i, a := range addrs {
		out[i] = a.String()
	}
	return out
}

// Run pings every address host resolves to and reports true only if every
// echo request got its reply. timeout (seconds) bounds the name lookup and
// each request's wait for its reply. When ctx ends (Ctrl+C) it stops and
// reports what had come back by then.
func Run(ctx context.Context, host string, jsonoutput *bool, iterations int, delay int, throttle *bool, timeout int, payload_size int) (ok bool) {
	output := lib.JSONOutput{}
	output.InputParams = lib.InputParams{
		Mode:      icmpModule,
		Host:      host,
		FromPort:  7,
		ToPort:    7,
		Protocol:  "icmp",
		Timeout:   timeout,
		Count:     iterations,
		Delay:     delay,
		Payload:   payload_size,
		Throttle:  *throttle,
		Interface: lib.SourceLabel(),
	}
	output.ModuleName = icmpModule
	output.Stats = make([]lib.ICMPStats, 0)
	start := time.Now()
	printJSON := func() {
		output.StartTime = start.UnixMicro()
		output.EndTime = time.Now().UnixMicro()
		output.TotalTimeTaken = output.EndTime - output.StartTime
		JS, _ := json.MarshalIndent(output, "", "  ")
		fmt.Println(string(JS))
	}
	wait := time.Duration(timeout) * time.Second

	lookupCtx, cancel := context.WithTimeout(ctx, wait)
	addrs, err := resolve(lookupCtx, host)
	cancel()
	resolveTime := time.Since(start)
	if err != nil {
		if *jsonoutput {
			// Still one JSON document, so `--json | jq` keeps working.
			output.DNSLookup = lib.DNSLookup{Hostname: host, Success: false, Error: err.Error(), TimeTaken: resolveTime.Microseconds()}
			output.Error = err.Error()
			printJSON()
		} else {
			fmt.Println(lib.LogWithTimestamp(icmpModule, "dns resolution failed "+lib.Fields("host", host, "error", err.Error()), true))
		}
		return false
	}

	var authoritative *lib.Authoritative // for the JSON document; text mode prints its line below
	if *jsonoutput {
		authoritative = dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(timeout))
	} else {
		fmt.Println(lib.LogWithTimestamp(icmpModule, "dns resolved "+lib.Fields("host", host, "addresses", len(addrs), "ips", "["+strings.Join(addrStrings(addrs), ",")+"]", "time", resolveTime), false))
		dns.PrintAuthoritative(icmpModule, dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(timeout)))
	}
	output.DNSLookup = lib.DNSLookup{
		Hostname:          host,
		Success:           true,
		ResolvedAddresses: addrStrings(addrs),
		TimeTaken:         resolveTime.Microseconds(),
		Authoritative:     authoritative,
	}

	pinger := newPinger(iterations, delay, *throttle, timeout, payload_size)
	if !*jsonoutput {
		// Each request is logged as it finishes; JSON reports them all at the end.
		pinger.OnReply = func(r ping.Reply) {
			if r.Err != nil && isSocketError(r.Err) {
				return // said once, at the end
			}
			line, lost := replyLine(r, wait)
			fmt.Println(lib.LogWithTimestamp(icmpModule, line, lost))
		}
	}
	pingStart := time.Now()
	replies, err := pinger.Run(ctx, addrs...)
	if err != nil && ctx.Err() == nil {
		// nothing was sent: go-net refused the settings
		if *jsonoutput {
			output.Error = err.Error()
			printJSON()
		} else {
			fmt.Println(lib.LogWithTimestamp(icmpModule, "ping failed "+lib.Fields("host", host, "error", err.Error()), true))
		}
		return false
	}

	planned := iterations * len(addrs)
	interrupted := ctx.Err() != nil
	sum := ping.Summarize(replies)
	sockErrs := socketErrors(replies)
	ok = !interrupted && sum.Received == planned
	if !*jsonoutput {
		for _, e := range sockErrs {
			fmt.Println(lib.LogWithTimestamp(icmpModule, "ping failed "+lib.Fields("host", host, "error", e, "note", "could not open an ICMP socket: see "+permissionsPage), true))
		}
		durations := make([]time.Duration, 0, len(replies))
		for _, r := range replies {
			if r.Err == nil {
				durations = append(durations, r.RTT)
			}
		}
		if interrupted {
			fmt.Println(pace.InterruptedLine(icmpModule, len(replies), planned, pingStart))
			fmt.Println(lib.LogStats(icmpModule, durations, len(replies)))
		} else {
			fmt.Println(lib.LogStats(icmpModule, durations, planned))
		}
		fmt.Println(lib.LogWithTimestamp(icmpModule, "done "+lib.Fields("packets_lost", sum.Lost(), "stddev_ms", fmt.Sprintf("%.3f", float64(sum.StdDev)/float64(time.Millisecond)), "resolve_time", resolveTime, "total_time", time.Since(start)), false))
		return ok
	}
	stats := make([]lib.ICMPStats, 0, len(replies))
	for _, r := range replies {
		stats = append(stats, icmpStat(r, wait))
	}
	output.Stats = stats
	var notes []string
	if interrupted {
		notes = append(notes, pace.InterruptedNote(len(replies), planned))
	}
	notes = append(notes, sockErrs...)
	output.Error = strings.Join(notes, "; ")
	printJSON()
	return ok
}
