package main

import (
	"bytes"
	"context"
	"encoding/json"
	"encoding/pem"
	"errors"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"golang.org/x/net/dns/dnsmessage"
)

// TestMain lets the tests below run the real CLI without a build step: when
// SHINT_TEST_RUN_MAIN is set, this test binary behaves as `shint` itself, so
// a test can start it as a subprocess and check the actual exit status and
// output streams - the things a shell script sees.
func TestMain(m *testing.M) {
	if os.Getenv("SHINT_TEST_RUN_MAIN") == "1" {
		main() // exits the process itself
		return
	}
	os.Exit(m.Run())
}

// runShint runs the CLI with args and returns its exit status, stdout, stderr.
func runShint(t *testing.T, args ...string) (code int, stdout, stderr string) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, os.Args[0], args...)
	cmd.Env = append(os.Environ(), "SHINT_TEST_RUN_MAIN=1")
	var out, errb bytes.Buffer
	cmd.Stdout, cmd.Stderr = &out, &errb
	err := cmd.Run()
	var exitErr *exec.ExitError
	switch {
	case err == nil:
		code = 0
	case errors.As(err, &exitErr):
		code = exitErr.ExitCode()
	default:
		t.Fatalf("could not run shint %v: %v", args, err)
	}
	return code, out.String(), errb.String()
}

// make profile builds shint with -tags profiling and asks each run for a CPU and a
// memory profile (test/profile/profile.py). A build with the tag writes both; any
// other build - the release binaries, and this test binary - ignores the variables.
func TestProfilesOnlyFromAProfilingBuild(t *testing.T) {
	dir := t.TempDir()
	cpu, mem := filepath.Join(dir, "cpu.pprof"), filepath.Join(dir, "mem.pprof")
	profileEnv := []string{"SHINT_CPUPROFILE=" + cpu, "SHINT_MEMPROFILE=" + mem}

	cmd := exec.Command(os.Args[0], "cidr", "10.0.0.0/8")
	cmd.Env = append(append(os.Environ(), "SHINT_TEST_RUN_MAIN=1"), profileEnv...)
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("shint cidr: %v\n%s", err, out)
	}
	for _, p := range []string{cpu, mem} {
		if _, err := os.Stat(p); err == nil {
			t.Errorf("a build without -tags profiling wrote %s", filepath.Base(p))
		}
	}

	bin := filepath.Join(dir, "shint-profiling")
	if runtime.GOOS == "windows" {
		bin += ".exe" // Windows starts only a file named .exe; without it Run failed, unnoticed
	}
	build := exec.Command("go", "build", "-tags", "profiling", "-o", bin, ".")
	build.Env = append(os.Environ(), "CGO_ENABLED=0")
	if out, err := build.CombinedOutput(); err != nil {
		t.Fatalf("go build -tags profiling: %v\n%s", err, out)
	}
	for _, args := range [][]string{{"cidr", "10.0.0.0/8"}, {"cidr", "not-a-prefix"}} { // exit 0, and a usage error
		cmd = exec.Command(bin, args...)
		cmd.Env = append(os.Environ(), profileEnv...)
		_ = cmd.Run()
		for _, p := range []string{cpu, mem} {
			if st, err := os.Stat(p); err != nil || st.Size() == 0 {
				t.Errorf("shint %v with -tags profiling: no %s (%v)", args, filepath.Base(p), err)
			}
			_ = os.Remove(p)
		}
	}
}

// --version and -v print the version, then the Go toolchain and the platform
// the binary was built for, in go version's own words (issue #77), then the
// project's page, on one line. The version stays the first word: the battery
// and make release's check of a downloaded binary read only that.
func TestVersionShowsTheGoToolchainAndPlatform(t *testing.T) {
	want := Version + " (" + runtime.Version() + " " + runtime.GOOS + "/" + runtime.GOARCH + ") https://github.com/dmartsapp/shint\n"
	for _, flag := range []string{"--version", "-v"} {
		code, stdout, stderr := runShint(t, flag)
		if code != 0 || stdout != want || stderr != "" {
			t.Errorf("shint %s = exit %d, stdout %q, stderr %q; want exit 0, %q", flag, code, stdout, stderr, want)
		}
		if first := strings.Fields(stdout); len(first) == 0 || first[0] != Version {
			t.Errorf("shint %s: the first word is not the version %q: %q", flag, Version, stdout)
		}
	}
}

// A URL without a scheme is fetched over https://, and when the server behind it
// speaks plain HTTP the failure says so instead of leaving a bare TLS error.
func TestWebWithoutASchemeExplainsAPlainHTTPServer(t *testing.T) {
	plain := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { _, _ = w.Write([]byte("ok")) }))
	defer plain.Close()
	hostport := strings.TrimPrefix(plain.URL, "http://")
	code, out, _ := runShint(t, "web", hostport, "--delay", "0", "--timeout", "2")
	if code != 1 || !strings.Contains(out, "use http:// in the URL") {
		t.Errorf("exit %d, output:\n%s", code, out)
	}
	code, out, _ = runShint(t, "web", "http://"+hostport, "--delay", "0", "--timeout", "2")
	if code != 0 || !strings.Contains(out, "status=200") {
		t.Errorf("with http:// it should work: exit %d, output:\n%s", code, out)
	}
	code, out, errOut := runShint(t, "web", "ftp://"+hostport)
	if code != 2 || out != "" || !strings.Contains(errOut, `unsupported scheme "ftp"`) {
		t.Errorf("ftp: exit %d, stdout %q, stderr %q", code, out, errOut)
	}
}

func tcpListener(t *testing.T) (port int) {
	t.Helper()
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = l.Close() })
	return l.Addr().(*net.TCPAddr).Port
}

func closedTCPPort(t *testing.T) int {
	t.Helper()
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	port := l.Addr().(*net.TCPAddr).Port
	_ = l.Close()
	return port
}

