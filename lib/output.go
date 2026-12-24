package lib

import (
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"
)

// Authoritative is who runs the DNS for a name: the zone the name belongs to and
// the name servers its delegation lists, as the system's resolver serves them. It
// is what every command shows after it resolves a host name (and puts in
// dns_lookup.authoritative with --json). It is context, not a check: it never
// changes a command's exit status, and Error - set when no zone could be found -
// is information, not a failure.
type Authoritative struct {
	Zone        string   `json:"zone,omitempty"`
	Nameservers []string `json:"nameservers"`
	TimeTaken   int64    `json:"time_taken_µs"`
	Error       string   `json:"error,omitempty"`
}

// DNSLookup is the outcome of resolving the target's host name; every JSON
// document carries one.
type DNSLookup struct {
	Hostname          string         `json:"hostname"`
	ResolvedAddresses []string       `json:"resolved_addresses"`
	Error             string         `json:"error"`
	Success           bool           `json:"success"`
	TimeTaken         int64          `json:"time_taken_µs"`
	Authoritative     *Authoritative `json:"authoritative,omitempty"`
}

// InputParams records what a command ran with, so a saved JSON document says
// how it was produced. Compatibility notes: Timeout carries the --timeout
// value in seconds despite the key name (timeout_ms); FromPort/ToPort hold 7
// for ping and mean nothing there; Sequential is always false.
type InputParams struct {
	Mode       string   `json:"module_name"`
	Sequential bool     `json:"sequential"`
	Throttle   bool     `json:"throttle"`
	Host       string   `json:"host"`
	FromPort   int      `json:"from_port"`
	ToPort     int      `json:"to_port"`
	Protocol   string   `json:"protocol"`
	Timeout    int      `json:"timeout_ms"`
	Count      int      `json:"count"`
	Delay      int      `json:"delay_ms"`
	Payload    int      `json:"payload_bytes"`
	Method     string   `json:"method"`
	Data       string   `json:"data"`
	Headers    []string `json:"headers"`
	// TLS is how web treats certificates (#100) - what its text mode notes in
	// a line each; nil for every other command.
	TLS *TLSSettings `json:"tls,omitempty"`
	// Disk is what disk was asked to do (#85); nil for every other command.
	Disk *DiskSettings `json:"disk,omitempty"`
	// Speed is the test speed ran, after defaults (#118); nil for every other command.
	Speed *SpeedSettings `json:"speed,omitempty"`
	// Targets is what nmap was given when it was more than one target (host
	// names, addresses, prefixes); Host is empty then. Ports is the port list
	// nmap was given with --ports, written back sorted with runs as ranges
	// ("22,80,443,8000-8100"); FromPort and ToPort are its lowest and highest.
	Targets []string `json:"targets,omitempty"`
	Ports   string   `json:"ports,omitempty"`
	// Listening and PID are what ss was asked to narrow its list to (-l,
	// --pid); Protocol is "tcp", "udp" or "tcp,udp" there, and Ports its
	// --ports list.
	Listening bool `json:"listening,omitempty"`
	PID       int  `json:"pid,omitempty"`
	// Interface is what --interface named (an interface or an address), for
	// the commands that take it; absent without it.
	Interface string `json:"interface,omitempty"`
	// HeadersOnly is web --headers-only: the stats hold each response's status
	// and headers only.
	HeadersOnly bool `json:"headers_only,omitempty"`
}

// TLSSettings is how a request treats certificates: whether the server's is
// verified (false with -k), and whether a client certificate (--cert) and a CA
// bundle of the user's (--cacert) are used.
type TLSSettings struct {
	VerifyCertificates bool `json:"verify_certificates"`
	ClientCertificate  bool `json:"client_certificate"`
	CustomCA           bool `json:"custom_ca"`
}

// WebHeadersStats is one web request with --headers-only: the response's
// status and headers, and nothing else - or, for a request that got no
// response, its error. Headers are as the server sent them, one list of values
// per (canonical) name.
type WebHeadersStats struct {
	URL        string              `json:"url"`
	Success    bool                `json:"success"`
	StatusCode int                 `json:"status_code,omitempty"`
	StatusText string              `json:"status_text,omitempty"`
	Headers    map[string][]string `json:"headers,omitempty"`
	Error      string              `json:"error,omitempty"`
}

// TelnetStats is one connection attempt, in microseconds; Error is set only
// when the attempt failed.
type TelnetStats struct {
	Address   string `json:"address"`
	Success   bool   `json:"success"`
	RecvTime  int64  `json:"recv_unixtime_µs"`
	SentTime  int64  `json:"sent_unixtime_µs"`
	TimeTaken int64  `json:"time_taken_µs"`
	Error     string `json:"error,omitempty"`
}

// WebStats is one HTTP attempt. A failed attempt (no response at all) is still
// recorded, with Success false and the reason in Errors.
// RedirectNotFollowed is where a redirect would have led, and why it was not
// followed.
type RedirectNotFollowed struct {
	Location string `json:"location"`
	Reason   string `json:"reason"`
}

