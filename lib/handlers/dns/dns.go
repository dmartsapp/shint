package dns

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"time"

	"golang.org/x/net/dns/dnsmessage"

	gonetdns "github.com/dmartsapp/go-net/dns"
	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/pace"
)

const dnsModule = "dns"

// dnsDefaultPort is where a DNS server listens unless @server says otherwise.
const dnsDefaultPort = "53"

// typeCAA has no constant in dnsmessage; it is decoded here (RFC 8659).
const typeCAA = dnsmessage.Type(257)

// dnsTypeNames are the record types "dns" can ask for.
var dnsTypeNames = []string{"A", "AAAA", "CNAME", "MX", "NS", "TXT", "SOA", "SRV", "PTR", "CAA"}

var dnsTypeByName = map[string]dnsmessage.Type{
	"A": dnsmessage.TypeA, "AAAA": dnsmessage.TypeAAAA, "CNAME": dnsmessage.TypeCNAME, "MX": dnsmessage.TypeMX,
	"NS": dnsmessage.TypeNS, "TXT": dnsmessage.TypeTXT, "SOA": dnsmessage.TypeSOA, "SRV": dnsmessage.TypeSRV,
	"PTR": dnsmessage.TypePTR, "CAA": typeCAA,
}

// typeName is a record type in dig's spelling: A, MX, ... and TYPE65 for one
// shint does not know by name.
func typeName(t dnsmessage.Type) string {
	for name, known := range dnsTypeByName {
		if known == t {
			return name
		}
	}
	return "TYPE" + strconv.Itoa(int(t))
}

// DNSQuery is what the command line asked: the name (already fully qualified),
// the record types, and where to ask.
type DNSQuery struct {
	Input   string // the name or address exactly as typed
	Name    string // the name asked for, fully qualified: "example.com."
	Types   []dnsmessage.Type
	Server  string // host or address after @; empty: the system's DNS servers
	Port    string // the server's port
	Reverse bool   // Name is the reverse (PTR) name of an IP address
}

// Options are the flags of "dns" that change how a question is asked.
type Options struct {
	ForceTCP  bool // --tcp: never use UDP
	NoRecurse bool // --no-recurse: clear the "recursion desired" bit
}

// ParseArgs reads "name [type] [@server]" (the type and the @server may come
// in either order after the name). An IP address as the name is a reverse
// lookup, like dig -x. Without a type a name is asked for its A and AAAA records
// (only one of them under -4 or -6), the way every other command looks at both
// families. Everything is checked before anything is sent.
func ParseArgs(args []string) (DNSQuery, error) {
	var name, typ, server string
	for _, a := range args {
		switch {
		case strings.HasPrefix(a, "@"):
			if server != "" {
				return DNSQuery{}, errors.New("only one @server can be given")
			}
			if server = a[1:]; server == "" {
				return DNSQuery{}, errors.New("@ needs a server: an address or a name, as in @1.1.1.1")
			}
		case name == "":
			name = a
		case typ == "":
			typ = strings.ToUpper(a)
		default:
			return DNSQuery{}, errors.New("too many arguments: expected a name, then optionally a type and an @server")
		}
	}
	q := DNSQuery{Input: name, Port: dnsDefaultPort}
	if name == "" {
		return q, errors.New("a name or an IP address is required")
	}

	var want dnsmessage.Type
	if typ != "" {
		t, ok := dnsTypeByName[typ]
		if !ok {
			return q, fmt.Errorf("unsupported record type %q (supported: %s)", typ, strings.Join(dnsTypeNames, ", "))
		}
		want = t
	}

	if addr, err := netip.ParseAddr(name); err == nil {
		if addr.Zone() != "" {
			return q, fmt.Errorf("invalid address %q: zone identifiers are not supported", name)
		}
		if want != 0 && want != dnsmessage.TypePTR {
			return q, fmt.Errorf("%s is an IP address, which can only be asked for its PTR record (its reverse name), not %s", name, typ)
		}
		q.Name, q.Types, q.Reverse = ReverseName(addr), []dnsmessage.Type{dnsmessage.TypePTR}, true
	} else {
		fq, err := normalizeDNSName(name)
		if err != nil {
			return q, err
		}
		q.Name = fq
		switch {
		case want != 0:
			q.Types = []dnsmessage.Type{want}
		case lib.NetworkType == "ip4":
			q.Types = []dnsmessage.Type{dnsmessage.TypeA}
		case lib.NetworkType == "ip6":
			q.Types = []dnsmessage.Type{dnsmessage.TypeAAAA}
		default:
			q.Types = []dnsmessage.Type{dnsmessage.TypeA, dnsmessage.TypeAAAA}
		}
	}

	if server != "" {
		host, port, err := parseDNSServer(server)
		if err != nil {
			return q, err
		}
		if err := lib.HostFamilyConflict(host); err != nil {
			return q, err
		}
		q.Server, q.Port = host, port
	}
	return q, nil
}

