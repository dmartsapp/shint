// Package lib holds the pieces shared by more than one command handler: name
// resolution, the single-port TCP dial, argument validators and latency
// statistics here, and in output.go the JSON output types and the text log
// format that keep every command's output consistent.
//
// It knows nothing about cobra or the process: handlers call into it, never
// the other way around. See docs/src/tech-architecture.md.
package lib

import (
	"context"
	"errors"
	"fmt"
	"net"
	"net/netip"
	"slices"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/dmartsapp/go-net/telnet"
	"github.com/dmartsapp/shint/v4/lib/clock"
)

const (
	// DATETIMEFORMAT is the timestamp layout at the start of every text log
	// line: Go's time.UnixDate, e.g. "Sun Sep 20 01:26:48 MDT 2026".
	DATETIMEFORMAT string = time.UnixDate
	// Protocol is the network IsPortUp dials.
	Protocol string = "tcp"
)

// ResolveName resolves name to its IP addresses as strings - IPv4 and IPv6
// alike (see NetworkType). ctx bounds the lookup; callers derive it from
// --timeout, and never from anything wider than the lookup itself.
func ResolveName(ctx context.Context, name string) ([]string, error) {
	// A literal address with a zone (fe80::1%eth0) is used as given: the
	// resolver would drop the zone, and without it the system cannot tell
	// which link to use.
	if a, err := netip.ParseAddr(name); err == nil && a.Zone() != "" {
		if !FamilyAllows(net.IP(a.AsSlice())) {
			return nil, fmt.Errorf("%s has no %s address", name, FamilyName())
		}
		return []string{a.String()}, nil
	}
	LogVerbose("resolve", "starting "+Fields("host", name, "family", NetworkType))
	start := clock.Now()
	var resolver net.Resolver
	ipaddresses, err := resolver.LookupIP(ctx, NetworkType, name)
	var addresses = make([]string, 0)
	for _, address := range ipaddresses {
		addresses = append(addresses, address.String())
	}
	if err != nil {
		LogVerbose("resolve", "failed "+Fields("host", name, "time", clock.Since(start), "error", err.Error()))
	} else {
		LogVerbose("resolve", "returned "+Fields("host", name, "addresses", "["+strings.Join(addresses, ",")+"]", "time", clock.Since(start)))
	}
	return addresses, err
}

// ResolveNameToIPs is ResolveName returning parsed net.IP values, for callers
// that need the addresses themselves rather than their text.
func ResolveNameToIPs(ctx context.Context, name string) ([]net.IP, error) {
	LogVerbose("resolve", "starting "+Fields("host", name, "family", NetworkType))
	start := clock.Now()
	var resolver net.Resolver
	addresses, err := resolver.LookupIP(ctx, NetworkType, name)
	if err != nil {
		LogVerbose("resolve", "failed "+Fields("host", name, "time", clock.Since(start), "error", err.Error()))
	} else {
		strs := make([]string, len(addresses))
		for i, a := range addresses {
			strs[i] = a.String()
		}
		LogVerbose("resolve", "returned "+Fields("host", name, "addresses", "["+strings.Join(strs, ",")+"]", "time", clock.Since(start)))
	}
	return addresses, err
}

// GetMinAvgMax returns the smallest, mean and largest of stats. stats must not
// be empty; callers (LogStats) check before calling.
func GetMinAvgMax(stats []time.Duration) (time.Duration, time.Duration, time.Duration) {
	max := slices.Max(stats)
	min := slices.Min(stats)
	var avg int
	for _, stat := range stats {
		avg += int(stat.Nanoseconds())
	}
	return min, time.Duration(avg / len(stats)), max
}

// SortTimeDurationSlice sorts *stats ascending, in place. Nothing in the
// commands uses it today; it is exercised by the tests only.
func SortTimeDurationSlice(stats *[]time.Duration) {
	sort.SliceStable(*stats, func(i, j int) bool {
		return ((*stats)[i] <= (*stats)[j])
	})
}