type WebStats struct {
	URL      string         `json:"url"`
	Errors   []string       `json:"errors"`
	Request  map[string]any `json:"request"`
	Response map[string]any `json:"response"`
	Success  bool           `json:"success"`
	// Result is the level the attempt's text line shows: LevelResponseReceived
	// when a response arrived, whatever its status, LevelError when none did.
	Result    string `json:"result"`
	RecvTime  int64  `json:"recv_unixtime_µs"`
	SentTime  int64  `json:"sent_unixtime_µs"`
	TimeTaken int64  `json:"time_taken_µs"`
	// BytesSent/BytesReceived are everything that crossed the connection for
	// this request - request line + headers + body out, status line +
	// headers + body in - measured the same way "listen http" measures its
	// own bytes_received/bytes_sent, so the two sides can be compared directly.
	BytesSent     int64 `json:"bytes_sent"`
	BytesReceived int64 `json:"bytes_received"`
	StatusCode    int   `json:"status_code"` // the HTTP status; 0 when no response arrived
	// StatusText is the standard name of StatusCode (HTTPStatusText), "" for 0.
	StatusText string `json:"status_text"`
	// RedirectNotFollowed is set when the response is a redirect to another
	// origin that was not followed, because the request carried credentials
	// (a client certificate, headers given with -H) that stay with their
	// origin (#98).
	RedirectNotFollowed *RedirectNotFollowed `json:"redirect_not_followed,omitempty"`
	// BodyTruncated is true when, with -W, the response body was longer than
	// --max-body: response.body holds its first --max-body bytes, as text, and
	// bytes_received still counts the whole response (#101).
	BodyTruncated bool    `json:"body_truncated,omitempty"`
	BandwidthKBs  float64 `json:"bandwidth_kbs"` // BytesReceived / TimeTaken, in KB/s
	// Timing is present only with --timing: where the request's time went,
	// one entry per hop when a redirect was followed.
	Timing *WebTiming `json:"timing,omitempty"`
}

// WebTiming is the --timing breakdown of one request.
type WebTiming struct {
	Hops []WebHopTiming `json:"hops"`
}

// WebHopTiming is where the time went for one hop of a request (the request
// itself, then each redirect it followed), in microseconds:
//
//	dns       the name lookup for this hop (0: an IP address, or a reused connection)
//	connect   opening the TCP connection (0 on a reused connection)
//	tls       the TLS handshake (0 for http://, or a reused connection)
//	wait      the request fully sent -> the first byte of the response: the
//	          server's time to respond plus one network round trip
//	download  the first byte of the response -> its body fully read
//	total     the hop from start to finish
//
// StatusCode is 0 for a hop that got no response (the request failed there),
// and StatusText - its standard name, HTTPStatusText - is then "".
type WebHopTiming struct {
	URL        string `json:"url"`
	StatusCode int    `json:"status_code"`
	StatusText string `json:"status_text"`
	Reused     bool   `json:"reused_connection"`
	DNSUs      int64  `json:"dns_µs"`
	ConnectUs  int64  `json:"connect_µs"`
	TLSUs      int64  `json:"tls_µs"`
	WaitUs     int64  `json:"wait_µs"`
	DownloadUs int64  `json:"download_µs"`
	TotalUs    int64  `json:"total_µs"`
}

// NmapStats is one scanned port. Every port scanned is listed, open or not;
// Success means the connection was accepted. Target is the argument the
// address came from (a host name, an address, a prefix); Service is the
// service usually on that port, a guess from the number (empty for a port
// shint has no name for).
type NmapStats struct {
	Target  string `json:"target"`
	Address string `json:"address"`
	Port    int    `json:"port"`
	Service string `json:"service,omitempty"`
	Success bool   `json:"success"`
}

// ICMPStats is one echo request. Unlike the other stats its times are in
// milliseconds (the ping library's resolution).
type ICMPStats struct {
	Address     string `json:"address"`
	Success     bool   `json:"success"`
	Sequence    int    `json:"sequence"` // added Sequence field to store the sequence number of the ICMP packet
	PayloadSize int    `json:"payload_size_bytes"`
	RecvTime    int64  `json:"recv_unixtime_ms"`
	SentTime    int64  `json:"sent_unixtime_ms"`
	TimeTaken   int64  `json:"time_taken_ms"` // 0 for a request without a reply
	// Error is why a request got no reply - a timeout, a send error, or the
	// ICMP socket that would not open; absent for a reply.
	Error string `json:"error,omitempty"`
}

// UDPStats holds the outcome of a single UDP probe attempt. Because UDP is
// connectionless, State reflects the best-effort classification nmap-style
// UDP scans use: "open" (a reply was received), "closed" (an ICMP
// port-unreachable was surfaced by the OS), or "open|filtered" (no reply
// arrived within the timeout, so it cannot be distinguished from a silently
// dropped packet).
type UDPStats struct {
	Address         string `json:"address"`
	Port            int    `json:"port"`
	State           string `json:"state"`
	Success         bool   `json:"success"`
	BytesSent       int    `json:"bytes_sent"`
	BytesReceived   int    `json:"bytes_received"`
	ResponsePreview string `json:"response_preview,omitempty"`
	SentTime        int64  `json:"sent_unixtime_µs"`
	RecvTime        int64  `json:"recv_unixtime_µs"`
	TimeTaken       int64  `json:"time_taken_µs"`
	Error           string `json:"error,omitempty"`
}

// ListenEvent describes a single inbound connection/packet observed by the
// "listen tcp"/"listen udp" commands, emitted as one JSON line per event
// when --json is set. BytesSent and ProcessingTimeUs are only populated by
// "listen tcp" (its read+optional-echo cycle is treated as one "request"
// handled); "listen udp" leaves them at zero, so omitempty keeps its event
// shape unchanged.
type ListenEvent struct {
	Protocol         string `json:"protocol"`
	RemoteAddr       string `json:"remote_address"`
	LocalAddr        string `json:"local_address"`
	BytesRead        int    `json:"bytes_read"`
	BytesSent        int    `json:"bytes_sent,omitempty"`
	ProcessingTimeUs int64  `json:"processing_time_µs,omitempty"`
	Preview          string `json:"preview,omitempty"`
	UnixTimeUs       int64  `json:"unixtime_µs"`
	Error            string `json:"error,omitempty"`
	// ParamsIgnored is on the first event alone (#151): see SetParamsIgnored.
	ParamsIgnored []string `json:"params_ignored,omitempty"`
}