func udpSocket(t *testing.T, echo bool) (port int) {
	t.Helper()
	c, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.ParseIP("127.0.0.1")})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	go func() {
		buf := make([]byte, 2048)
		for {
			n, from, err := c.ReadFromUDP(buf)
			if err != nil {
				return
			}
			if echo {
				_, _ = c.WriteToUDP(buf[:n], from)
			}
		}
	}()
	return c.LocalAddr().(*net.UDPAddr).Port
}

// dnsSocket is a minimal DNS server on loopback: it answers "nx.example." with
// NXDOMAIN and any other name with one record of the type asked (A, AAAA, MX or PTR).
func dnsSocket(t *testing.T) (port int) {
	t.Helper()
	c, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.ParseIP("127.0.0.1")})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	go func() {
		buf := make([]byte, 512)
		for {
			n, from, err := c.ReadFromUDP(buf)
			if err != nil {
				return
			}
			var req dnsmessage.Message
			if req.Unpack(buf[:n]) != nil || len(req.Questions) != 1 {
				continue
			}
			q := req.Questions[0]
			resp := dnsmessage.Message{
				Header:    dnsmessage.Header{ID: req.ID, Response: true, RecursionDesired: true, RecursionAvailable: true},
				Questions: req.Questions,
			}
			if q.Name.String() == "nx.example." {
				resp.RCode = dnsmessage.RCodeNameError
			} else {
				h := dnsmessage.ResourceHeader{Name: q.Name, Class: dnsmessage.ClassINET, TTL: 60, Type: q.Type}
				switch q.Type {
				case dnsmessage.TypeMX:
					resp.Answers = []dnsmessage.Resource{{Header: h, Body: &dnsmessage.MXResource{Pref: 10, MX: dnsmessage.MustNewName("mail.example.")}}}
				case dnsmessage.TypePTR:
					resp.Answers = []dnsmessage.Resource{{Header: h, Body: &dnsmessage.PTRResource{PTR: dnsmessage.MustNewName("host.example.")}}}
				case dnsmessage.TypeAAAA:
					resp.Answers = []dnsmessage.Resource{{Header: h, Body: &dnsmessage.AAAAResource{AAAA: [16]byte{0x20, 0x01, 0x0d, 0xb8, 15: 1}}}}
				default:
					resp.Answers = []dnsmessage.Resource{{Header: h, Body: &dnsmessage.AResource{A: [4]byte{192, 0, 2, 1}}}}
				}
			}
			if packed, err := resp.Pack(); err == nil {
				_, _ = c.WriteToUDP(packed, from)
			}
		}
	}()
	return c.LocalAddr().(*net.UDPAddr).Port
}

// ntpSocket is a minimal SNTP server on loopback: it answers every 48-byte
// request with a well-formed reply stamped with the real time.
func ntpSocket(t *testing.T) (port int) {
	t.Helper()
	c, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.ParseIP("127.0.0.1")})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	stamp := func() uint64 {
		now := time.Now()
		return uint64(now.Unix()+2208988800)<<32 | (uint64(now.Nanosecond())<<32)/1e9
	}
	go func() {
		buf := make([]byte, 512)
		for {
			n, from, err := c.ReadFromUDP(buf)
			if err != nil {
				return
			}
			if n < 48 {
				continue
			}
			reply := make([]byte, 48)
			reply[0], reply[1] = 4<<3|4, 2 // version 4, server mode, stratum 2
			copy(reply[24:32], buf[40:48]) // originate = the client's transmit
			for i, v := range [2]uint64{stamp(), stamp()} {
				for b := 0; b < 8; b++ {
					reply[32+i*8+b] = byte(v >> (56 - 8*b))
				}
			}
			_, _ = c.WriteToUDP(reply, from)
		}
	}()
	return c.LocalAddr().(*net.UDPAddr).Port
}

func closedUDPPort(t *testing.T) int {
	t.Helper()
	c, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.ParseIP("127.0.0.1")})
	if err != nil {
		t.Fatal(err)
	}
	port := c.LocalAddr().(*net.UDPAddr).Port
	_ = c.Close()
	return port
}