// IsPortUp attempts a TCP connection to host:port, bounded by whichever of
// timeout (seconds) or ctx's own deadline/cancellation comes first. Using
// DialContext (rather than a bare Dial with only dialer.Timeout) means a
// caller scanning many ports - nmap's port range in particular - can cancel
// or expire ctx once and have every in-flight and not-yet-started dial stop
// promptly, instead of each one running out its full per-dial timeout.
//
// host must be an address (callers look names up first, so each address is
// checked on its own); the check is go-net's telnet.Checker.Check, from the
// --interface address when there is one.
func IsPortUp(ctx context.Context, host string, port int, timeout int) (bool, error) {
	addr, err := netip.ParseAddr(host)
	if err != nil {
		return false, fmt.Errorf("%q is not an IP address", host)
	}
	if port < 1 || port > 65535 {
		return false, fmt.Errorf("port must be between 1 and 65535, got %d", port)
	}
	c := telnet.Checker{Timeout: time.Duration(timeout) * time.Second, Source: SourcePicker()}
	r := c.Check(ctx, netip.AddrPortFrom(addr, uint16(port)))
	return r.Err == nil, r.Err
}

// ResolveAddrs looks host up within ctx, keeping to -4/-6 (NetworkType), and
// returns each address once. An address is used as given: the resolver would
// drop a link-local address's zone (fe80::1%eth0), and without it the system
// cannot tell which link to use - so one without a zone is refused, saying
// so, unless --interface names the link.
func ResolveAddrs(ctx context.Context, host string) ([]netip.Addr, error) {
	if a, err := netip.ParseAddr(host); err == nil {
		a = a.Unmap()
		if !FamilyAllows(net.IP(a.AsSlice())) {
			return nil, fmt.Errorf("%s has no %s address", host, FamilyName())
		}
		if a.Is6() && a.IsLinkLocalUnicast() && a.Zone() == "" && sourceAddrs == nil {
			return nil, fmt.Errorf("%s is a link-local address: name the interface it is on, as %s%%eth0 (shint ip lists them), or use --interface", host, host)
		}
		return []netip.Addr{a}, nil
	}
	ips, err := ResolveNameToIPs(ctx, host)
	if err != nil {
		var dnsErr *net.DNSError
		if NetworkType != "ip" && errors.As(err, &dnsErr) && strings.Contains(dnsErr.Err, "no suitable address") {
			return nil, fmt.Errorf("%s has no %s address", host, FamilyName())
		}
		return nil, err
	}
	seen := map[netip.Addr]bool{}
	var out []netip.Addr
	for _, ip := range ips {
		a, ok := netip.AddrFromSlice(ip)
		if !ok || !FamilyAllows(ip) {
			continue
		}
		if a = a.Unmap(); !seen[a] {
			seen[a] = true
			out = append(out, a)
		}
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("%s has no %s address", host, FamilyName())
	}
	return out, nil
}

// AddrStrings is addrs as text, for log lines and JSON.
func AddrStrings(addrs []netip.Addr) []string {
	out := make([]string, len(addrs))
	for i, a := range addrs {
		out[i] = a.String()
	}
	return out
}

// ValidatePort parses raw as a TCP/UDP port number and ensures it falls within the valid range.
func ValidatePort(raw string) (int, error) {
	port, err := strconv.Atoi(raw)
	if err != nil {
		return 0, fmt.Errorf("invalid port number %q", raw)
	}
	if port < 1 || port > 65535 {
		return 0, fmt.Errorf("port must be between 1 and 65535, got %d", port)
	}
	return port, nil
}

// RequirePositive validates that a flag's integer value is at least 1.
func RequirePositive(name string, value int) error {
	if value < 1 {
		return fmt.Errorf("--%s must be a positive integer, got %d", name, value)
	}
	return nil
}

const (
	// MaxTimeoutSeconds and MaxDelayMilliseconds are one day. --timeout and --delay
	// become a time.Duration of nanoseconds, which overflows above about 292 years:
	// a huge value silently turned into a wait that has already run out. A day is
	// far beyond any check anyone waits for, and nothing near overflow.
	MaxTimeoutSeconds    = 24 * 60 * 60
	MaxDelayMilliseconds = 24 * 60 * 60 * 1000
)