// HTTPListenEvent describes a single request observed by "listen http",
// emitted as one JSON line per request when --json is set. BytesReceived and
// BytesSent are the raw bytes that crossed the connection (request line +
// headers + body in, status line + headers + body out), counted without
// parsing them, and match what "web" reports as its own bytes_sent and
// bytes_received for the same exchange.
type HTTPListenEvent struct {
	Method           string `json:"method"`
	Path             string `json:"path"`
	StatusCode       int    `json:"status_code"`
	StatusText       string `json:"status_text"` // HTTPStatusText(StatusCode): "" when nothing was answered
	RemoteAddr       string `json:"remote_address"`
	BytesReceived    int64  `json:"bytes_received"`
	BytesSent        int64  `json:"bytes_sent"`
	ProcessingTimeUs int64  `json:"processing_time_µs"`
	UnixTimeUs       int64  `json:"unixtime_µs"`
	// Error is set for a request that was not served: one the client never
	// finished sending ("incomplete", StatusCode 0: nothing was answered) or one
	// that was answered 400 because it could not be read ("rejected").
	Error string `json:"error,omitempty"`
	// ParamsIgnored is on the first event alone (#151): see SetParamsIgnored.
	ParamsIgnored []string `json:"params_ignored,omitempty"`
}

// TLSStats is one tls check: one handshake with one address, what the server
// presented, and whether it can be trusted.
type TLSStats struct {
	Address    string `json:"address"`
	Port       int    `json:"port"`
	ServerName string `json:"server_name"` // sent as SNI (an address is not) and verified against
	Success    bool   `json:"success"`
	// OfferedVersions are the TLS versions shint offered ("TLS 1.2", "TLS 1.3");
	// TLSVersion and CipherSuite are what the server chose from what it offered.
	OfferedVersions []string         `json:"tls_versions_offered"`
	TLSVersion      string           `json:"tls_version"`
	CipherSuite     string           `json:"cipher_suite"`
	Verified        bool             `json:"verified"`
	VerifyError     string           `json:"verify_error,omitempty"`
	Trust           string           `json:"trust,omitempty"`          // "system", or "system and --cacert"
	VerifiedChain   []string         `json:"verified_chain,omitempty"` // subjects, from the server's certificate to the trust anchor
	Certificates    []TLSCertificate `json:"certificates"`             // as the server sent them, its own first
	ExpiresInDays   float64          `json:"expires_in_days"`          // the soonest in the verified chain (or, unverified, of those sent); negative once expired
	Warnings        []string         `json:"warnings"`
	SentTime        int64            `json:"sent_unixtime_µs"`
	RecvTime        int64            `json:"recv_unixtime_µs"`
	TimeTaken       int64            `json:"time_taken_µs"`
	Error           string           `json:"error,omitempty"`
}

// TLSCertificate is one certificate a server presented.
type TLSCertificate struct {
	Subject            string   `json:"subject"`
	Issuer             string   `json:"issuer"`
	DNSNames           []string `json:"dns_names"`
	IPAddresses        []string `json:"ip_addresses"`
	NotBefore          string   `json:"not_before"` // RFC 3339, UTC
	NotAfter           string   `json:"not_after"`
	ExpiresInDays      float64  `json:"expires_in_days"`
	SerialNumber       string   `json:"serial_number"` // hex
	PublicKey          string   `json:"public_key"`    // "ECDSA P-256", "RSA 2048", "Ed25519"
	SignatureAlgorithm string   `json:"signature_algorithm"`
	IsCA               bool     `json:"is_ca"`
	SHA256             string   `json:"sha256_fingerprint"`
}

// JSONOutput is the document every command prints with --json: a shared
// skeleton (inputs, DNS result, timing, run-level error) around Stats, which
// holds a slice of the command's own stats type. Even a run whose checks all
// failed is one valid document. See docs/src/output.md.
type JSONOutput struct {
	InputParams    InputParams `json:"input_params"`
	ModuleName     string      `json:"module_name"`
	DNSLookup      DNSLookup   `json:"dns_lookup"`
	Stats          any         `json:"stats"`
	EndTime        int64       `json:"end_time_unixtime_µs"`
	StartTime      int64       `json:"start_time_unixtime_µs"`
	TotalTimeTaken int64       `json:"total_time_taken_µs"`
	Error          string      `json:"error"`
	// Warnings are the run's WARN lines, in the JSON (#100): advisory, the
	// run can pass - web -k's "tls verification disabled", for one.
	Warnings []string `json:"warnings,omitempty"`
	// ParamsIgnored is the shared switches set on the command line that the
	// command does not use, in their long form ("--delay"); left out when
	// there are none (#151).
	ParamsIgnored []string `json:"params_ignored,omitempty"`
}

// CIDRStats is one subnet as "cidr" reports it. Addresses and UsableHosts are
// decimal strings, not numbers: an IPv6 prefix can hold more addresses than a
// 64-bit integer (a /64 has 2^64, a /0 has 2^128) and JSON consumers would
// silently round them. Wildcard is set for IPv4 only, and Broadcast only for
// an IPv4 prefix that has one (a /31 and a /32 do not - RFC 3021).
type CIDRStats struct {
	Input        string `json:"input"`
	Network      string `json:"network"`
	Family       string `json:"family"`
	PrefixLength int    `json:"prefix_length"`
	Netmask      string `json:"netmask"`
	Wildcard     string `json:"wildcard,omitempty"`
	FirstAddress string `json:"first_address"`
	LastAddress  string `json:"last_address"`
	Broadcast    string `json:"broadcast,omitempty"`
	Addresses    string `json:"addresses"`
	UsableHosts  string `json:"usable_hosts"`
	FirstHost    string `json:"first_host"`
	LastHost     string `json:"last_host"`
	Kind         string `json:"kind"`
}