// The three exit statuses, as documented on the exitOK/exitFailure/exitUsage
// constants: 0 every check passed, 1 at least one check failed, 2 misuse.
func TestExitStatus(t *testing.T) {
	open := strconv.Itoa(tcpListener(t))
	closed := strconv.Itoa(closedTCPPort(t))
	const dead = "this-host-should-not-exist.invalid"

	web200 := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { _, _ = w.Write([]byte("ok")) }))
	defer web200.Close()
	web404 := httptest.NewServer(http.NotFoundHandler())
	defer web404.Close()

	// tls: an HTTPS server whose certificate (for 127.0.0.1, ::1 and example.com, until
	// 2084) is trusted only through --cacert, written here as a PEM file.
	tlsUp := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {}))
	defer tlsUp.Close()
	tlsPort := strconv.Itoa(tlsUp.Listener.Addr().(*net.TCPAddr).Port)
	tlsCA := filepath.Join(t.TempDir(), "ca.pem")
	if err := os.WriteFile(tlsCA, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: tlsUp.Certificate().Raw}), 0o600); err != nil {
		t.Fatal(err)
	}
	webPort := web200.Listener.Addr().(*net.TCPAddr).Port

	udpEcho := strconv.Itoa(udpSocket(t, true))
	udpSilent := strconv.Itoa(udpSocket(t, false))
	udpClosed := strconv.Itoa(closedUDPPort(t))
	ntpUp := strconv.Itoa(ntpSocket(t))
	dnsUp := "@127.0.0.1:" + strconv.Itoa(dnsSocket(t))
	dnsDown := "@127.0.0.1:" + strconv.Itoa(closedUDPPort(t))

	fast := []string{"--delay", "0", "--timeout", "2"}
	cases := []struct {
		name string
		args []string
		want int
	}{
		// telnet
		{"telnet open port", []string{"telnet", "127.0.0.1", open}, 0},
		{"telnet connection refused", []string{"telnet", "127.0.0.1", closed}, 1},
		{"telnet dns failure", []string{"telnet", dead, "80"}, 1},
		{"telnet port out of range", []string{"telnet", "127.0.0.1", "99999"}, 2},
		{"telnet missing argument", []string{"telnet", "127.0.0.1"}, 2},
		{"telnet count zero", []string{"telnet", "127.0.0.1", open, "--count", "0"}, 2},

		// web: a response is a response, whatever its status; no response is a failure
		{"web 200", []string{"web", web200.URL}, 0},
		{"web 404 is still a response", []string{"web", web404.URL}, 0},
		{"web with --timing", []string{"web", web200.URL, "--timing"}, 0},
		{"web --timing, connection refused", []string{"web", "http://127.0.0.1:" + closed + "/", "--timing"}, 1},
		{"web connection refused", []string{"web", "http://127.0.0.1:" + closed + "/"}, 1},
		{"web unknown flag", []string{"web", web200.URL, "--nope"}, 2},
		{"web without a scheme is https, and a plain server is a failed check", []string{"web", strings.TrimPrefix(web200.URL, "http://")}, 1},
		{"web unsupported scheme", []string{"web", "ftp://127.0.0.1/"}, 2},
		{"web no host", []string{"web", "http://"}, 2},
		{"web scheme typo", []string{"web", "http:127.0.0.1"}, 2},

		// tls: a chain that verifies passes; untrusted, the wrong name, no TLS or no server fail
		{"tls trusted through --cacert", []string{"tls", "127.0.0.1", tlsPort, "--cacert", tlsCA}, 0},
		{"tls trusted, json", []string{"tls", "127.0.0.1", tlsPort, "--cacert", tlsCA, "--json"}, 0},
		{"tls --servername the certificate is for", []string{"tls", "127.0.0.1", tlsPort, "--cacert", tlsCA, "--servername", "example.com"}, 0},
		{"tls untrusted", []string{"tls", "127.0.0.1", tlsPort}, 1},
		{"tls a name the certificate is not for", []string{"tls", "127.0.0.1", tlsPort, "--cacert", tlsCA, "--servername", "other.example"}, 1},
		{"tls expiring within --fail-days", []string{"tls", "127.0.0.1", tlsPort, "--cacert", tlsCA, "--fail-days", "40000"}, 1},
		{"tls a plain-text port", []string{"tls", "127.0.0.1", strconv.Itoa(webPort)}, 1},
		{"tls connection refused", []string{"tls", "127.0.0.1", closed}, 1},
		{"tls dns failure", []string{"tls", dead}, 1},
		{"tls port out of range", []string{"tls", "127.0.0.1", "99999"}, 2},
		{"tls negative --warn-days", []string{"tls", "127.0.0.1", tlsPort, "--warn-days", "-1"}, 2},
		{"tls negative --fail-days", []string{"tls", "127.0.0.1", tlsPort, "--fail-days", "-1"}, 2},
		{"tls --cacert that does not exist", []string{"tls", "127.0.0.1", tlsPort, "--cacert", "no-such-file.pem"}, 2},
		{"tls missing argument", []string{"tls"}, 2},
		{"tls too many arguments", []string{"tls", "127.0.0.1", tlsPort, "extra"}, 2},
		{"tls an IPv6 address with -4", []string{"tls", "::1", tlsPort, "-4"}, 2},

		// nmap
		{"nmap finds an open port", []string{"nmap", "127.0.0.1", "--from", open, "--to", open}, 0},
		{"nmap finding nothing is a completed scan", []string{"nmap", "127.0.0.1", "--from", closed, "--to", closed}, 0},
		{"nmap dns failure", []string{"nmap", dead}, 1},
		{"nmap from greater than to", []string{"nmap", "127.0.0.1", "--from", "90", "--to", "10"}, 2},

		// udp: only evidence the port is closed (or an error) is a failure
		{"udp reply", []string{"udp", "127.0.0.1", udpEcho, "--data", "x"}, 0},
		{"udp no reply is inconclusive", []string{"udp", "127.0.0.1", udpSilent}, 0},
		{"udp closed port", []string{"udp", "127.0.0.1", udpClosed}, 1},
		{"udp dns failure", []string{"udp", dead, "53"}, 1},

		// -4 / -6: restrict the family; a contradiction is a usage error
		{"telnet -4 on an IPv4 address", []string{"telnet", "127.0.0.1", open, "-4"}, 0},
		{"telnet an IPv6 address with -4", []string{"telnet", "::1", open, "-4"}, 2},
		{"telnet an IPv4 address with -6", []string{"telnet", "127.0.0.1", open, "-6"}, 2},
		{"telnet -4 and -6 together", []string{"telnet", "127.0.0.1", open, "-4", "-6"}, 2},
		{"ping an IPv6 address with -4", []string{"ping", "::1", "-4"}, 2},
		{"nmap an IPv6 address with -4", []string{"nmap", "::1", "-4"}, 2},
		{"udp an IPv4 address with -6", []string{"udp", "127.0.0.1", udpEcho, "-6"}, 2},
		{"web an IPv4 URL with -6", []string{"web", web200.URL, "-6"}, 2},
		{"web -4 on an IPv4 URL", []string{"web", web200.URL, "--ipv4"}, 0},
		{"ntp an IPv6 address with -4", []string{"ntp", "::1", "-4"}, 2},
		{"rdns -4 on an IPv4 address", []string{"rdns", "127.0.0.1", "-4"}, 0},
		{"wol has no IPv6", []string{"wol", "aa:bb:cc:dd:ee:ff", "-6"}, 2},

		// ntp: no usable time reply is a failure; --max-offset makes the offset a check
		{"ntp answers", []string{"ntp", "127.0.0.1", "--port", ntpUp}, 0},
		{"ntp offset within --max-offset", []string{"ntp", "127.0.0.1", "--port", ntpUp, "--max-offset", "5000"}, 0},
		{"ntp no reply", []string{"ntp", "127.0.0.1", "--port", udpSilent, "--timeout", "1"}, 1},
		{"ntp dns failure", []string{"ntp", dead}, 1},
		{"ntp port out of range", []string{"ntp", "127.0.0.1", "--port", "99999"}, 2},
		{"ntp negative --max-offset", []string{"ntp", "127.0.0.1", "--max-offset", "-1"}, 2},
		{"ntp missing argument", []string{"ntp"}, 2},

		// wol: sent is success (there is no reply to wait for); bad input is a usage error
		{"wol sent", []string{"wol", "aa:bb:cc:dd:ee:ff", "--broadcast", "127.0.0.1", "--port", udpSilent}, 0},
		{"wol bad MAC", []string{"wol", "not-a-mac"}, 2},
		{"wol IPv6 broadcast", []string{"wol", "aa:bb:cc:dd:ee:ff", "--broadcast", "::1"}, 2},
		{"wol port zero", []string{"wol", "aa:bb:cc:dd:ee:ff", "--port", "0"}, 2},
		{"wol count zero", []string{"wol", "aa:bb:cc:dd:ee:ff", "--count", "0"}, 2},

		// rdns: a name is a success; an address without one is a failed check
		{"rdns localhost", []string{"rdns", "127.0.0.1"}, 0},
		{"rdns no PTR record", []string{"rdns", "192.0.2.1", "--timeout", "2"}, 1},
		{"rdns dns failure", []string{"rdns", dead}, 1},
		{"rdns missing argument", []string{"rdns"}, 2},
		{"rdns count zero", []string{"rdns", "127.0.0.1", "--count", "0"}, 2},

		// cidr: pure computation; only bad input fails, and that is a usage error
		{"cidr IPv4", []string{"cidr", "192.168.1.10/24"}, 0},
		{"cidr several, both families", []string{"cidr", "10.0.0.0/8", "2001:db8::/32", "8.8.8.8"}, 0},
		{"cidr prefix out of range", []string{"cidr", "10.0.0.0/33"}, 2},
		{"cidr one bad among good", []string{"cidr", "10.0.0.0/8", "nope"}, 2},
		{"cidr missing argument", []string{"cidr"}, 2},

		// values that are not a wait but an overflow, and inputs that used to crash or be waved through
		{"telnet timeout beyond a day", []string{"telnet", "127.0.0.1", open, "--timeout", "86401"}, 2},
		{"telnet timeout that overflows a duration", []string{"telnet", "127.0.0.1", open, "--timeout", "10000000000"}, 2},
		{"telnet timeout of a day is fine", []string{"telnet", "127.0.0.1", open, "--timeout", "86400", "--delay", "0"}, 0},
		{"telnet delay that overflows", []string{"telnet", "127.0.0.1", open, "--delay", "9223372036854775807"}, 2},
		{"telnet negative delay", []string{"telnet", "127.0.0.1", open, "--delay", "-1"}, 2},
		{"ping timeout beyond a day", []string{"ping", "127.0.0.1", "--timeout", "86401"}, 2},
		{"web delay beyond a day", []string{"web", web200.URL, "--delay", "86400001"}, 2},
		{"udp negative payload", []string{"udp", "127.0.0.1", udpEcho, "--payload", "-1"}, 2},
		{"udp payload larger than a datagram", []string{"udp", "127.0.0.1", udpEcho, "--payload", "65508"}, 2},
		{"udp payload of int64 max", []string{"udp", "127.0.0.1", udpEcho, "--payload", "9223372036854775807"}, 2},
		{"udp zero payload is valid", []string{"udp", "127.0.0.1", udpEcho, "--payload", "0"}, 0},
		{"udp hex", []string{"udp", "127.0.0.1", udpEcho, "--hex", "00 01 ff"}, 0},
		{"udp hex without separators", []string{"udp", "127.0.0.1", udpEcho, "--hex", "0001FF"}, 0},
		{"udp hex with colons", []string{"udp", "127.0.0.1", udpEcho, "--hex", "00:01:ff"}, 0},
		{"udp hex ignores --payload", []string{"udp", "127.0.0.1", udpEcho, "--hex", "00", "--payload", "-1"}, 0},
		{"udp hex odd digit count", []string{"udp", "127.0.0.1", udpEcho, "--hex", "abc"}, 2},
		{"udp hex not hex", []string{"udp", "127.0.0.1", udpEcho, "--hex", "zz"}, 2},
		{"udp hex with a 0x prefix", []string{"udp", "127.0.0.1", udpEcho, "--hex", "0x00"}, 2},
		{"udp hex empty", []string{"udp", "127.0.0.1", udpEcho, "--hex", ""}, 2},
		{"udp hex and data", []string{"udp", "127.0.0.1", udpEcho, "--hex", "00", "--data", "x"}, 2},
		{"udp hex larger than a datagram", []string{"udp", "127.0.0.1", udpEcho, "--hex", strings.Repeat("ab", 65508)}, 2},
		{"listen unknown subcommand", []string{"listen", "bogus"}, 2},
		{"completion unknown subcommand", []string{"completion", "bogus"}, 2},
		{"listen negative count", []string{"listen", "tcp", closed, "--count", "-1"}, 2},
		{"listen negative timeout", []string{"listen", "udp", closed, "--timeout", "-1"}, 2},
		{"listen timeout beyond a day", []string{"listen", "http", closed, "--timeout", "86401"}, 2},

		// dns: a question that gets no record of the type asked is a failed check
		{"dns answered", []string{"dns", "example.com", dnsUp}, 0},
		{"dns one type", []string{"dns", "example.com", "MX", dnsUp}, 0},
		{"dns reverse", []string{"dns", "192.0.2.1", dnsUp}, 0},
		{"dns json", []string{"dns", "example.com", "A", dnsUp, "--json"}, 0},
		{"dns no such domain", []string{"dns", "nx.example", "A", dnsUp}, 1},
		{"dns no server listening", []string{"dns", "example.com", "A", dnsDown, "--timeout", "1"}, 1},
		{"dns server name that does not resolve", []string{"dns", "example.com", "@" + dead}, 1},
		{"dns missing argument", []string{"dns"}, 2},
		{"dns unsupported type", []string{"dns", "example.com", "BOGUS", dnsUp}, 2},
		{"dns type with an address", []string{"dns", "192.0.2.1", "MX", dnsUp}, 2},
		{"dns two servers", []string{"dns", "example.com", dnsUp, dnsUp}, 2},
		{"dns label too long", []string{"dns", strings.Repeat("a", 64) + ".com", dnsUp}, 2},
		{"dns both families", []string{"dns", "-4", "-6", "example.com", dnsUp}, 2},
		{"dns count zero", []string{"dns", "example.com", dnsUp, "--count", "0"}, 2},

		// ip: reads the interface table; a name that does not exist is a failed check
		{"ip all interfaces", []string{"ip"}, 0},
		{"ip json", []string{"ip", "--json"}, 0},
		{"ip unknown interface", []string{"ip", "no-such-interface0"}, 1},
		{"ip both families", []string{"ip", "-4", "-6"}, 2},
		{"ip too many arguments", []string{"ip", "en0", "lo0"}, 2},

		// ping (no ICMP privileges needed for these)
		{"ping dns failure", []string{"ping", dead}, 1},
		{"ping timeout zero", []string{"ping", "127.0.0.1", "--timeout", "0"}, 2},
		{"ping payload too large", []string{"ping", "127.0.0.1", "--payload", "5000"}, 2},
		{"ping payload negative", []string{"ping", "127.0.0.1", "--payload", "-1"}, 2},

		// listen
		{"listen bad port", []string{"listen", "tcp", "99999"}, 2},
		{"listen port already in use", []string{"listen", "tcp", open, "--bind", "127.0.0.1"}, 1},

		// generic
		{"unknown command", []string{"bogus"}, 2},
		{"help", []string{"--help"}, 0},
		{"version", []string{"--version"}, 0},
	}
	// Windows cannot run these: the port-unreachable report (#141), and a command line of
	// more than 32,767 characters.
	notOnWindows := map[string]string{
		"udp closed port":                "Windows: Go turns off UDP port-unreachable reports (go.dev/issue/5834), so a closed UDP port only times out (#141)",
		"udp hex larger than a datagram": "Windows: a command line is at most 32,767 characters",
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if why, ok := notOnWindows[tc.name]; ok && runtime.GOOS == "windows" {
				t.Skip(why)
			}
			args := tc.args
			if tc.args[0] != "listen" && tc.args[0] != "ping" && !strings.HasPrefix(tc.args[0], "-") && tc.args[0] != "bogus" {
				// the quick defaults, except for a flag the case sets itself: the last one wins,
				// and a case about --timeout or --delay must not have its value overridden
				args = append([]string{}, tc.args...)
				for i := 0; i < len(fast); i += 2 {
					set := false
					for _, a := range tc.args {
						set = set || a == fast[i]
					}
					if !set {
						args = append(args, fast[i], fast[i+1])
					}
				}
			}
			code, stdout, stderr := runShint(t, args...)
			if code != tc.want {
				t.Errorf("shint %v: exit status %d, want %d\nstdout:\n%s\nstderr:\n%s", args, code, tc.want, stdout, stderr)
			}
		})
	}
}