// normalizeDNSName checks a host name and returns it fully qualified (with the
// trailing dot). Labels are 1-63 characters and the whole name at most 253;
// letters, digits, hyphens, underscores (SRV names start with them) and the
// wildcard star are accepted. Non-ASCII names are refused rather than sent as
// raw bytes that no server would match: internationalized names go in their
// xn-- form.
func normalizeDNSName(s string) (string, error) {
	if s == "." {
		return ".", nil
	}
	name := strings.TrimSuffix(s, ".")
	if name == "" || strings.HasPrefix(name, ".") || strings.Contains(name, "..") {
		return "", fmt.Errorf("invalid name %q: empty label", s)
	}
	if len(name) > 253 {
		return "", fmt.Errorf("invalid name: %d characters is longer than the 253 a DNS name can have", len(name))
	}
	for _, label := range strings.Split(name, ".") {
		if len(label) > 63 {
			return "", fmt.Errorf("invalid name: the label %q is longer than 63 characters", label[:20]+"...")
		}
		for _, r := range label {
			switch {
			case r > 127:
				return "", fmt.Errorf("invalid name %q: internationalized names must be written in their xn-- (punycode) form", s)
			case r >= 'a' && r <= 'z', r >= 'A' && r <= 'Z', r >= '0' && r <= '9', r == '-', r == '_', r == '*':
			default:
				return "", fmt.Errorf("invalid name %q: %q is not allowed in a DNS name", s, string(r))
			}
		}
	}
	return name + ".", nil
}

// parseDNSServer splits the part after @ into a host (an address or a name) and
// a port: 1.1.1.1, 1.1.1.1:5353, [::1], [::1]:5353, ::1 and dns.google:5353 are
// all fine.
func parseDNSServer(s string) (host, port string, err error) {
	port = dnsDefaultPort
	if addr, perr := netip.ParseAddr(s); perr == nil { // an address on its own, including a bare IPv6 one
		if err := zoneIsAnInterface(s, addr); err != nil {
			return "", "", err
		}
		return addr.String(), port, nil
	}
	host = s
	if h, p, serr := net.SplitHostPort(s); serr == nil {
		host, port = h, p
		if _, verr := lib.ValidatePort(p); verr != nil {
			return "", "", fmt.Errorf("invalid server %q: %s", s, verr.Error())
		}
	} else if strings.HasPrefix(s, "[") && strings.HasSuffix(s, "]") {
		host = s[1 : len(s)-1]
	} else if strings.Contains(s, ":") {
		return "", "", fmt.Errorf("invalid server %q: write an IPv6 address with a port as [address]:port", s)
	}
	if addr, perr := netip.ParseAddr(host); perr == nil { // [fe80::1%en0]:53
		if err := zoneIsAnInterface(s, addr); err != nil {
			return "", "", err
		}
		return host, port, nil
	}
	if host == "" || strings.ContainsAny(host, " \t/") {
		return "", "", fmt.Errorf("invalid server %q", s)
	}
	return host, port, nil
}