// WOLStats is one magic packet sent by "wol". Success means the operating
// system accepted the packet for sending; it says nothing about whether the
// machine woke up - Wake-on-LAN has no reply.
type WOLStats struct {
	MAC       string `json:"mac"`
	Address   string `json:"address"`
	Port      int    `json:"port"`
	Success   bool   `json:"success"`
	BytesSent int    `json:"bytes_sent"`
	SentTime  int64  `json:"sent_unixtime_µs"`
	TimeTaken int64  `json:"time_taken_µs"`
	Error     string `json:"error,omitempty"`
}

// NTPStats is one time query sent by "ntp". Offsets are signed and in
// microseconds: OffsetUs is server time minus local time, so a positive value
// means this machine's clock is behind. RoundTripUs is the network delay of the
// exchange, not the server's processing time. Error is set only for a failed
// query, and then only Address, SentTime and TimeTaken carry values.
type NTPStats struct {
	Address       string `json:"address"`
	Success       bool   `json:"success"`
	Stratum       int    `json:"stratum"`
	Version       int    `json:"version"`
	LeapIndicator string `json:"leap_indicator"`
	ReferenceID   string `json:"reference_id"`
	OffsetUs      int64  `json:"offset_µs"`
	RoundTripUs   int64  `json:"round_trip_µs"`
	ServerTimeUs  int64  `json:"server_unixtime_µs"`
	SentTime      int64  `json:"sent_unixtime_µs"`
	RecvTime      int64  `json:"recv_unixtime_µs"`
	TimeTaken     int64  `json:"time_taken_µs"`
	Error         string `json:"error,omitempty"`
}

// RDNSStats is one reverse lookup by "rdns". Query is the in-addr.arpa or
// ip6.arpa name that was asked for; Names are the host names the address maps
// back to (a PTR record set, so there may be several). Error is set only for a
// failed lookup - "no such host" means the address has no PTR record.
type RDNSStats struct {
	Address   string   `json:"address"`
	Query     string   `json:"query"`
	Names     []string `json:"names"`
	Success   bool     `json:"success"`
	SentTime  int64    `json:"sent_unixtime_µs"`
	RecvTime  int64    `json:"recv_unixtime_µs"`
	TimeTaken int64    `json:"time_taken_µs"`
	Error     string   `json:"error,omitempty"`
}

// IPStats is one network interface listed by "ip", everything about it in this one
// entry. State is "up" or "down" (the interface's own administrative flag, not whether
// it has a carrier); IPv4 and IPv6 are its addresses in CIDR notation as configured
// ("192.168.1.20/24"), each an empty list - never null - when it has none or when -4/-6
// leaves that family out; MAC is empty for interfaces that have none (loopback,
// tunnels); Flags are the operating system's flag names (broadcast, multicast,
// loopback, pointtopoint, running). Error is set only when the addresses of an
// interface could not be read.
type IPStats struct {
	Name  string   `json:"name"`
	State string   `json:"state"`
	IPv4  []string `json:"ipv4"`
	IPv6  []string `json:"ipv6"`
	MAC   string   `json:"mac,omitempty"`
	MTU   int      `json:"mtu"`
	Flags []string `json:"flags"`
	Error string   `json:"error,omitempty"`
}

// RouteStats is one route listed by "ip route" (#108). Destination is the
// prefix it covers ("0.0.0.0/0" and "::/0" for a default route, which Default
// also says). Gateway is the next hop, absent for a network reached directly
// on Interface. Metric is the route's own metric where the system keeps one
// (Linux, Windows; not macOS or the BSDs). Scoped (macOS) is a route that only
// traffic bound to its interface uses - a VPN's default route, say - so the
// unscoped default is the one everything else takes. Unreachable is a route
// that drops what it matches (a reject or blackhole route).
type RouteStats struct {
	Family      string `json:"family"`
	Destination string `json:"destination"`
	Default     bool   `json:"default"`
	Gateway     string `json:"gateway,omitempty"`
	Interface   string `json:"interface,omitempty"`
	Metric      *int   `json:"metric,omitempty"`
	Scoped      bool   `json:"scoped,omitempty"`
	Unreachable bool   `json:"unreachable,omitempty"`
}

// RouteLookup is "ip route <address>": which way traffic to Destination goes.
// Route is the routing-table entry that matches it (the longest prefix), and
// Gateway its next hop (absent when the address is on a directly reached
// network). Interface and Source are the interface and source address the
// system itself picks, found by connecting a UDP socket - nothing is sent.
type RouteLookup struct {
	Destination string `json:"destination"`
	Route       string `json:"route,omitempty"`
	Gateway     string `json:"gateway,omitempty"`
	Interface   string `json:"interface,omitempty"`
	Source      string `json:"source,omitempty"`
}