// Usage errors belong on stderr and must not touch stdout, so a script piping
// stdout (or --json into jq) never mixes them with results.
func TestUsageErrorsGoToStderrOnly(t *testing.T) {
	for _, args := range [][]string{
		{"telnet", "127.0.0.1", "99999"},
		{"nmap", "127.0.0.1", "--from", "90", "--to", "10"},
		{"telnet", "127.0.0.1"},
		{"cidr", "10.0.0.0/33"},
		{"cidr"},
		{"dns"},
		{"dns", "example.com", "BOGUS"},
		{"listen", "bogus"},
		{"telnet", "127.0.0.1", "22", "--timeout", "10000000000"},
		{"udp", "127.0.0.1", "9", "--payload", "-1"},
		{"ip", "-4", "-6"},
		{"ip", "a", "b"},
		{"rdns"},
		{"wol", "not-a-mac"},
		{"ntp", "127.0.0.1", "--port", "0"},
		{"bogus"},
	} {
		code, stdout, stderr := runShint(t, args...)
		if code != 2 {
			t.Errorf("shint %v: exit status %d, want 2", args, code)
		}
		if stdout != "" {
			t.Errorf("shint %v: usage error leaked onto stdout:\n%s", args, stdout)
		}
		if strings.TrimSpace(stderr) == "" {
			t.Errorf("shint %v: no message on stderr", args)
		}
		if n := strings.Count(stderr, "unknown command"); n > 1 {
			t.Errorf("shint %v: error printed %d times, want once:\n%s", args, n, stderr)
		}
	}
}