// zoneIsAnInterface checks the zone of a link-local server's address
// (fe80::1%en0): it names the interface to reach the server through, so it must
// be an interface of this machine, by name or index. Any text parses as a zone;
// one that names no interface would fail only later, as "no route to host" or a
// refused connection, so it is a usage error here that lists the interfaces.
func zoneIsAnInterface(s string, addr netip.Addr) error {
	zone := addr.Zone()
	if zone == "" {
		return nil
	}
	if _, err := net.InterfaceByName(zone); err == nil {
		return nil
	}
	if n, err := strconv.Atoi(zone); err == nil && n > 0 {
		if _, err := net.InterfaceByIndex(n); err == nil {
			return nil
		}
	}
	var names []string
	if list, err := net.Interfaces(); err == nil {
		for _, i := range list {
			names = append(names, i.Name)
		}
	}
	return fmt.Errorf("invalid server %q: %s", s, lib.NoSuchInterface(zone, names))
}

// systemDNSServers is where the servers to ask come from when there is no
// @server: the ones the system is configured with. It is a variable so tests can
// choose them. In the program it asks Go's own resolver which servers it would
// use, by giving it a Dial function that only writes the addresses down and then
// fails: that works the same on Linux, macOS and Windows, wherever the
// configuration actually lives, and nothing is sent.
var systemDNSServers = func(ctx context.Context) ([]string, error) {
	probeCtx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	found, err := gonetdns.SystemServers(probeCtx)
	if err != nil || len(found) == 0 {
		return nil, errors.New("no DNS servers are configured on this machine")
	}
	out := make([]string, len(found))
	for i, s := range found {
		out[i] = s.String()
	}
	return out, nil
}

// hostsFile is where the local hosts file lives. It is a variable so tests can
// substitute a file of their own.
var hostsFile = func() string {
	if runtime.GOOS == "windows" {
		root := os.Getenv("SystemRoot")
		if root == "" {
			root = `C:\Windows`
		}
		return filepath.Join(root, "System32", "drivers", "etc", "hosts")
	}
	return "/etc/hosts"
}

// lookupHosts looks up a host name in the system's hosts file. If the name is
// "localhost", it guarantees loopback addresses (127.0.0.1 and ::1) even if
// the hosts file has no entry for it or cannot be opened.
func lookupHosts(name string) []net.IP {
	clean := strings.TrimSuffix(name, ".")
	var ips []net.IP
	seen := map[string]bool{}
	add := func(ip net.IP) {
		key := ip.String()
		if !seen[key] {
			seen[key] = true
			ips = append(ips, ip)
		}
	}

	if path := hostsFile(); path != "" {
		if data, err := os.ReadFile(path); err == nil { //nolint:gosec // G304: the system's hosts file
			for _, line := range strings.Split(string(data), "\n") {
				line = strings.TrimSpace(line)
				if idx := strings.IndexByte(line, '#'); idx >= 0 {
					line = strings.TrimSpace(line[:idx])
				}
				if line == "" {
					continue
				}
				fields := strings.Fields(line)
				if len(fields) < 2 {
					continue
				}
				ip := net.ParseIP(fields[0])
				if ip == nil {
					continue
				}
				for _, h := range fields[1:] {
					if strings.EqualFold(strings.TrimSuffix(h, "."), clean) {
						add(ip)
						break
					}
				}
			}
		}
	}

	if strings.EqualFold(clean, "localhost") {
		add(net.ParseIP("127.0.0.1"))
		add(net.ParseIP("::1"))
	}
	return ips
}