// NeighbourStats is one entry of the neighbour table listed by "ip arp"
// (#109): an address on a local network and the hardware address learned for
// it - ARP for IPv4, NDP for IPv6. MAC is absent while the address is being
// resolved and when resolving it failed. State is the system's word for the
// entry (REACHABLE, STALE, FAILED, PERMANENT, ...), absent where the system
// does not say (macOS, the BSDs). Router marks an IPv6 neighbour that
// announced itself as a router; Gateway marks the neighbour that is the next
// hop of a default route.
type NeighbourStats struct {
	Family    string `json:"family"`
	Address   string `json:"address"`
	MAC       string `json:"mac,omitempty"`
	Interface string `json:"interface,omitempty"`
	State     string `json:"state,omitempty"`
	Router    bool   `json:"router,omitempty"`
	Gateway   bool   `json:"gateway,omitempty"`
}

// SSStats is one socket listed by "ss", everything known about it in this one
// entry (#68): one socket is one record, never a socket entry and a separate
// process entry. Protocol is "tcp" or "udp" and Family "ipv4" or "ipv6" - the
// socket's, so a dual-stack listener on [::] is ipv6 although it accepts IPv4
// too. State is the TCP state (LISTEN, ESTABLISHED, TIME-WAIT, ...) or, for
// UDP, UNCONN (bound, no peer) or ESTABLISHED (connected); Windows does not say
// for UDP, and it is empty there. RemoteAddress and RemotePort are empty for a
// socket with no peer. RecvQ and SendQ are the bytes queued (for a listening
// TCP socket, RecvQ is the connections waiting to be accepted), UID the user
// the socket belongs to and User that user's name: Linux reports them,
// Windows does not, and they are absent there. Processes are the processes
// holding the socket - more than one when it is shared, as by a server's
// workers - and FD is the descriptor number in each (absent on Windows, which
// has none). Processes is absent when no process holds the socket (one in
// TIME-WAIT) and when OwnerHidden is true: the socket belongs to a process this
// user may not inspect.
type SSStats struct {
	Protocol      string      `json:"protocol"`
	Family        string      `json:"family"`
	State         string      `json:"state,omitempty"`
	LocalAddress  string      `json:"local_address"`
	LocalPort     int         `json:"local_port"`
	RemoteAddress string      `json:"remote_address,omitempty"`
	RemotePort    int         `json:"remote_port,omitempty"`
	RecvQ         *uint32     `json:"recv_q,omitempty"`
	SendQ         *uint32     `json:"send_q,omitempty"`
	UID           *uint32     `json:"uid,omitempty"`
	User          string      `json:"user,omitempty"`
	Processes     []SSProcess `json:"processes,omitempty"`
	OwnerHidden   bool        `json:"owner_hidden,omitempty"`
}

// SSProcess is a process holding a socket: its PID, its name (on Linux the
// kernel's short name for it, at most 15 characters; on Windows the program's
// file name) and the descriptor number the socket has in it.
type SSProcess struct {
	PID  int    `json:"pid"`
	Name string `json:"name"`
	FD   *int   `json:"fd,omitempty"`
}

// DNSStats is one question asked by "dns": Name and Type are what was asked,
// Server and Transport who answered and how (Transport is "tcp" when the answer
// came over TCP, which is when it was truncated over UDP or --tcp was given),
// RCode the response code (NOERROR, NXDOMAIN, SERVFAIL, ...) and Flags the
// header flags that were set (qr, aa, tc, rd, ra, ad, cd). Success means the
// server answered with at least one record of the type asked. Answers and
// Authority are the two sections that matter (the latter carries the SOA of a
// negative answer); Additional counts the third without listing it. Skipped
// names the servers tried first that did not answer. Error is set only when the
// question failed - including when no server answered, in which case Nameserver is
// empty.
type DNSStats struct {
	Name           string      `json:"name"`
	Type           string      `json:"type"`
	Nameserver     string      `json:"nameserver,omitempty"`
	Transport      string      `json:"transport,omitempty"`
	RCode          string      `json:"rcode,omitempty"`
	Flags          []string    `json:"flags"`
	Success        bool        `json:"success"`
	Answers        []DNSRecord `json:"answers"`
	Authority      []DNSRecord `json:"authority"`
	Additional     int         `json:"additional_count"`
	RetriedOverTCP bool        `json:"retried_over_tcp,omitempty"`
	Skipped        []string    `json:"skipped_servers,omitempty"`
	SentTime       int64       `json:"sent_unixtime_µs"`
	RecvTime       int64       `json:"recv_unixtime_µs"`
	TimeTaken      int64       `json:"time_taken_µs"`
	Error          string      `json:"error,omitempty"`
}

// DNSRecord is one resource record: Data is its value written the way dig
// writes it ("10 mail.example.com." for an MX, "0 issue \"letsencrypt.org\""
// for a CAA); a TXT record's Data is its character strings joined, and Strings
// keeps them apart.
type DNSRecord struct {
	Name    string   `json:"name"`
	Type    string   `json:"type"`
	TTL     uint32   `json:"ttl"`
	Data    string   `json:"data"`
	Strings []string `json:"strings,omitempty"`
}

// NmapJSONOutput is nmap's JSON document: JSONOutput, but with dns_lookup
// only for a run of one host name or address. A run given several targets has
// dns_lookups instead, one per host name or address in the order given, and a
// prefix is swept without a lookup: an empty dns_lookup would only read as a
// failed one.
type NmapJSONOutput struct {
	InputParams    InputParams `json:"input_params"`
	ModuleName     string      `json:"module_name"`
	DNSLookup      *DNSLookup  `json:"dns_lookup,omitempty"`
	DNSLookups     []DNSLookup `json:"dns_lookups,omitempty"`
	Stats          any         `json:"stats"`
	EndTime        int64       `json:"end_time_unixtime_µs"`
	StartTime      int64       `json:"start_time_unixtime_µs"`
	TotalTimeTaken int64       `json:"total_time_taken_µs"`
	Error          string      `json:"error"`
	// Warnings are the run's WARN lines: a sweep of public addresses (#106).
	Warnings []string `json:"warnings,omitempty"`
	// ParamsIgnored is the shared switches set on the command line that the
	// command does not use, in their long form ("--delay"); left out when
	// there are none (#151).
	ParamsIgnored []string `json:"params_ignored,omitempty"`
}

