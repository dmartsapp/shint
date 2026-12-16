package udp

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/netip"
	"strings"
	"time"

	"github.com/dmartsapp/go-net/udp"
	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/dns"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/pace"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

const udpModule = "udp"

// MaxUDPPayload is the most one UDP datagram carries: 65535 minus the 8-byte UDP
// header and the 20-byte IPv4 header. A bigger payload cannot be sent at all.
const MaxUDPPayload = 65507

// ValidatePayload rejects a --payload (the size of the generated filler) or a
// --data that no datagram can carry, before anything is sent: a negative size used
// to crash the handler with a panic, and a huge one asked it for memory it could
// not have. --payload is ignored when --data is given, so only one of them is
// checked.
func ValidatePayload(size int, data string) error {
	if data != "" {
		if len(data) > MaxUDPPayload {
			return fmt.Errorf("--data is %d bytes, but one UDP datagram carries at most %d", len(data), MaxUDPPayload)
		}
		return nil
	}
	if size < 0 || size > MaxUDPPayload {
		return fmt.Errorf("--payload for udp must be between 0 and %d bytes (the most one UDP datagram carries), got %d", MaxUDPPayload, size)
	}
	return nil
}

// ParseHexPayload decodes the value of udp's --hex flag into the bytes to send:
// pairs of hex digits, in either case, with spaces and colons ignored wherever they
// fall - so "00010203ff", "00 01 02 03 FF" and "00:01:02:03:ff" are the same five
// bytes. It is the unambiguous way to send a binary payload: --data is text as typed,
// and a backslash escape such as \x00 reaches shint as four ordinary characters.
//
// It refuses what it cannot read rather than guess: no digits at all (a datagram of
// zero bytes is --payload 0), an odd number of digits, a character that is not a hex
// digit (a "0x" prefix included), and more bytes than one datagram carries.
func ParseHexPayload(s string) ([]byte, error) {
	digits := make([]byte, 0, len(s))
	for _, r := range s {
		switch {
		case r == ' ' || r == ':':
		case r >= '0' && r <= '9', r >= 'a' && r <= 'f', r >= 'A' && r <= 'F':
			digits = append(digits, byte(r)) //nolint:gosec // G115: an ASCII hex digit, checked above
		default:
			return nil, fmt.Errorf("--hex: %q is not a hex digit (write the bytes as 00010203ff, or 00 01 02 03 ff, or 00:01:02:03:ff)", r)
		}
	}
	if len(digits) == 0 {
		return nil, fmt.Errorf("--hex needs at least one byte, as two hex digits (a datagram with no data is --payload 0)")
	}
	if len(digits)%2 != 0 {
		return nil, fmt.Errorf("--hex has %d hex digits, an odd number: every byte is two digits", len(digits))
	}
	if len(digits)/2 > MaxUDPPayload {
		return nil, fmt.Errorf("--hex is %d bytes, but one UDP datagram carries at most %d", len(digits)/2, MaxUDPPayload)
	}
	out := make([]byte, len(digits)/2)
	if _, err := hex.Decode(out, digits); err != nil {
		return nil, fmt.Errorf("--hex: %v", err) // unreachable: every character was checked above
	}
	return out, nil
}

// stateName is a probe's state as shint has always written it: open, closed,
// open|filtered, or error when the probe could not be made.
func stateName(st udp.State) string {
	switch st {
	case udp.Open:
		return "open"
	case udp.Closed:
		return "closed"
	case udp.OpenFiltered:
		return "open|filtered"
	default:
		return "error"
	}
}

// newProber turns the flags into a go-net Prober, paced as pace.Of says (#86).
func newProber(iterations, delay int, throttle bool, timeout int, payload []byte) *udp.Prober {
	p := pace.Of(delay, throttle)
	return &udp.Prober{
		Payload:     payload,
		Count:       iterations,
		Timeout:     time.Duration(timeout) * time.Second,
		MaxInFlight: pace.MaxInFlight(),
		Source:      lib.SourcePicker(),
		FromEnd:     p.FromEnd,
		Interval:    p.Interval,
		Jitter:      p.Jitter,
	}
}