// A failed check under --json is still exactly one JSON document on stdout
// (exit status 1), with the failure recorded in stats - never a stray text
// line in front of it.
func TestFailuresUnderJSONAreStillJSON(t *testing.T) {
	closed := strconv.Itoa(closedTCPPort(t))
	for _, tc := range []struct {
		name string
		args []string
	}{
		{"web connection refused", []string{"web", "--json", "http://127.0.0.1:" + closed + "/", "--timeout", "2", "--delay", "0"}},
		{"telnet connection refused", []string{"telnet", "--json", "127.0.0.1", closed, "--timeout", "2", "--delay", "0"}},
		{"ping dns failure", []string{"ping", "--json", "this-host-should-not-exist.invalid"}},
		{"udp closed port", []string{"udp", "--json", "127.0.0.1", strconv.Itoa(closedUDPPort(t)), "--timeout", "2", "--delay", "0"}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if tc.args[0] == "udp" && runtime.GOOS == "windows" {
				t.Skip("Windows: Go turns off UDP port-unreachable reports (go.dev/issue/5834), so a closed UDP port only times out (#141)")
			}
			code, stdout, stderr := runShint(t, tc.args...)
			if code != 1 {
				t.Errorf("exit status %d, want 1\nstdout:\n%s\nstderr:\n%s", code, stdout, stderr)
			}
			if !json.Valid([]byte(stdout)) {
				t.Fatalf("stdout is not a single JSON document:\n%s", stdout)
			}
			if stderr != "" {
				t.Errorf("unexpected stderr:\n%s", stderr)
			}
		})
	}

	t.Run("web failure is recorded in stats", func(t *testing.T) {
		_, stdout, _ := runShint(t, "web", "--json", "http://127.0.0.1:"+closed+"/", "--timeout", "2", "--delay", "0")
		var doc struct {
			Stats []struct {
				Success bool     `json:"success"`
				Errors  []string `json:"errors"`
			} `json:"stats"`
		}
		if err := json.Unmarshal([]byte(stdout), &doc); err != nil {
			t.Fatal(err)
		}
		if len(doc.Stats) != 1 || doc.Stats[0].Success || len(doc.Stats[0].Errors) == 0 {
			t.Errorf("expected one failed stat with an error, got %+v", doc.Stats)
		}
	})
}