// LocalJSONOutput is the JSON document of a command that never looks up a
// name ("cidr", "wol", "disk"): JSONOutput without dns_lookup, which would only
// ever read as a failed lookup. Everything else is the same shape.
type LocalJSONOutput struct {
	InputParams    InputParams `json:"input_params"`
	ModuleName     string      `json:"module_name"`
	Stats          any         `json:"stats"`
	EndTime        int64       `json:"end_time_unixtime_µs"`
	StartTime      int64       `json:"start_time_unixtime_µs"`
	TotalTimeTaken int64       `json:"total_time_taken_µs"`
	Error          string      `json:"error"`
	// Warnings are the run's WARN lines: disk's buffered I/O, for one.
	Warnings []string `json:"warnings,omitempty"`
	// ParamsIgnored is the switches set on the command line that did nothing in
	// this run, in their long form ("--delay"); left out when there are none
	// (#151). disk sets it itself; for the others it comes from
	// SetParamsIgnored.
	ParamsIgnored []string `json:"params_ignored,omitempty"`
}

// DiskSettings is what "disk" was asked to do (#85): the run's knobs, as they
// were applied - BlockSizeBytes is the default when --bs was not given.
type DiskSettings struct {
	Pattern         string `json:"pattern"`                // "random" or "sequential"
	Phases          string `json:"phases"`                 // "write,read", "read", "write" or "mixed"
	ReadPercent     *int   `json:"read_percent,omitempty"` // of a mixed phase (--mix)
	BlockSizeBytes  int64  `json:"block_size_bytes"`       // one I/O; 0 with --randombs or --smallfiles
	Jobs            int    `json:"jobs"`                   // I/Os in flight in each target
	WorkingSetBytes int64  `json:"working_set_bytes"`      // of each target; 0: the whole device, or --smallfiles
	DurationMs      int64  `json:"duration_ms"`            // of each phase
	Keep            bool   `json:"keep"`                   // files left in place
	// BlockSizeMinBytes and BlockSizeMaxBytes are --randombs: each I/O's size was
	// picked at random between them, in 4K steps.
	BlockSizeMinBytes int64 `json:"block_size_min_bytes,omitempty"`
	BlockSizeMaxBytes int64 `json:"block_size_max_bytes,omitempty"`
	RatePerJob        int   `json:"rate_per_job,omitempty"` // --rate: I/Os (files) a second for each job; 0: no limit
	SmallFiles        bool  `json:"small_files,omitempty"`  // --smallfiles: phases create, read and delete whole files
	FileSizeBytes     int64 `json:"file_size_bytes,omitempty"`
}

// SpeedSettings is the test "speed" ran (#118), after defaults, as the
// server accepted it.
type SpeedSettings struct {
	Direction      string `json:"direction"` // "upload" (this machine sends), "download" (--reverse) or "both" (--bidir)
	Protocol       string `json:"protocol"`  // "tcp" or "udp"
	Streams        int    `json:"streams"`   // in each direction
	DurationMs     int64  `json:"duration_ms"`
	IntervalMs     int64  `json:"interval_ms"`
	OmitMs         int64  `json:"omit_ms,omitempty"`  // left out of the totals (--omit)
	BitsPerSecond  int64  `json:"bitrate_bits_per_s"` // in each direction; 0: TCP as fast as it goes
	BlockSizeBytes int    `json:"block_size_bytes"`   // each TCP write, or each UDP datagram's payload
}

// SpeedCount is what arrived - in one stream, or all of a direction's streams
// together - over some time, as the receiver counted it. The UDP fields are
// set for a UDP test only: there, 0 lost is an answer.
type SpeedCount struct {
	Stream        int      `json:"stream,omitempty"` // 1 to streams; absent for a sum
	Bytes         int64    `json:"bytes"`
	Duration      int64    `json:"duration_µs"`
	BitsPerSecond int64    `json:"bits_per_s"`
	Datagrams     *int64   `json:"datagrams,omitempty"`    // UDP: arrived
	Lost          *int64   `json:"lost,omitempty"`         // UDP: did not arrive
	LossPercent   *float64 `json:"loss_percent,omitempty"` // UDP: of those sent
	OutOfOrder    *int64   `json:"out_of_order,omitempty"` // UDP: arrived after one sent later
	Jitter        *float64 `json:"jitter_µs,omitempty"`    // UDP: RFC 3550's estimate, at the end
}

// SpeedInterval is one interval of one direction: its sum, and each stream's
// when there are several.
type SpeedInterval struct {
	Index   int   `json:"index"`
	Start   int64 `json:"start_µs"` // since the receiver started counting
	End     int64 `json:"end_µs"`
	Omitted bool  `json:"omitted,omitempty"` // inside --omit: not in the totals
	SpeedCount
	Streams []SpeedCount `json:"streams,omitempty"`
}

// SpeedStats is one direction of a "speed" test: the totals over the
// intervals not omitted, what the sender sent, each stream's totals when
// there are several, and every interval.
type SpeedStats struct {
	Direction string `json:"direction"` // "upload" or "download"
	SpeedCount
	SentBytes     int64           `json:"sent_bytes"`
	SentDatagrams *int64          `json:"sent_datagrams,omitempty"` // UDP
	Streams       []SpeedCount    `json:"streams,omitempty"`
	Intervals     []SpeedInterval `json:"intervals"`
}

