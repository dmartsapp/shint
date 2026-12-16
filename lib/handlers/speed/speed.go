// Package speed is shint's speed command and the conversions listen speed
// shares with it (#118): the throughput between two machines, both running
// shint, measured by go-net's speed module.
package speed

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"net"
	"net/netip"
	"strconv"
	"strings"
	"time"

	gospeed "github.com/dmartsapp/go-net/speed"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/dns"
)

const module = "speed"

// DefaultPort (5201) is the port the examples use: iperf3's, which people
// already open in their firewalls for this.
const DefaultPort = 5201

// Options are speed's flags, as main_speed.go read them.
type Options struct {
	Reverse, Bidir bool // --reverse: the far machine sends; --bidir: both at once
	UDP            bool
	Streams        int
	Duration       time.Duration
	Interval       time.Duration
	Omit           time.Duration
	Bitrate        int64 // bits a second in each direction; 0: TCP as fast as it goes
	BlockSize      int   // 0: go-net's default for the protocol
}

// Check is what the flags must be before anything is sent: the rules
// go-net's client keeps, said in flag names.
func (o Options) Check() error {
	switch {
	case o.Reverse && o.Bidir:
		return errors.New("--reverse and --bidir cannot be used together: --bidir already runs both directions")
	case o.Streams < 1 || o.Streams > gospeed.MaxStreams:
		return fmt.Errorf("--streams must be 1 to %d", gospeed.MaxStreams)
	case o.Duration <= 0:
		return errors.New("--duration must be at least 1 second")
	case o.Interval < gospeed.MinInterval:
		return fmt.Errorf("--interval must be at least %s", gospeed.MinInterval)
	case o.Omit < 0 || o.Omit >= o.Duration:
		return errors.New("--omit must be from 0 to less than --duration")
	case o.Bitrate < 0:
		return errors.New("--bitrate must not be negative")
	case o.UDP && o.Bitrate == 0:
		return errors.New("--udp needs --bitrate (100M, 1G ...): without a rate it would flood the path")
	case o.UDP && o.BlockSize != 0 && (o.BlockSize < gospeed.MinUDPSize || o.BlockSize > gospeed.MaxUDPSize):
		return fmt.Errorf("--bs for UDP is a datagram's payload: %d to %d bytes", gospeed.MinUDPSize, gospeed.MaxUDPSize)
	case !o.UDP && (o.BlockSize < 0 || o.BlockSize > gospeed.MaxTCPBlock):
		return fmt.Errorf("--bs for TCP is one write: up to %s", BytesText(gospeed.MaxTCPBlock))
	}
	return nil
}

func (o Options) direction() gospeed.Direction {
	switch {
	case o.Bidir:
		return gospeed.Both
	case o.Reverse:
		return gospeed.Download
	}
	return gospeed.Upload
}

// ParseBitrate reads a rate in bits a second: a number with an optional K,
// M, G or T (thousands, as rates are counted, not 1024s), such as 100M or
// 1.5G.
func ParseBitrate(name, v string) (int64, error) {
	s := strings.TrimSpace(v)
	mult := 1.0
	if s != "" {
		switch strings.ToUpper(s[len(s)-1:]) {
		case "K":
			mult = 1e3
		case "M":
			mult = 1e6
		case "G":
			mult = 1e9
		case "T":
			mult = 1e12
		}
		if mult != 1 {
			s = s[:len(s)-1]
		}
	}
	// ParseFloat takes "NaN" and "Inf" too. NaN passes every comparison, and
	// int64(NaN) is 0 on arm64 (no pacing at all) and the most negative int64 on amd64.
	f, err := strconv.ParseFloat(s, 64)
	if err != nil || math.IsNaN(f) || f < 0 || math.IsInf(f, 0) || f*mult > 1e15 {
		return 0, fmt.Errorf("%s must be a rate in bits a second such as 100M, 1.5G or 800K, not %q", name, v)
	}
	return int64(f * mult), nil
}

// BitsText is a rate as people read it: 941.2Mbit/s, 1.25Gbit/s.
func BitsText(bps float64) string {
	for _, u := range []struct {
		div  float64
		name string
	}{{1e12, "Tbit/s"}, {1e9, "Gbit/s"}, {1e6, "Mbit/s"}, {1e3, "Kbit/s"}} {
		if bps >= u.div {
			v := bps / u.div
			if v >= 100 {
				return fmt.Sprintf("%.1f%s", v, u.name)
			}
			return fmt.Sprintf("%.2f%s", v, u.name)
		}
	}
	return fmt.Sprintf("%.0fbit/s", bps)
}

// BytesText is a byte count in binary units: 112.2MiB.
func BytesText(n int64) string {
	const unit = 1024
	if n < unit {
		return fmt.Sprintf("%dB", n)
	}
	v, suffix := float64(n), ""
	for _, s := range []string{"KiB", "MiB", "GiB", "TiB"} {
		v /= unit
		suffix = s
		if v < unit {
			break
		}
	}
	return fmt.Sprintf("%.1f%s", v, suffix)
}