// RequireTimeout validates --timeout for a command that waits on the network: 1 to
// MaxTimeoutSeconds.
func RequireTimeout(value int) error {
	if value < 1 || value > MaxTimeoutSeconds {
		return fmt.Errorf("--timeout must be between 1 and %d seconds (a day), got %d", MaxTimeoutSeconds, value)
	}
	return nil
}

// RequireIdleTimeout validates --timeout for a listener, where it is an idle
// timeout and 0 means none: 0 to MaxTimeoutSeconds.
func RequireIdleTimeout(value int) error {
	if value < 0 || value > MaxTimeoutSeconds {
		return fmt.Errorf("--timeout must be between 0 (no timeout) and %d seconds (a day), got %d", MaxTimeoutSeconds, value)
	}
	return nil
}

// RequireDelay validates --delay: 0 to MaxDelayMilliseconds.
func RequireDelay(value int) error {
	if value < 0 || value > MaxDelayMilliseconds {
		return fmt.Errorf("--delay must be between 0 and %d milliseconds (a day), got %d", MaxDelayMilliseconds, value)
	}
	return nil
}

// MaxByteSize is the largest size ParseByteSize takes: 1 TiB, far beyond any
// body anyone keeps in memory, and nowhere near overflow.
const MaxByteSize = 1 << 40

// ParseByteSize reads a size flag: a whole number of bytes, or one with a K, M
// or G suffix (KiB, MiB, GiB - powers of 1024; a trailing B or iB is allowed,
// in any case). 0 is allowed: a flag gives it its meaning ("no limit").
func ParseByteSize(name, value string) (int64, error) {
	v := strings.ToUpper(strings.TrimSpace(value))
	v = strings.TrimSuffix(strings.TrimSuffix(v, "B"), "I")
	unit := int64(1)
	switch {
	case strings.HasSuffix(v, "K"):
		unit, v = 1<<10, strings.TrimSuffix(v, "K")
	case strings.HasSuffix(v, "M"):
		unit, v = 1<<20, strings.TrimSuffix(v, "M")
	case strings.HasSuffix(v, "G"):
		unit, v = 1<<30, strings.TrimSuffix(v, "G")
	}
	n, err := strconv.ParseInt(v, 10, 64)
	if err != nil || n < 0 || n > MaxByteSize/unit {
		return 0, fmt.Errorf("--%s must be a size in bytes - 0, 10485760, 10M, 512K, 1G - up to 1T, got %q", name, value)
	}
	return n * unit, nil
}

// RequireNonNegative validates a flag whose 0 is meaningful ("no limit"), so only
// a negative value is a mistake.
func RequireNonNegative(name string, value int) error {
	if value < 0 {
		return fmt.Errorf("--%s must be 0 or a positive integer, got %d", name, value)
	}
	return nil
}

// InFlightLimit is how many network operations a command may have running at once:
// at most max, and never more than half of what the process's descriptor limit
// allows. The other half is for standard streams, resolver sockets and the rest of
// the runtime; without that margin a run that starts every attempt at once (--count
// 3000 --delay 0, or a scan of a filtered host) runs out of file descriptors and
// the surplus attempts fail with "too many open files" - blamed on the target.
func InFlightLimit(max int) int {
	limit, ok := descriptorLimit()
	return inFlightLimit(max, limit, ok)
}

// inFlightLimit is InFlightLimit for a given descriptor limit (ok false: unknown).
func inFlightLimit(max int, limit uint64, ok bool) int {
	if !ok {
		return max
	}
	half := limit / 2
	if half < 4 {
		half = 4 // some progress is better than none, however low the limit
	}
	if half > uint64(max) { //nolint:gosec // G115: max is a positive count
		return max
	}
	return int(half)
}

// ConvertIPToStringSlice returns the text form of each address; nil for an
// empty input.
func ConvertIPToStringSlice(ips []net.IP) []string {
	var result []string
	for _, ip := range ips {
		result = append(result, ip.String())
	}
	return result
}