// udp --hex puts exactly the bytes it was given on the wire - a zero byte and bytes that
// are not text included - which --data cannot do.
func TestUDPHexReachesTheWireExactly(t *testing.T) {
	c, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.ParseIP("127.0.0.1")})
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = c.Close() }()
	got := make(chan []byte, 4)
	go func() {
		buf := make([]byte, 2048)
		for {
			n, from, err := c.ReadFromUDP(buf)
			if err != nil {
				return
			}
			got <- append([]byte(nil), buf[:n]...)
			_, _ = c.WriteToUDP(buf[:n], from)
		}
	}()
	port := strconv.Itoa(c.LocalAddr().(*net.UDPAddr).Port)

	for _, tc := range []struct {
		hex  string
		want []byte
	}{
		{"00010203ff", []byte{0, 1, 2, 3, 0xff}},
		{"DE AD be ef", []byte{0xde, 0xad, 0xbe, 0xef}},
		{"12:34:01:00", []byte{0x12, 0x34, 0x01, 0x00}},
	} {
		code, stdout, stderr := runShint(t, "udp", "127.0.0.1", port, "--hex", tc.hex, "--delay", "0", "--timeout", "2")
		if code != 0 {
			t.Fatalf("--hex %q: exit status %d\n%s%s", tc.hex, code, stdout, stderr)
		}
		select {
		case b := <-got:
			if string(b) != string(tc.want) {
				t.Errorf("--hex %q: the server received % x, want % x", tc.hex, b, tc.want)
			}
		case <-time.After(3 * time.Second):
			t.Fatalf("--hex %q: the server received nothing", tc.hex)
		}
		if want := "sent=" + strconv.Itoa(len(tc.want)) + " received=" + strconv.Itoa(len(tc.want)); !strings.Contains(stdout, want) {
			t.Errorf("--hex %q: the log should say %q:\n%s", tc.hex, want, stdout)
		}
	}

	// the usage errors say what is wrong, on stderr, and send nothing
	for hex, want := range map[string]string{"abc": "odd number", "0xff": "not a hex digit", "": "at least one byte"} {
		code, stdout, stderr := runShint(t, "udp", "127.0.0.1", port, "--hex", hex)
		if code != 2 || stdout != "" || !strings.Contains(stderr, want) {
			t.Errorf("--hex %q: exit status %d, stdout %q, stderr %q; want 2, nothing, and %q", hex, code, stdout, stderr, want)
		}
	}
	select {
	case b := <-got:
		t.Errorf("a usage error must send nothing, but the server received % x", b)
	case <-time.After(300 * time.Millisecond):
	}
	if code, _, stderr := runShint(t, "udp", "127.0.0.1", port, "--hex", "00", "--data", "x"); code != 2 || !strings.Contains(stderr, "--hex and --data cannot be used together") {
		t.Errorf("--hex with --data: exit status %d, stderr %q", code, stderr)
	}
}

// A listener that finishes its work (its --count reached) exits 0.
func TestListenExitsZeroWhenDone(t *testing.T) {
	port := closedTCPPort(t)
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, os.Args[0], "listen", "tcp", strconv.Itoa(port), "--bind", "127.0.0.1", "--count", "2", "--timeout", "5")
	cmd.Env = append(os.Environ(), "SHINT_TEST_RUN_MAIN=1")
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	dial := func() bool {
		c, err := net.Dial("tcp", "127.0.0.1:"+strconv.Itoa(port))
		if err != nil {
			return false
		}
		_ = c.Close()
		return true
	}
	for i := 0; i < 2; { // two connections use up --count 2
		if dial() {
			i++
		} else {
			time.Sleep(50 * time.Millisecond)
		}
	}
	if err := cmd.Wait(); err != nil {
		t.Fatalf("listener that reached its --count should exit 0, got: %v", err)
	}
}