// localDNSAnswer constructs a synthetic dnsAnswer for records found in the
// local hosts file or loopback fallback.
func localDNSAnswer(name string, qtype dnsmessage.Type, ips []net.IP, took time.Duration) dnsAnswer {
	dnsName, err := dnsmessage.NewName(name)
	if err != nil {
		return dnsAnswer{Err: err}
	}
	msg := dnsmessage.Message{
		Header: dnsmessage.Header{
			Response:      true,
			Authoritative: true,
			RCode:         dnsmessage.RCodeSuccess,
		},
		Questions: []dnsmessage.Question{{
			Name:  dnsName,
			Type:  qtype,
			Class: dnsmessage.ClassINET,
		}},
	}
	// No -4/-6 filter here: those pick the default types and the servers, not the
	// answer, and the type below already keeps each address to its own record.
	for _, ip := range ips {
		switch qtype {
		case dnsmessage.TypeA:
			if ip4 := ip.To4(); ip4 != nil {
				var a [4]byte
				copy(a[:], ip4)
				msg.Answers = append(msg.Answers, dnsmessage.Resource{
					Header: dnsmessage.ResourceHeader{
						Name:  dnsName,
						Type:  dnsmessage.TypeA,
						Class: dnsmessage.ClassINET,
						TTL:   0,
					},
					Body: &dnsmessage.AResource{A: a},
				})
			}
		case dnsmessage.TypeAAAA:
			if ip.To4() == nil {
				var aaaa [16]byte
				copy(aaaa[:], ip.To16())
				msg.Answers = append(msg.Answers, dnsmessage.Resource{
					Header: dnsmessage.ResourceHeader{
						Name:  dnsName,
						Type:  dnsmessage.TypeAAAA,
						Class: dnsmessage.ClassINET,
						TTL:   0,
					},
					Body: &dnsmessage.AAAAResource{AAAA: aaaa},
				})
			}
		}
	}
	return dnsAnswer{
		Msg:       msg,
		Server:    "hosts",
		Transport: "file",
		Took:      took,
	}
}

// serverList turns the query's server choice into addresses to ask, in order:
// the @server (resolved first if it is a name), or the system's servers, keeping
// only the family -4/-6 allows. resolved is what a name resolved to, for the log.
func serverList(ctx context.Context, q DNSQuery, timeout int) (servers []string, resolved []string, err error) {
	if q.Server != "" {
		if addr, perr := netip.ParseAddr(q.Server); perr == nil {
			return []string{net.JoinHostPort(addr.String(), q.Port)}, nil, nil
		}
		rctx, cancel := context.WithTimeout(ctx, time.Duration(timeout)*time.Second)
		defer cancel()
		ips, rerr := lib.ResolveName(rctx, q.Server)
		if rerr != nil {
			return nil, nil, rerr
		}
		for _, ip := range ips {
			servers = append(servers, net.JoinHostPort(ip, q.Port))
		}
		return servers, ips, nil
	}
	all, serr := systemDNSServers(ctx)
	if serr != nil {
		return nil, nil, serr
	}
	for _, s := range all {
		host, _, herr := net.SplitHostPort(s)
		if herr != nil {
			continue
		}
		if ip := net.ParseIP(host); ip != nil && !lib.FamilyAllows(ip) {
			continue
		}
		servers = append(servers, s)
	}
	if len(servers) == 0 {
		return nil, nil, fmt.Errorf("none of this machine's DNS servers (%s) is an %s address", strings.Join(all, ", "), lib.FamilyName())
	}
	return servers, nil, nil
}

// dnsAnswer is what one question got.
type dnsAnswer struct {
	Msg        dnsmessage.Message
	Server     string
	Transport  string
	RetriedTCP bool
	Skipped    []string
	Took       time.Duration
	Err        error // set when no server answered
}