// Settings is the test as it ran.
func Settings(r *gospeed.Result) *lib.SpeedSettings {
	p := "tcp"
	if r.UDP {
		p = "udp"
	}
	return &lib.SpeedSettings{Direction: r.Direction.String(), Protocol: p, Streams: r.Streams,
		DurationMs: r.Duration.Milliseconds(), IntervalMs: r.Interval.Milliseconds(), OmitMs: r.Omit.Milliseconds(),
		BitsPerSecond: r.Bitrate, BlockSizeBytes: r.BlockSize}
}

// count is a go-net count in shint's JSON.
func count(c gospeed.Count, udp bool) lib.SpeedCount {
	out := lib.SpeedCount{Stream: c.Stream, Bytes: c.Bytes, Duration: c.Duration.Microseconds(), BitsPerSecond: int64(c.BitsPerSecond())}
	if udp {
		got, lost, ooo := c.Packets, c.Lost, c.OutOfOrder
		pct := math.Round(c.LossPercent()*1000) / 1000
		jitter := float64(c.Jitter.Nanoseconds()) / 1e3
		out.Datagrams, out.Lost, out.LossPercent, out.OutOfOrder, out.Jitter = &got, &lost, &pct, &ooo, &jitter
	}
	return out
}

// Stats is a result's directions in shint's JSON: upload first.
func Stats(r *gospeed.Result) []lib.SpeedStats {
	var out []lib.SpeedStats
	for _, f := range []*gospeed.Flow{r.Upload, r.Download} {
		if f == nil {
			continue
		}
		st := lib.SpeedStats{Direction: f.Direction.String(), SpeedCount: count(f.Sum, r.UDP), SentBytes: f.SentBytes,
			Intervals: make([]lib.SpeedInterval, 0, len(f.Intervals))}
		if r.UDP {
			n := f.SentPackets
			st.SentDatagrams = &n
		}
		if len(f.Streams) > 1 {
			for _, c := range f.Streams {
				st.Streams = append(st.Streams, count(c, r.UDP))
			}
		}
		for _, iv := range f.Intervals {
			si := lib.SpeedInterval{Index: iv.Index, Start: iv.Start.Microseconds(), End: iv.End.Microseconds(), Omitted: iv.Omitted, SpeedCount: count(iv.Sum, r.UDP)}
			if len(iv.Streams) > 1 {
				for _, c := range iv.Streams {
					si.Streams = append(si.Streams, count(c, r.UDP))
				}
			}
			st.Intervals = append(st.Intervals, si)
		}
		out = append(out, st)
	}
	return out
}

// CountFields are a count's key=value pairs for a text line: bytes and rate,
// and for UDP what was lost, out of order and the jitter.
func CountFields(c gospeed.Count, udp bool) []any {
	f := []any{"bytes", BytesText(c.Bytes), "bitrate", BitsText(c.BitsPerSecond())}
	if udp {
		f = append(f, "datagrams", c.Packets, "lost", c.Lost, "loss", fmt.Sprintf("%.2f%%", c.LossPercent()),
			"out_of_order", c.OutOfOrder, "jitter", c.Jitter.Round(time.Microsecond))
	}
	return f
}