// listenOnce runs `listen <proto>` on a free loopback port until it has served
// one connection (tcp) or one request (http), and returns what it printed.
func listenOnce(t *testing.T, proto string, extra ...string) (stdout, stderr string) {
	t.Helper()
	port := strconv.Itoa(closedTCPPort(t))
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, os.Args[0], append([]string{"listen", proto, port, "--bind", "127.0.0.1", "--count", "1", "--timeout", "5"}, extra...)...)
	cmd.Env = append(os.Environ(), "SHINT_TEST_RUN_MAIN=1")
	var out, errb bytes.Buffer
	cmd.Stdout, cmd.Stderr = &out, &errb
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	for {
		var err error
		if proto == "http" {
			var resp *http.Response
			if resp, err = http.Get("http://127.0.0.1:" + port + "/"); err == nil {
				_ = resp.Body.Close()
			}
		} else {
			var c net.Conn
			if c, err = net.Dial("tcp", "127.0.0.1:"+port); err == nil {
				_, _ = c.Write([]byte("hi"))
				_ = c.Close()
			}
		}
		if err == nil {
			break
		}
		time.Sleep(50 * time.Millisecond)
	}
	if err := cmd.Wait(); err != nil {
		t.Fatalf("listen %s: %v\nstdout:\n%s\nstderr:\n%s", proto, err, out.String(), errb.String())
	}
	return out.String(), errb.String()
}

// listen tcp says that v4.8.0 is the last release with it (#48) - on stderr,
// once, with --json too - and stdout, what a script reads, carries none of it.
// listen http, what it becomes, says nothing of the kind.
func TestListenTCPSaysV480IsItsLastRelease(t *testing.T) {
	const notice = "WARN v4.8.0 is the last release with listen tcp "
	for _, extra := range [][]string{nil, {"--json"}} {
		stdout, stderr := listenOnce(t, "tcp", extra...)
		if n := strings.Count(stderr, notice); n != 1 || strings.Count(stderr, "\n") != 1 || !strings.Contains(stderr, "listen http") {
			t.Errorf("listen tcp %v: want the notice once, alone, on stderr; stderr:\n%s", extra, stderr)
		}
		if strings.Contains(stdout, "v4.8.0") || !strings.Contains(stdout, "hi") {
			t.Errorf("listen tcp %v: stdout is not just the listener's own:\n%s", extra, stdout)
		}
		for _, line := range strings.Split(strings.TrimSpace(stdout), "\n") {
			if extra != nil && !json.Valid([]byte(line)) {
				t.Errorf("listen tcp --json: a line on stdout is not JSON: %q", line)
			}
		}
	}
	if _, stderr := listenOnce(t, "http"); stderr != "" {
		t.Errorf("listen http printed on stderr:\n%s", stderr)
	}
}

// TestScanContextHasNoDeadline pins the fix for nmap scans being cut short:
// the scan's context may be cancelled (Ctrl+C) but must never carry a
// deadline, in particular not one derived from --timeout, which is only the
// per-port connect timeout.
func TestInterruptContextHasNoDeadline(t *testing.T) {
	ctx, stop := interruptContext()
	defer stop()
	if deadline, ok := ctx.Deadline(); ok {
		t.Fatalf("interrupt context has a deadline (%v); --timeout must bound each operation, not the whole run", deadline)
	}
	if ctx.Err() != nil {
		t.Fatalf("interrupt context starts out cancelled: %v", ctx.Err())
	}
}

// TestUDPHelpDoesNotPromiseEscapes: the udp help once showed --data "\x00\x00",
// which reads as two zero bytes but is eight ordinary characters - the shell
// passes the backslashes through and shint sends the text as typed (a
// listener received `bytes=8 preview=\x00\x00`). The help must not suggest
// escapes work, and must say they are not interpreted.
func TestUDPHelpDoesNotPromiseEscapes(t *testing.T) {
	code, stdout, stderr := runShint(t, "udp", "--help")
	if code != 0 {
		t.Fatalf("udp --help exited %d: %s", code, stderr)
	}
	if strings.Contains(stdout, `\x00\x00`) {
		t.Errorf("udp --help still shows the misleading \\x00\\x00 example:\n%s", stdout)
	}
	if !strings.Contains(stdout, "not interpreted") {
		t.Errorf("udp --help should say that backslash escapes are not interpreted:\n%s", stdout)
	}
	if !strings.Contains(stdout, `--data "hello"`) {
		t.Errorf("udp --help should show a working --data example:\n%s", stdout)
	}
}

// With -4 a name that resolves to both families is checked over IPv4 only: every
// address in the report is an IPv4 one (and with -6, an IPv6 one, wherever the
// machine has IPv6 loopback at all).
func TestFamilyFlagsRestrictWhatIsChecked(t *testing.T) {
	open := strconv.Itoa(tcpListener(t))
	for _, tc := range []struct {
		flag string
		is4  bool
	}{{"-4", true}, {"-6", false}} {
		code, stdout, stderr := runShint(t, "telnet", "localhost", open, tc.flag, "--json", "--delay", "0", "--timeout", "2")
		var doc struct {
			DNS struct {
				Success bool     `json:"success"`
				IPs     []string `json:"resolved_addresses"`
			} `json:"dns_lookup"`
			Stats []struct {
				Address string `json:"address"`
			} `json:"stats"`
		}
		if err := json.Unmarshal([]byte(stdout), &doc); err != nil {
			t.Fatalf("%s: not JSON (exit %d): %v\n%s\n%s", tc.flag, code, err, stdout, stderr)
		}
		if !doc.DNS.Success {
			if tc.is4 {
				t.Fatalf("%s: localhost did not resolve: %s", tc.flag, stdout)
			}
			t.Skipf("%s: this machine has no IPv6 for localhost", tc.flag)
		}
		for _, ip := range doc.DNS.IPs {
			if (net.ParseIP(ip).To4() != nil) != tc.is4 {
				t.Errorf("%s: resolved %s, the wrong family", tc.flag, ip)
			}
		}
		for _, s := range doc.Stats {
			if (net.ParseIP(s.Address).To4() != nil) != tc.is4 {
				t.Errorf("%s: checked %s, the wrong family", tc.flag, s.Address)
			}
		}
		if tc.is4 && code != 0 {
			t.Errorf("-4 against an IPv4 listener should pass, exit %d:\n%s", code, stdout)
		}
	}
}