// queryServers asks the servers in order, through go-net's dns.Client, and
// stops at the first that answers at all - any response code counts: NXDOMAIN
// is an answer. The servers that did not answer (no reply in time, connection
// refused) are listed with why. This is what a resolver does, and what dig
// does. Over UDP unless --tcp; a truncated UDP answer is asked again over TCP,
// and a server that rejects the EDNS option is asked again without it.
func queryServers(ctx context.Context, servers []string, name string, qtype dnsmessage.Type, opt Options, timeout time.Duration) dnsAnswer {
	addrs := make([]netip.AddrPort, 0, len(servers))
	for _, s := range servers {
		a, err := netip.ParseAddrPort(s)
		if err != nil {
			return dnsAnswer{Err: fmt.Errorf("server %q: %w", s, err)}
		}
		addrs = append(addrs, a)
	}
	c := gonetdns.Client{Servers: addrs, Timeout: timeout, TCP: opt.ForceTCP, NoRecurse: opt.NoRecurse, Source: lib.SourcePicker()}
	a, err := c.Query(ctx, name, qtype)
	var noAnswer *gonetdns.NoAnswerError
	switch {
	case errors.As(err, &noAnswer):
		return dnsAnswer{Err: err, Skipped: skippedText(noAnswer.Skipped)}
	case err != nil:
		return dnsAnswer{Err: err}
	}
	return dnsAnswer{Msg: a.Msg, Server: a.Server.String(), Transport: a.Transport, RetriedTCP: a.RetriedTCP, Skipped: skippedText(a.Skipped), Took: a.Took}
}

// skippedText is each server that did not answer, and why: "192.0.2.1:53 (no
// reply in time)".
func skippedText(skipped []gonetdns.Skipped) []string {
	if len(skipped) == 0 {
		return nil
	}
	out := make([]string, len(skipped))
	for i, s := range skipped {
		out[i] = s.String()
	}
	return out
}

// recordOf writes a resource record the way dig does.
func recordOf(r dnsmessage.Resource) lib.DNSRecord {
	rec := lib.DNSRecord{Name: r.Header.Name.String(), Type: typeName(r.Header.Type), TTL: r.Header.TTL}
	switch b := r.Body.(type) {
	case *dnsmessage.AResource:
		rec.Data = net.IP(b.A[:]).String()
	case *dnsmessage.AAAAResource:
		rec.Data = net.IP(b.AAAA[:]).String()
	case *dnsmessage.CNAMEResource:
		rec.Data = b.CNAME.String()
	case *dnsmessage.NSResource:
		rec.Data = b.NS.String()
	case *dnsmessage.PTRResource:
		rec.Data = b.PTR.String()
	case *dnsmessage.MXResource:
		rec.Data = fmt.Sprintf("%d %s", b.Pref, b.MX)
	case *dnsmessage.SRVResource:
		rec.Data = fmt.Sprintf("%d %d %d %s", b.Priority, b.Weight, b.Port, b.Target)
	case *dnsmessage.SOAResource:
		rec.Data = fmt.Sprintf("%s %s %d %d %d %d %d", b.NS, b.MBox, b.Serial, b.Refresh, b.Retry, b.Expire, b.MinTTL)
	case *dnsmessage.TXTResource:
		rec.Strings = append([]string{}, b.TXT...)
		rec.Data = strings.Join(b.TXT, "")
	case *dnsmessage.UnknownResource:
		if r.Header.Type == typeCAA {
			rec.Data = caaText(b.Data)
		} else {
			rec.Data = fmt.Sprintf("\\# %d %s", len(b.Data), hex.EncodeToString(b.Data))
		}
	default:
		rec.Data = "?"
	}
	return rec
}

// caaText writes a CAA record as flags, tag and value: 0 issue "letsencrypt.org".
func caaText(data []byte) string {
	if len(data) < 2 || 2+int(data[1]) > len(data) {
		return fmt.Sprintf("\\# %d %s", len(data), hex.EncodeToString(data))
	}
	tagLen := int(data[1])
	return fmt.Sprintf("%d %s %s", data[0], string(data[2:2+tagLen]), strconv.Quote(string(data[2+tagLen:])))
}