// SpeedTestEvent is one test "listen speed" ran or refused, one JSON line
// each with --json. Settings and Stats are absent for a test refused or failed
// before it started; Refused says the client was told no, and Error why.
type SpeedTestEvent struct {
	Client     string         `json:"client"`
	UnixTimeUs int64          `json:"unixtime_µs"`
	Settings   *SpeedSettings `json:"settings,omitempty"`
	Stats      []SpeedStats   `json:"stats,omitempty"`
	Refused    bool           `json:"refused,omitempty"`
	Error      string         `json:"error,omitempty"`
	// ParamsIgnored is on the first event alone (#151): see SetParamsIgnored.
	ParamsIgnored []string `json:"params_ignored,omitempty"`
}

// DiskStats is one direction of one phase of "disk" on one target: what shint
// measured itself, each of its own reads or writes timed from the call to its
// return - never the operating system's disk counters (see docs/src/disk.md).
type DiskStats struct {
	Target string `json:"target"` // the directory or device given; "total" for all of them together
	Kind   string `json:"kind"`   // "directory", "device", or "total"
	// Targets is how many directories and devices a "total" adds up, measured at the same time.
	Targets int `json:"targets,omitempty"`
	// Filesystem is the directory's filesystem as the system names it (ext4, apfs, zfs, nfs4,
	// cifs, NTFS ...), when it can be read; NetworkFilesystem says its files are on another
	// machine (NFS, SMB, sshfs, a Windows network drive), so the run measured that too.
	Filesystem        string      `json:"filesystem,omitempty"`
	NetworkFilesystem bool        `json:"network_filesystem,omitempty"`
	IO                string      `json:"io"`                // "direct" or "buffered"
	IONote            string      `json:"io_note,omitempty"` // why buffered
	Phase             string      `json:"phase"`             // "write", "read" or "mixed"; "create", "read" or "delete" with --smallfiles
	Direction         string      `json:"direction"`         // "read", "write"; "delete" with --smallfiles
	Pattern           string      `json:"pattern"`           // "random" or "sequential"
	BlockSizeBytes    int64       `json:"block_size_bytes"`  // 0 with --randombs (see min and max) or --smallfiles
	BlockSizeMinBytes int64       `json:"block_size_min_bytes,omitempty"`
	BlockSizeMaxBytes int64       `json:"block_size_max_bytes,omitempty"`
	FileSizeBytes     int64       `json:"file_size_bytes,omitempty"` // --smallfiles: ops are files, iops files a second
	RatePerJob        int         `json:"rate_per_job,omitempty"`
	Jobs              int         `json:"jobs"`
	WorkingSetBytes   int64       `json:"working_set_bytes"`
	Ops               int64       `json:"ops"`
	Bytes             int64       `json:"bytes"`
	Duration          int64       `json:"duration_µs"` // the phase's wall time
	IOPS              float64     `json:"iops"`
	BytesPerSecond    float64     `json:"throughput_bytes_per_s"`
	Latency           DiskLatency `json:"latency_µs"`
	Interrupted       bool        `json:"interrupted,omitempty"`
}

// DiskLatency is the spread of one direction's I/O times, in microseconds:
// min, avg and max exact, the percentiles from a histogram within about 1%.
type DiskLatency struct {
	Min  float64 `json:"min"`
	Avg  float64 `json:"avg"`
	P50  float64 `json:"p50"`
	P90  float64 `json:"p90"`
	P99  float64 `json:"p99"`
	P999 float64 `json:"p99_9"`
	Max  float64 `json:"max"`
}

// LogWithTimestamp formats a single human-readable log line uniformly across
// every module: "<timestamp>: [<module>] <OK|ERROR> <message>" (LogWithLevel
// for a line with another level, such as Response Received). Keeping the
// prefix identical for telnet/ping/web/nmap/udp/listen output makes the
// stream easy to grep/parse regardless of which command produced it.
func LogWithTimestamp(module string, message string, iserror bool) string {
	level := LevelOK
	if iserror {
		level = LevelError
	}
	return LogWithLevel(module, level, message)
}

// The levels a text line can carry, right after its [module]. Most lines are
// OK or ERROR, and ERROR is kept for a check that failed: a run with an ERROR line
// exits 1. WARN is advisory - something worth knowing that does not fail the
// check, such as `web -k` skipping certificate checks or a certificate that
// expires soon - so a run with WARN lines and no ERROR exits 0. A line that shows
// an HTTP response is Response Received, because a response arrived whatever its
// status - the status itself (403 Forbidden, say) is on the line, in status= and
// status_text=.
const (
	LevelOK               = "OK"
	LevelError            = "ERROR"
	LevelWarn             = "WARN"
	LevelResponseReceived = "Response Received"
)

// LogWithLevel is LogWithTimestamp with the level given: one of the Level
// constants.
func LogWithLevel(module, level, message string) string {
	return fmt.Sprintf("%s: [%s] %s %s", time.Now().Format(DATETIMEFORMAT), module, level, message) + ignoredSuffix()
}

// LogToStderr is LogWithLevel for a line that goes to stderr, as listen
// tcp's notice does: it never carries the ignored= field, which belongs on
// the first line of the output itself.
func LogToStderr(module, level, message string) string {
	return fmt.Sprintf("%s: [%s] %s %s", time.Now().Format(DATETIMEFORMAT), module, level, message)
}