// startShint starts the CLI as a subprocess whose stdout can be watched while it
// runs, which runShint (it waits for the process to end) cannot do.
type liveShint struct {
	cmd *exec.Cmd
	mu  sync.Mutex
	buf bytes.Buffer
}

func startShint(t *testing.T, args ...string) *liveShint {
	t.Helper()
	l := &liveShint{cmd: exec.Command(os.Args[0], args...)}
	l.cmd.Env = append(os.Environ(), "SHINT_TEST_RUN_MAIN=1")
	pipe, err := l.cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err := l.cmd.Start(); err != nil {
		t.Fatal(err)
	}
	go func() {
		chunk := make([]byte, 4096)
		for {
			n, err := pipe.Read(chunk)
			l.mu.Lock()
			l.buf.Write(chunk[:n])
			l.mu.Unlock()
			if err != nil {
				return
			}
		}
	}()
	t.Cleanup(func() { _ = l.cmd.Process.Kill() })
	return l
}

func (l *liveShint) output() string {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.buf.String()
}

// waitFor blocks until the output contains want at least n times.
func (l *liveShint) waitFor(t *testing.T, want string, n int) {
	t.Helper()
	deadline := time.Now().Add(20 * time.Second)
	for strings.Count(l.output(), want) < n {
		if time.Now().After(deadline) {
			t.Fatalf("waited for %d x %q; output so far:\n%s", n, want, l.output())
		}
		time.Sleep(20 * time.Millisecond)
	}
}

// Ctrl+C on a repeating check ends the run the way it ends when it finishes: the
// statistics, the done line, and a line saying how far it got - and exit status
// 1, because the run was cut short. Not a bare "^C" and nothing else.
func TestCtrlCShowsTheSummary(t *testing.T) { // telnet, web, udp - and ntp, rdns, wol
	web200 := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { _, _ = w.Write([]byte("ok")) }))
	defer web200.Close()
	open := strconv.Itoa(tcpListener(t))
	udpEcho := strconv.Itoa(udpSocket(t, true))
	udpSilent := strconv.Itoa(udpSocket(t, false))
	ntpUp := strconv.Itoa(ntpSocket(t))

	for _, tc := range []struct {
		name, module, progress string
		summary                []string // what ends the output besides the "interrupted" line
		args                   []string
	}{
		{"web", "web", "] Response Received url=", []string{"web STATISTICS", "Requests sent: "}, []string{"web", web200.URL, "--count", "500", "--delay", "40"}},
		{"telnet", "telnet", "] OK connect ok", []string{"telnet STATISTICS", "Requests sent: "}, []string{"telnet", "127.0.0.1", open, "--count", "500", "--delay", "40"}},
		// udp has no statistics block; its summary is the done line
		{"udp", "udp", "] OK probe open", []string{"probes_sent="}, []string{"udp", "127.0.0.1", udpEcho, "--data", "x", "--count", "500", "--delay", "40"}},
		// the commands added in v4.1.0 end the same way
		{"ntp", "ntp", "] OK response server=", []string{"queries="}, []string{"ntp", "127.0.0.1", "--port", ntpUp, "--count", "500", "--delay", "40"}},
		{"rdns", "rdns", "] OK reverse lookup address=", []string{"lookups="}, []string{"rdns", "127.0.0.1", "--count", "500", "--delay", "40"}},
		{"wol", "wol", "] OK magic packet sent", []string{"packets_sent="}, []string{"wol", "aa:bb:cc:dd:ee:ff", "--broadcast", "127.0.0.1", "--port", udpSilent, "--count", "500", "--delay", "40"}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			l := startShint(t, tc.args...)
			l.waitFor(t, tc.progress, 3)
			if err := l.cmd.Process.Signal(os.Interrupt); err != nil {
				t.Skipf("this platform cannot deliver an interrupt to a process: %v", err)
			}
			done := make(chan error, 1)
			go func() { done <- l.cmd.Wait() }()
			var err error
			select {
			case err = <-done:
			case <-time.After(15 * time.Second):
				t.Fatalf("shint did not end after Ctrl+C; output:\n%s", l.output())
			}
			code := 0
			var exitErr *exec.ExitError
			if errors.As(err, &exitErr) {
				code = exitErr.ExitCode()
			} else if err != nil {
				t.Fatal(err)
			}
			out := l.output()
			if code != 1 {
				t.Errorf("exit status %d after Ctrl+C, want 1 (the run was cut short)\n%s", code, out)
			}
			wants := append([]string{"[" + tc.module + "] ERROR interrupted attempts_completed=", "attempts_planned=500", "[" + tc.module + "] OK done"}, tc.summary...)
			for _, want := range wants {
				if !strings.Contains(out, want) {
					t.Errorf("output lacks %q:\n%s", want, out)
				}
			}
		})
	}
}

// The User-Agent names the release whatever form the version was stamped in
// (#106): the source's default, a release build's tag/commit/time, make's
// tag-date, or a build of no release.
func TestReleaseVersion(t *testing.T) {
	for in, want := range map[string]string{
		"4.3.0":                           "4.3.0",
		"v4.4.0/1a2b3c/2026-11-29T10:00Z": "4.4.0",
		"v4.4.0-29112026100000":           "4.4.0",
		"v10.20.30":                       "10.20.30",
		"dev-18112026021500":              "dev",
		"dev":                             "dev",
		"":                                "dev",
		"4.4":                             "dev",
	} {
		if got := releaseVersion(in); got != want {
			t.Errorf("releaseVersion(%q) = %q, want %q", in, got, want)
		}
	}
	orig := Version
	defer func() { Version = orig }()
	Version = "v4.4.0/1a2b3c/2026-11-29T10:00Z"
	if got := userAgent(); got != "shint/4.4.0 (+https://github.com/dmartsapp/shint)" {
		t.Errorf("userAgent() = %q", got)
	}
}