// records converts a section, leaving out the EDNS pseudo-record.
func records(section []dnsmessage.Resource) []lib.DNSRecord {
	out := make([]lib.DNSRecord, 0, len(section))
	for _, r := range section {
		if r.Header.Type != dnsmessage.TypeOPT {
			out = append(out, recordOf(r))
		}
	}
	return out
}

var rcodeNames = map[dnsmessage.RCode]string{
	dnsmessage.RCodeSuccess: "NOERROR", dnsmessage.RCodeFormatError: "FORMERR", dnsmessage.RCodeServerFailure: "SERVFAIL",
	dnsmessage.RCodeNameError: "NXDOMAIN", dnsmessage.RCodeNotImplemented: "NOTIMP", dnsmessage.RCodeRefused: "REFUSED",
}

func rcodeName(c dnsmessage.RCode) string {
	if n, ok := rcodeNames[c]; ok {
		return n
	}
	return "RCODE" + strconv.Itoa(int(c))
}

func headerFlags(h dnsmessage.Header) []string {
	flags := []string{}
	for _, f := range []struct {
		on   bool
		name string
	}{{h.Response, "qr"}, {h.Authoritative, "aa"}, {h.Truncated, "tc"}, {h.RecursionDesired, "rd"}, {h.RecursionAvailable, "ra"}, {h.AuthenticData, "ad"}, {h.CheckingDisabled, "cd"}} {
		if f.on {
			flags = append(flags, f.name)
		}
	}
	return flags
}

// verdict decides whether an answer is a success and, if not, says why in words
// that name what is wrong rather than repeating the code.
func verdict(a dnsAnswer, qtype dnsmessage.Type, name string) (ok bool, reason string) {
	switch a.Msg.RCode {
	case dnsmessage.RCodeSuccess:
	case dnsmessage.RCodeNameError:
		return false, "no such domain (NXDOMAIN): " + name + " does not exist"
	case dnsmessage.RCodeServerFailure:
		return false, "the server failed to answer (SERVFAIL)"
	case dnsmessage.RCodeRefused:
		return false, "the server refused to answer (REFUSED)"
	default:
		return false, "the server answered with " + rcodeName(a.Msg.RCode)
	}
	cname := false
	for _, r := range a.Msg.Answers {
		if r.Header.Type == qtype {
			return true, ""
		}
		if r.Header.Type == dnsmessage.TypeCNAME {
			cname = true
		}
	}
	if cname {
		return false, "no " + typeName(qtype) + " records: " + name + " is an alias (CNAME) whose target has none"
	}
	return false, "no " + typeName(qtype) + " records: " + name + " exists but has none of this type"
}