// Fields renders a uniform, greppable "key=value" suffix used by every
// module's per-attempt log line, e.g. Fields("host", ip, "port", 443, "time", d).
// Values are formatted with %v; a string containing whitespace is quoted, and any
// other value holding something that does not print - a control character, a byte
// that is not UTF-8 - is escaped as Escape does. A value is as often what a
// server, a packet or a certificate said as what shint worked out, and raw, an
// escape sequence in it would act on the terminal and a line break would forge a
// log line. A value that is already escaped comes out as it went in.
func Fields(kv ...any) string {
	if len(kv)%2 != 0 {
		panic("lib.Fields: odd number of arguments")
	}
	parts := make([]string, 0, len(kv)/2)
	for i := 0; i < len(kv); i += 2 {
		key := fmt.Sprint(kv[i])
		val := kv[i+1] //nolint:gosec // G602: len(kv) is even, checked above
		str := fmt.Sprint(val)
		if s, ok := val.(string); ok && strings.ContainsAny(s, " \t") {
			str = strconv.Quote(s) // escapes what does not print, too
		} else if !isPrintable(str) {
			str = Escape([]byte(str))
		}
		parts = append(parts, key+"="+str)
	}
	return strings.Join(parts, " ")
}

// Escape renders bytes that came from somewhere else - a packet, a DNS record,
// a certificate - as one line that is safe to print: printable text as it is,
// and everything else escaped: \n \r \t for line breaks and tabs, \xNN for other
// control characters and for bytes that are not valid UTF-8, \uNNNN for
// non-printable characters above 0x7F. Written raw, such bytes garble the
// terminal, let escape sequences act on it and let a line break forge a log
// line; escaped they can do none of those. Its result is printable, so escaping
// it again changes nothing. It neither trims nor truncates.
func Escape(b []byte) string {
	var sb strings.Builder
	for len(b) > 0 {
		r, size := utf8.DecodeRune(b)
		switch {
		case r == utf8.RuneError && size == 1:
			fmt.Fprintf(&sb, "\\x%02x", b[0])
		case r == '\n':
			sb.WriteString(`\n`)
		case r == '\r':
			sb.WriteString(`\r`)
		case r == '\t':
			sb.WriteString(`\t`)
		case r < 0x20 || r == 0x7f:
			fmt.Fprintf(&sb, "\\x%02x", r)
		case !unicode.IsPrint(r):
			fmt.Fprintf(&sb, "\\u%04x", r)
		default:
			sb.WriteRune(r)
		}
		b = b[size:]
	}
	return sb.String()
}

// isPrintable is whether Escape would leave s as it is.
func isPrintable(s string) bool {
	for i, r := range s {
		if r == utf8.RuneError {
			if _, size := utf8.DecodeRuneInString(s[i:]); size == 1 {
				return false
			}
		}
		if r < 0x20 || r == 0x7f || !unicode.IsPrint(r) {
			return false
		}
	}
	return true
}

// LogStats renders the uniform "=== <module> STATISTICS ===" summary banner
// shared by telnet/web/nmap/icmp/udp text-mode output.
func LogStats(modulename string, stats []time.Duration, iterations int) string {
	pad := 45 - len(modulename)
	if pad < 1 {
		pad = 1
	}
	header := "\n" + strings.Repeat("=", pad) + " " + modulename + " STATISTICS " + strings.Repeat("=", pad) + "\n"
	if iterations <= 0 {
		return header + "Requests sent: 0, Response received: " + strconv.Itoa(len(stats))
	}
	if len(stats) > 0 {
		min, avg, max := GetMinAvgMax(stats)
		return header + "Requests sent: " + strconv.Itoa(iterations) + ", Response received: " + strconv.Itoa(len(stats)) + ", Success: " + strconv.Itoa(len(stats)*100/iterations) + "%\nLatency: minimum: " + min.String() + ", average: " + avg.String() + ", maximum: " + max.String()
	}
	return header + "Requests sent: " + strconv.Itoa(iterations) + ", Response received: 0\nLatency: minimum: 0, average: 0, maximum: 0"
}

// Verbose enables extra diagnostic lines about what a command's shared
// internal steps are doing while they run - not the result, which is always
// printed regardless, but the steps that led to it (a name resolving, the
// authoritative servers being found, ...). It is off by default; set once at
// startup with SetVerbose, the same way NetworkType is set once with
// SetIPFamily, so a shared lib function (ResolveName and the like) can act on
// it without every caller threading a flag down to it by hand.
//
// Verbose lines are for a human reading text-mode output: --json is
// unaffected (see LogVerbose), and a command may choose not to add any -
// nothing requires it. What each one shows, if anything, is decided per call
// site as it is added, not applied uniformly.
var Verbose = false

// verboseOut is where LogVerbose writes; a var, like lookupAddr in rdns.go, so
// a test can substitute a buffer instead of touching the real stderr.
var verboseOut io.Writer = os.Stderr

// SetVerbose applies the --verbose flag.
func SetVerbose(v bool) {
	Verbose = v
}

// LogVerbose writes a verbose diagnostic line to stderr - never stdout, so it
// cannot land in a result a script might be reading even outside --json, and
// never needs a file-target flag: `2> file` already does that job. It is a
// no-op unless Verbose is set, so a call site does not need its own "if
// Verbose" guard first. module names the internal step (e.g. "resolve"), not
// necessarily the command the user typed - several commands share the same
// underlying step and the line should read the same from all of them.
func LogVerbose(module, message string) {
	if !Verbose {
		return
	}
	_, _ = fmt.Fprintf(verboseOut, "%s: [%s] VERBOSE %s\n", time.Now().Format(DATETIMEFORMAT), module, message)
}