// Run measures the throughput to host's speed listener on port, and prints
// it interval by interval and in total. It reports false when the name could
// not be looked up, the listener refused the test or could not be reached, or
// the test failed or was interrupted (Ctrl+C) before the end.
func Run(ctx context.Context, jsonoutput *bool, host string, port int, o Options) (ok bool) {
	start, cstart := time.Now(), clock.Now()
	output := lib.JSONOutput{ModuleName: module, StartTime: start.UnixMicro(),
		InputParams: lib.InputParams{Mode: module, Interface: lib.SourceLabel(), Host: host, FromPort: port, ToPort: port, Protocol: protocolName(o.UDP)}}
	emit := func(errText string) bool {
		if *jsonoutput {
			end := time.Now()
			output.EndTime, output.TotalTimeTaken, output.Error = end.UnixMicro(), end.Sub(start).Microseconds(), errText
			if output.Stats == nil {
				output.Stats = []lib.SpeedStats{}
			}
			js, _ := json.MarshalIndent(output, "", "  ")
			fmt.Println(string(js))
		}
		return errText == ""
	}

	dnsCtx, cancel := context.WithTimeout(ctx, gospeed.HandshakeTimeout)
	addrs, err := lib.ResolveAddrs(dnsCtx, host)
	cancel()
	if err != nil {
		output.DNSLookup = lib.DNSLookup{Hostname: host, Error: err.Error(), TimeTaken: clock.Since(cstart).Microseconds()}
		if !*jsonoutput {
			fmt.Println(lib.LogWithTimestamp(module, "dns resolution failed "+lib.Fields("host", host, "error", err.Error(), "time", time.Since(start)), true))
		}
		return emit(err.Error())
	}
	ips := lib.AddrStrings(addrs)
	output.DNSLookup = lib.DNSLookup{Hostname: host, Success: true, ResolvedAddresses: ips, TimeTaken: clock.Since(cstart).Microseconds()}
	if !*jsonoutput {
		fmt.Println(lib.LogWithTimestamp(module, "dns resolved "+lib.Fields("host", host, "addresses", len(addrs), "ips", "["+strings.Join(ips, ",")+"]", "time", time.Since(start)), false))
		if _, err := netip.ParseAddr(host); err != nil {
			dns.PrintAuthoritative(module, dns.FindAuthoritative(ctx, host, dns.AuthoritativeTimeout(int(gospeed.HandshakeTimeout/time.Second))))
		}
	}

	c := &gospeed.Client{Direction: o.direction(), Streams: o.Streams, Duration: o.Duration, Interval: o.Interval,
		Omit: o.Omit, UDP: o.UDP, Bitrate: o.Bitrate, BlockSize: o.BlockSize, Source: lib.SourcePicker()}
	if !*jsonoutput {
		c.OnInterval = func(iv gospeed.Interval) {
			f := []any{"direction", iv.Direction, "time", fmt.Sprintf("%.2f-%.2fs", iv.Start.Seconds(), iv.End.Seconds())}
			f = append(f, CountFields(iv.Sum, o.UDP)...)
			if iv.Omitted {
				f = append(f, "omitted", true)
			}
			fmt.Println(lib.LogWithTimestamp(module, "interval "+lib.Fields(f...), false))
		}
	}
	// A test measures one path: the first address that connects, as a
	// connection to the name would use.
	var res *gospeed.Result
	var server netip.AddrPort
	for i, a := range addrs {
		server = netip.AddrPortFrom(a, uint16(port)) //nolint:gosec // G115: a port, checked 1 to 65535 by the command
		if !*jsonoutput {
			fmt.Println(lib.LogWithTimestamp(module, "start "+lib.Fields("server", server, "direction", o.direction(), "protocol", protocolName(o.UDP),
				"streams", o.Streams, "duration", o.Duration, "interval", o.Interval), false))
		}
		res, err = c.Run(ctx, server)
		var op *net.OpError
		if err != nil && res == nil && i < len(addrs)-1 && ctx.Err() == nil && errors.As(err, &op) && op.Op == "dial" {
			if !*jsonoutput {
				fmt.Println(lib.LogWithLevel(module, lib.LevelWarn, "could not connect, trying the next address "+lib.Fields("server", server, "error", lib.ExplainError(err))))
			}
			continue
		}
		break
	}
	output.InputParams.Host = host
	if res != nil {
		output.InputParams.Speed = Settings(res)
		output.Stats = Stats(res)
	}
	if err != nil {
		what := "failed"
		switch {
		case errors.Is(err, gospeed.ErrRefused):
			what = "refused"
		case ctx.Err() != nil:
			what, err = "interrupted", errors.New("interrupted before the test ended")
		}
		if what == "refused" {
			if !*jsonoutput {
				fmt.Println(lib.LogWithTimestamp(module, "refused "+lib.Fields("server", server, "reason", Reason(err)), true))
			}
			return emit(Reason(err))
		}
		if !*jsonoutput {
			fmt.Println(lib.LogWithTimestamp(module, what+" "+lib.Fields("server", server, "error", lib.ExplainError(err)), true))
		}
		return emit(err.Error())
	}
	if !*jsonoutput {
		for _, f := range []*gospeed.Flow{res.Upload, res.Download} {
			if f == nil {
				continue
			}
			if len(f.Streams) > 1 {
				for _, s := range f.Streams {
					fmt.Println(lib.LogWithTimestamp(module, "stream "+lib.Fields(append([]any{"direction", f.Direction, "stream", s.Stream}, CountFields(s, res.UDP)...)...), false))
				}
			}
			fields := []any{"direction", f.Direction, "duration", f.Sum.Duration.Round(time.Millisecond)}
			fields = append(fields, CountFields(f.Sum, res.UDP)...)
			fields = append(fields, "sent", BytesText(f.SentBytes))
			if res.UDP {
				fields = append(fields, "sent_datagrams", f.SentPackets)
			}
			fmt.Println(lib.LogWithTimestamp(module, "result "+lib.Fields(fields...), false))
		}
	}
	return emit("")
}

func protocolName(udp bool) string {
	if udp {
		return "udp"
	}
	return "tcp"
}

// Reason is the listener's own words for a refusal: err's text without the
// "the server refused the test: " it starts with.
func Reason(err error) string {
	return strings.TrimPrefix(err.Error(), gospeed.ErrRefused.Error()+": ")
}