// Run asks the question(s) in q, iterations times, and shows the answers:
// for each question one line about the exchange (server, transport, response
// code, header flags, counts, time) and one per record in the answer and
// authority sections. --timeout is how long each server gets; a server that
// does not answer is skipped for the next. It reports true only if every
// question was answered with at least one record of the type asked: NXDOMAIN, an
// empty answer, SERVFAIL, REFUSED, a malformed reply or no reply at all are all
// failed checks, each with its reason.
// ctx is cancelled by Ctrl+C and nothing else - never a deadline; see
// interrupt.go for how a cancelled run ends.
func Run(ctx context.Context, jsonoutput *bool, iterations int, delay int, throttle *bool, timeout int, q DNSQuery, opt Options) (ok bool) {
	types := make([]string, 0, len(q.Types))
	for _, t := range q.Types {
		types = append(types, typeName(t))
	}
	port, _ := strconv.Atoi(q.Port)
	output := lib.LocalJSONOutput{ModuleName: dnsModule, Stats: make([]lib.DNSStats, 0)}
	output.InputParams = lib.InputParams{
		Mode:      dnsModule,
		Interface: lib.SourceLabel(),
		Host:      q.Name,
		FromPort:  port,
		ToPort:    port,
		Protocol:  "dns",
		Timeout:   timeout,
		Count:     iterations,
		Delay:     delay,
		Throttle:  *throttle,
		Data:      strings.Join(types, ","),
	}
	istart := time.Now()
	cstart := clock.Now()
	output.StartTime = istart.UnixMicro()

	finishEarly := func(text string, err error) bool {
		if *jsonoutput {
			output.Error = err.Error()
			output.EndTime = time.Now().UnixMicro()
			output.TotalTimeTaken = output.EndTime - output.StartTime
			JS, _ := json.MarshalIndent(output, "", "  ")
			fmt.Println(string(JS))
		} else {
			fmt.Println(lib.LogWithTimestamp(dnsModule, text+" "+lib.Fields("error", err.Error(), "time", clock.Since(cstart)), true))
		}
		return false
	}

	hostsIPs := []net.IP(nil)
	if q.Server == "" && !q.Reverse {
		hostsIPs = lookupHosts(q.Name)
	}

	// The hosts file answers only A and AAAA; any other type still needs a server.
	hostsAnswersAll := len(hostsIPs) > 0
	for _, qtype := range q.Types {
		if qtype != dnsmessage.TypeA && qtype != dnsmessage.TypeAAAA {
			hostsAnswersAll = false
		}
	}

	servers, resolved, err := serverList(ctx, q, timeout)
	if err != nil && !hostsAnswersAll {
		if q.Server != "" {
			return finishEarly("dns resolution failed "+lib.Fields("host", q.Server), err)
		}
		return finishEarly("no server to ask", err)
	}
	if !*jsonoutput && len(resolved) > 0 {
		fmt.Println(lib.LogWithTimestamp(dnsModule, "server resolved "+lib.Fields("host", q.Server, "addresses", len(resolved), "ips", "["+strings.Join(resolved, ",")+"]", "time", clock.Since(cstart)), false))
	}

	var answered, completed int
	gap := pace.NewGap(delay, *throttle) // the first attempt starts at once
attempts:
	for i := 0; i < iterations; i++ {
		attempt := i + 1
		for _, qtype := range q.Types {
			if !gap.Wait(ctx) {
				break attempts
			}
			begin := time.Now()
			cbegin := clock.Now()
			var a dnsAnswer
			if len(hostsIPs) > 0 && (qtype == dnsmessage.TypeA || qtype == dnsmessage.TypeAAAA) {
				a = localDNSAnswer(q.Name, qtype, hostsIPs, clock.Since(cbegin))
			} else {
				a = queryServers(ctx, servers, q.Name, qtype, opt, time.Duration(timeout)*time.Second)
			}
			if a.Err != nil && ctx.Err() != nil {
				break attempts // cut off by Ctrl+C: never finished, so it neither answered nor failed
			}
			completed++

			stat := lib.DNSStats{Name: q.Name, Type: typeName(qtype), Flags: []string{}, Answers: []lib.DNSRecord{}, Authority: []lib.DNSRecord{},
				Skipped: a.Skipped, SentTime: begin.UnixMicro(), RecvTime: time.Now().UnixMicro(), TimeTaken: clock.Since(cbegin).Microseconds()}
			var success bool
			var reason string
			if a.Err != nil {
				reason = a.Err.Error()
			} else {
				stat.Nameserver, stat.Transport, stat.RetriedOverTCP = a.Server, a.Transport, a.RetriedTCP
				stat.RCode, stat.Flags = rcodeName(a.Msg.RCode), headerFlags(a.Msg.Header)
				stat.Answers, stat.Authority = records(a.Msg.Answers), records(a.Msg.Authorities)
				stat.Additional = len(records(a.Msg.Additionals))
				stat.TimeTaken = a.Took.Microseconds()
				success, reason = verdict(a, qtype, q.Name)
			}
			stat.Success = success
			if success {
				answered++
			} else {
				stat.Error = reason
			}

			if *jsonoutput {
				output.Stats = append(output.Stats.([]lib.DNSStats), stat)
				continue
			}
			printDNSStat(stat, attempt, iterations)
		}
	}

	planned := iterations * len(q.Types)
	interrupted := completed < planned // only Ctrl+C keeps an attempt from being made
	if *jsonoutput {
		output.EndTime = time.Now().UnixMicro()
		output.TotalTimeTaken = output.EndTime - output.StartTime
		if interrupted {
			output.Error = pace.InterruptedNote(completed, planned)
		}
		JS, _ := json.MarshalIndent(output, "", "  ")
		fmt.Println(string(JS))
	} else {
		queries := planned
		if interrupted {
			fmt.Println(pace.InterruptedLine(dnsModule, completed, planned, istart))
			queries = completed
		}
		fmt.Println(lib.LogWithTimestamp(dnsModule, "done "+lib.Fields("queries", queries, "answered", answered, "total_time", time.Since(istart)), false))
	}
	return answered == planned && !interrupted
}