// Run sends the probe iterations times to every address host resolves
// to. It reports false if the lookup failed or any probe found the port closed
// (the OS surfaced an ICMP port-unreachable) or hit an error. An "open|filtered"
// probe - no reply, no ICMP error - is inconclusive rather than a failure: many
// UDP services simply do not answer input they do not understand. ctx is
// cancelled by Ctrl+C and nothing else - never a deadline; a cancelled run
// reports how far it got. data is the payload exactly as it is sent - text from
// --data, or the bytes --hex decoded (a Go string holds any bytes); when it is empty
// the payload is payloadSize bytes of filler.
func Run(ctx context.Context, jsonoutput *bool, iterations int, delay int, throttle *bool, timeout int, payloadSize int, data string, port int, host string) (ok bool) {
	output := lib.JSONOutput{}
	payload := []byte(data)
	if len(payload) == 0 {
		payload = []byte(strings.Repeat("d", payloadSize))
	}
	output.InputParams = lib.InputParams{
		Mode:      udpModule,
		Interface: lib.SourceLabel(),
		Host:      host,
		FromPort:  port,
		ToPort:    port,
		Protocol:  "udp",
		Timeout:   timeout,
		Count:     iterations,
		Delay:     delay,
		Payload:   len(payload),
		Throttle:  *throttle,
	}
	output.ModuleName = udpModule
	istart := time.Now()
	cstart := clock.Now()
	dnsCtx, cancelDNS := context.WithTimeout(ctx, time.Duration(timeout)*time.Second)
	addrs, err := lib.ResolveAddrs(dnsCtx, host)
	cancelDNS()
	if err != nil {
		if *jsonoutput {
			output.DNSLookup = lib.DNSLookup{Hostname: host, Success: false, Error: err.Error(), TimeTaken: clock.Since(cstart).Microseconds()}
			JS, _ := json.MarshalIndent(output, "", "  ")
			fmt.Println(string(JS))
		} else {
			fmt.Println(lib.LogWithTimestamp(udpModule, "dns resolution failed "+lib.Fields("host", host, "error", err.Error(), "time", clock.Since(cstart)), true))
		}
		return false
	}
	ips := lib.AddrStrings(addrs)
	if !*jsonoutput {
		fmt.Println(lib.LogWithTimestamp(udpModule, "dns resolved "+lib.Fields("host", host, "addresses", len(addrs), "ips", "["+strings.Join(ips, ",")+"]", "time", clock.Since(cstart)), false))
		dns.PrintAuthoritative(udpModule, dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(timeout)))
	} else {
		output.DNSLookup = lib.DNSLookup{Hostname: host, Success: true, ResolvedAddresses: ips, TimeTaken: clock.Since(cstart).Microseconds(), Authoritative: dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(timeout))}
		output.StartTime = istart.UnixMicro()
	}

	dsts := make([]netip.AddrPort, len(addrs))
	for i, a := range addrs {
		dsts[i] = netip.AddrPortFrom(a, uint16(port)) //nolint:gosec // G115: a port, checked 1 to 65535 by the command
	}
	prober := newProber(iterations, delay, *throttle, timeout, payload)
	if !*jsonoutput {
		prober.OnResult = func(r udp.Result) {
			ip, attempt := r.Addr.Addr().String(), fmt.Sprintf("%d/%d", r.Seq, iterations)
			if r.State == udp.Failed {
				fmt.Println(lib.LogWithTimestamp(udpModule, "probe error "+lib.Fields("host", ip, "port", port, "attempt", attempt, "time", r.Took, "error", lib.ExplainError(r.Err)), true))
				return
			}
			// A closed port makes the run exit 1, so it is logged as the failed check it is; open and
			// open|filtered are not failures.
			fmt.Println(lib.LogWithTimestamp(udpModule, "probe "+stateName(r.State)+" "+lib.Fields("host", ip, "port", port, "attempt", attempt, "sent", r.Sent, "received", len(r.Reply), "time", r.Took), r.State == udp.Closed))
		}
	}
	results, _ := prober.Run(ctx, dsts...)

	planned := iterations * len(dsts)
	completed := len(results)
	interrupted := ctx.Err() != nil && completed < planned
	var openCount, failures int
	stats := make([]lib.UDPStats, 0, completed)
	for _, r := range results {
		switch r.State {
		case udp.Open:
			openCount++
		case udp.Closed, udp.Failed:
			failures++
		}
		stat := lib.UDPStats{
			Address:       r.Addr.Addr().String(),
			Port:          port,
			State:         stateName(r.State),
			Success:       r.State != udp.Failed,
			BytesSent:     r.Sent,
			BytesReceived: len(r.Reply),
			SentTime:      r.Start.UnixMicro(),
			RecvTime:      r.Start.Add(r.Took).UnixMicro(),
			TimeTaken:     r.Took.Microseconds(),
		}
		if len(r.Reply) > 0 {
			stat.ResponsePreview = term.Preview(r.Reply)
		}
		if r.Err != nil {
			stat.Error = lib.ExplainError(r.Err)
		}
		stats = append(stats, stat)
	}

	if *jsonoutput {
		output.Stats = stats
		output.EndTime = time.Now().UnixMicro()
		output.TotalTimeTaken = output.EndTime - output.StartTime
		if interrupted {
			output.Error = pace.InterruptedNote(completed, planned)
		}
		JS, _ := json.MarshalIndent(output, "", "  ")
		fmt.Println(string(JS))
	} else {
		sent := planned
		if interrupted {
			fmt.Println(pace.InterruptedLine(udpModule, completed, planned, istart))
			sent = completed
		}
		fmt.Println(lib.LogWithTimestamp(udpModule, "done "+lib.Fields("probes_sent", sent, "open", openCount, "total_time", time.Since(istart)), false))
	}
	return failures == 0 && !interrupted
}
