package telnet

import (
	"context"
	"encoding/json"
	"fmt"
	"net/netip"
	"strings"
	"time"

	"github.com/dmartsapp/go-net/telnet"
	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/dns"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/pace"
)

const telnetModule = "telnet"

// maxInFlightAttempts is the most attempts that wait for a connection at once
// with --delay 0: each holds a socket, and --count 3000 --delay 0 would
// otherwise open three thousand. lib.InFlightLimit lowers it where the process
// may open few files.
const maxInFlightAttempts = 500

// newChecker turns the shared flags into a go-net Checker (#86). --delay 0
// runs the attempts at once, as many as the in-flight limit allows: a load
// test. Any other delay runs them strictly one at a time, each starting
// --delay milliseconds after the previous one ended, so they never overlap
// however slow the target: a probe. --throttle is one at a time too, each
// wait a random 0-10 seconds. The first attempt starts at once.
func newChecker(iterations, delay int, throttle bool, timeout int) *telnet.Checker {
	c := &telnet.Checker{
		Count:       iterations,
		Timeout:     time.Duration(timeout) * time.Second,
		MaxInFlight: lib.InFlightLimit(maxInFlightAttempts),
		Source:      lib.SourcePicker(),
	}
	switch {
	case throttle:
		c.FromEnd, c.Interval, c.Jitter = true, -1, 10*time.Second
	case delay == 0:
		c.Interval = -1 // go-net reads 0 as its 1 second default
	default:
		c.FromEnd, c.Interval = true, time.Duration(delay)*time.Millisecond
	}
	return c
}

// stat is one attempt's JSON entry.
func stat(r telnet.Result) lib.TelnetStats {
	s := lib.TelnetStats{
		Address:   r.Addr.Addr().String(),
		Success:   r.Err == nil,
		SentTime:  r.Start.UnixMicro(),
		TimeTaken: r.Took.Microseconds(),
	}
	if r.Err != nil {
		s.Error = lib.ExplainError(r.Err)
	} else {
		s.RecvTime = r.Start.Add(r.Took).UnixMicro()
	}
	return s
}

// line is the text line an attempt is logged with.
func line(r telnet.Result, iterations int) string {
	fields := []any{"host", r.Addr.Addr().String(), "port", r.Addr.Port(), "attempt", fmt.Sprintf("%d/%d", r.Seq, iterations), "time", r.Took}
	if r.Err != nil {
		return lib.LogWithTimestamp(telnetModule, "connect failed "+lib.Fields(append(fields, "error", lib.ExplainError(r.Err))...), true)
	}
	return lib.LogWithTimestamp(telnetModule, "connect ok "+lib.Fields(fields...), false)
}

// Run checks TCP connectivity to host:port, once per resolved address per
// iteration. timeout (seconds) is what each connection attempt - and the DNS
// lookup - gets to complete; it is not a budget for the whole run, which
// --count and --delay stretch well past it.
//
// It reports true only if the DNS lookup and every attempt succeeded, which
// the caller turns into the process exit status. ctx is cancelled by Ctrl+C
// and nothing else - never a deadline; a cancelled run reports how far it got.
func Run(ctx context.Context, jsonoutput *bool, iterations int, delay int, throttle *bool, timeout int, payload_size int, port int, host string) (ok bool) {
	output := lib.JSONOutput{}
	output.InputParams = lib.InputParams{
		Mode:      telnetModule,
		Interface: lib.SourceLabel(),
		Host:      host,
		FromPort:  port,
		ToPort:    port,
		Protocol:  "tcp",
		Timeout:   timeout,
		Count:     iterations,
		Delay:     delay,
		Payload:   payload_size,
		Throttle:  *throttle,
	}
	output.ModuleName = telnetModule
	istart := time.Now()
	finish := func() {
		if *jsonoutput {
			output.EndTime = time.Now().UnixMicro()
			output.TotalTimeTaken = output.EndTime - output.StartTime
			JS, _ := json.MarshalIndent(output, "", "  ")
			fmt.Println(string(JS))
		} else {
			fmt.Println(lib.LogWithTimestamp(telnetModule, "done "+lib.Fields("total_time", time.Since(istart)), false))
		}
	}

	dnsCtx, cancelDNS := context.WithTimeout(ctx, time.Duration(timeout)*time.Second)
	addrs, err := lib.ResolveAddrs(dnsCtx, host)
	cancelDNS()
	if err != nil {
		if *jsonoutput {
			output.DNSLookup = lib.DNSLookup{Hostname: host, Success: false, Error: err.Error(), TimeTaken: time.Since(istart).Microseconds()}
		} else {
			fmt.Println(lib.LogWithTimestamp(telnetModule, "dns resolution failed "+lib.Fields("host", host, "error", err.Error(), "time", time.Since(istart)), true))
			fmt.Println(lib.LogStats(telnetModule, nil, iterations))
		}
		finish()
		return false
	}
	ips := lib.AddrStrings(addrs)
	if *jsonoutput {
		output.DNSLookup = lib.DNSLookup{
			Hostname:          host,
			Success:           true,
			ResolvedAddresses: ips,
			TimeTaken:         time.Since(istart).Microseconds(),
			Authoritative:     dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(timeout)),
		}
		output.StartTime = istart.UnixMicro()
	} else {
		fmt.Println(lib.LogWithTimestamp(telnetModule, "dns resolved "+lib.Fields("host", host, "addresses", len(addrs), "ips", "["+strings.Join(ips, ",")+"]", "time", time.Since(istart)), false))
		dns.PrintAuthoritative(telnetModule, dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(timeout)))
	}

	dsts := make([]netip.AddrPort, len(addrs))
	for i, a := range addrs {
		dsts[i] = netip.AddrPortFrom(a, uint16(port))
	}
	checker := newChecker(iterations, delay, *throttle, timeout)
	if !*jsonoutput {
		checker.OnResult = func(r telnet.Result) { fmt.Println(line(r, iterations)) }
	}
	results, _ := checker.Run(ctx, dsts...)

	planned := iterations * len(dsts)
	completed := len(results)
	interrupted := ctx.Err() != nil && completed < planned
	var times []time.Duration
	stats := make([]lib.TelnetStats, 0, completed)
	for _, r := range results {
		if r.Err == nil {
			times = append(times, r.Took)
		}
		stats = append(stats, stat(r))
	}
	output.Stats = stats
	ok = len(times) == planned
	if interrupted {
		output.Error = pace.InterruptedNote(completed, planned)
	}
	if !*jsonoutput {
		if interrupted {
			fmt.Println(pace.InterruptedLine(telnetModule, completed, planned, istart))
			fmt.Println(lib.LogStats(telnetModule, times, completed))
		} else {
			fmt.Println(lib.LogStats(telnetModule, times, planned))
		}
	}
	finish()
	return ok
}