// printDNSStat writes one question's lines: the exchange, then its records.
func printDNSStat(s lib.DNSStats, attempt, iterations int) {
	where := []any{"name", s.Name, "type", s.Type}
	if s.Nameserver != "" {
		where = append(where, "nameserver", s.Nameserver, "transport", s.Transport)
	}
	where = append(where, "attempt", fmt.Sprintf("%d/%d", attempt, iterations))
	if s.RCode != "" {
		// Lower case in the log: NOERROR would contain "ERROR", and an ERROR line means a failed check.
		where = append(where, "rcode", strings.ToLower(s.RCode), "flags", "["+strings.Join(s.Flags, ",")+"]", "answers", len(s.Answers), "authority", len(s.Authority), "additional", s.Additional)
	}
	if s.RetriedOverTCP {
		where = append(where, "retried", "tcp")
	}
	if len(s.Skipped) > 0 && s.Nameserver != "" {
		where = append(where, "skipped", strings.Join(s.Skipped, ", "))
	}
	where = append(where, "time", time.Duration(s.TimeTaken)*time.Microsecond)
	if s.Success {
		fmt.Println(lib.LogWithTimestamp(dnsModule, "query "+lib.Fields(where...), false))
	} else {
		fmt.Println(lib.LogWithTimestamp(dnsModule, "query failed "+lib.Fields(append(where, "error", s.Error)...), true))
	}
	for _, section := range []struct {
		label   string
		records []lib.DNSRecord
	}{{"answer", s.Answers}, {"authority", s.Authority}} {
		for _, r := range section.records {
			fmt.Println(lib.LogWithTimestamp(dnsModule, section.label+" "+lib.Fields("name", r.Name, "type", r.Type, "ttl", r.TTL, "data", lib.Escape([]byte(r.Data))), false))
		}
	}
}

// ReverseName is the name a PTR query for ip is made under: the address
// reversed, under in-addr.arpa (IPv4) or ip6.arpa (IPv6, one label per hex
// digit) - RFC 1035 section 3.5 and RFC 3596 section 2.5. An IPv4-mapped IPv6
// address is looked up as the IPv4 address it wraps, as the resolver does.
func ReverseName(ip netip.Addr) string {
	ip = ip.Unmap()
	if ip.Is4() {
		b := ip.As4()
		return fmt.Sprintf("%d.%d.%d.%d.in-addr.arpa.", b[3], b[2], b[1], b[0])
	}
	b := ip.As16()
	var sb strings.Builder
	for i := len(b) - 1; i >= 0; i-- {
		fmt.Fprintf(&sb, "%x.%x.", b[i]&0x0f, b[i]>>4)
	}
	sb.WriteString("ip6.arpa.")
	return sb.String()
}
