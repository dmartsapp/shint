package lib

import (
	"bytes"
	"errors"
	"net/http"
	"strings"
	"testing"
	"time"
)

// withVerbose points verboseOut at a buffer and sets Verbose for the
// duration of the test, restoring both after - the same swap-and-restore
// shape family_test.go uses for NetworkType.
func withVerbose(t *testing.T, v bool) *bytes.Buffer {
	t.Helper()
	oldOut, oldV := verboseOut, Verbose
	buf := &bytes.Buffer{}
	verboseOut, Verbose = buf, v
	t.Cleanup(func() { verboseOut, Verbose = oldOut, oldV })
	return buf
}

func TestLogWithTimestampOK(t *testing.T) {
	line := LogWithTimestamp("telnet", "connect ok host=1.2.3.4", false)
	if !strings.Contains(line, "[telnet]") {
		t.Errorf("expected module tag [telnet] in %q", line)
	}
	if !strings.Contains(line, "OK") {
		t.Errorf("expected OK status in %q", line)
	}
	if strings.Contains(line, "ERROR") {
		t.Errorf("did not expect ERROR status in %q", line)
	}
	if !strings.Contains(line, "connect ok host=1.2.3.4") {
		t.Errorf("expected message body preserved in %q", line)
	}
}

func TestLogWithTimestampError(t *testing.T) {
	line := LogWithTimestamp("web", "request failed", true)
	if !strings.Contains(line, "[web]") {
		t.Errorf("expected module tag [web] in %q", line)
	}
	if !strings.Contains(line, "ERROR") {
		t.Errorf("expected ERROR status in %q", line)
	}
}

func TestFields(t *testing.T) {
	got := Fields("host", "1.2.3.4", "port", 443, "time", 5*time.Millisecond)
	want := "host=1.2.3.4 port=443 time=5ms"
	if got != want {
		t.Errorf("Fields() = %q, want %q", got, want)
	}
}

func TestFieldsQuotesValuesWithSpaces(t *testing.T) {
	got := Fields("status", "200 OK")
	want := `status="200 OK"`
	if got != want {
		t.Errorf("Fields() = %q, want %q", got, want)
	}
}

// A value can be what a server, a packet or a certificate said: whatever in it
// does not print is escaped, so it can neither act on the terminal nor forge a
// log line - with or without a space to make Fields quote it: an NTP server's
// reference code, a certificate's name, the path a client asked for.
func TestFieldsEscapesWhatDoesNotPrint(t *testing.T) {
	for _, tc := range []struct {
		val  any
		want string
	}{
		{"\x1b[2J", `v=\x1b[2J`},
		{"/a\nFAKE-LOG-LINE", `v=/a\nFAKE-LOG-LINE`},
		{"caf\xff", `v=caf\xff`},
		{"zero\u200bwidth", `v=zero\u200bwidth`},
		{errors.New("bad\x1b]0;title\x07"), `v=bad\x1b]0;title\x07`},
		{"two words\x1b", `v="two words\x1b"`},
		{`already\x1bescaped`, `v=already\x1bescaped`},
		{"café", "v=café"},
	} {
		got := Fields("v", tc.val)
		if got != tc.want {
			t.Errorf("Fields(%q) = %q, want %q", tc.val, got, tc.want)
		}
		if strings.ContainsAny(got, "\x1b\n\r\x07") {
			t.Errorf("Fields(%q) = %q: a control character got through", tc.val, got)
		}
	}
}

// Escape's result is printable, so escaping it again changes nothing - which is
// what lets Fields escape every value without mangling one a handler escaped.
func TestEscapeIsIdempotent(t *testing.T) {
	for _, in := range []string{"plain", "\x1b[2J", "a\nb\tc\r", "\xff\xfe", "\u200b\u2028", `back\slash`, "\x00"} {
		once := Escape([]byte(in))
		if twice := Escape([]byte(once)); twice != once {
			t.Errorf("Escape(Escape(%q)) = %q, want %q", in, twice, once)
		}
		if !isPrintable(once) {
			t.Errorf("Escape(%q) = %q: not printable", in, once)
		}
	}
}

func TestFieldsPanicsOnOddArgs(t *testing.T) {
	defer func() {
		if r := recover(); r == nil {
			t.Error("expected panic for odd number of arguments, got none")
		}
	}()
	Fields("host", "1.2.3.4", "port") //nolint:staticcheck // SA5012: deliberately odd arity, this test exercises the panic on it
}

func TestLogStatsWithSuccesses(t *testing.T) {
	stats := []time.Duration{10 * time.Millisecond, 20 * time.Millisecond}
	out := LogStats("telnet", stats, 2)
	if !strings.Contains(out, "telnet STATISTICS") {
		t.Errorf("expected banner with module name, got %q", out)
	}
	if !strings.Contains(out, "Requests sent: 2, Response received: 2, Success: 100%") {
		t.Errorf("expected 100%% success line, got %q", out)
	}
}

func TestLogStatsWithNoResponses(t *testing.T) {
	out := LogStats("nmap", []time.Duration{}, 5)
	if !strings.Contains(out, "Response received: 0") {
		t.Errorf("expected zero responses noted, got %q", out)
	}
}

func TestLogStatsWithZeroIterationsDoesNotPanic(t *testing.T) {
	// Guards against a division-by-zero panic if a caller ever passes 0.
	out := LogStats("udp", []time.Duration{}, 0)
	if !strings.Contains(out, "Requests sent: 0") {
		t.Errorf("expected zero requests noted, got %q", out)
	}
}

func TestLogStatsPartialSuccess(t *testing.T) {
	stats := []time.Duration{10 * time.Millisecond}
	out := LogStats("nmap", stats, 4)
	if !strings.Contains(out, "Success: 25%") {
		t.Errorf("expected 25%% success line, got %q", out)
	}
}

func TestLogVerboseWritesWhenEnabled(t *testing.T) {
	buf := withVerbose(t, true)
	LogVerbose("resolve", "starting host=example.com")
	got := buf.String()
	if !strings.Contains(got, "[resolve] VERBOSE starting host=example.com") {
		t.Errorf("LogVerbose output = %q, missing the expected tag/message", got)
	}
}

func TestLogVerboseSilentByDefault(t *testing.T) {
	buf := withVerbose(t, false)
	LogVerbose("resolve", "starting host=example.com")
	if got := buf.String(); got != "" {
		t.Errorf("LogVerbose wrote %q while Verbose is false, want nothing", got)
	}
}

func TestSetVerboseAppliesTheFlag(t *testing.T) {
	old := Verbose
	t.Cleanup(func() { Verbose = old })
	SetVerbose(true)
	if !Verbose {
		t.Error("SetVerbose(true) left Verbose false")
	}
	SetVerbose(false)
	if Verbose {
		t.Error("SetVerbose(false) left Verbose true")
	}
}

// HTTPStatusText follows the IANA registry (RFC 9110), not Go's
// http.StatusText and not the server's reason phrase (issue #90).
func TestHTTPStatusText(t *testing.T) {
	for code, want := range map[int]string{
		200: "OK", 301: "Moved Permanently", 403: "Forbidden", 404: "Not Found", 500: "Internal Server Error",
		// where Go's names predate RFC 9110
		413: "Content Too Large", 414: "URI Too Long", 416: "Range Not Satisfiable", 422: "Unprocessable Content", 418: "(Unused)",
		306: "(Unused)", 510: "Not Extended (OBSOLETED)",
		// unregistered: the class RFC 9110 section 15 says to treat it as
		104: "Informational (1xx)", 299: "Successful (2xx)", 399: "Redirection (3xx)", 499: "Client Error (4xx)", 520: "Server Error (5xx)",
		// outside 100-599: invalid
		0: "Invalid", 99: "Invalid", 600: "Invalid", 999: "Invalid",
	} {
		if got := HTTPStatusText(code); got != want {
			t.Errorf("HTTPStatusText(%d) = %q, want %q", code, got, want)
		}
	}
}

// Every code Go has a name for is in the registry table too, so none of them
// falls back to its class. A new Go release naming a new code fails this until
// the table (from the IANA registry) has it.
func TestHTTPStatusTextKnowsEveryCodeGoNames(t *testing.T) {
	for code := 100; code <= 599; code++ {
		if http.StatusText(code) == "" {
			continue
		}
		if _, ok := httpStatusNames[code]; !ok {
			t.Errorf("%d (%s to Go) is not in httpStatusNames", code, http.StatusText(code))
		}
	}
}

func TestLogWithLevel(t *testing.T) {
	got := LogWithLevel("web", LevelResponseReceived, "url=x status=403 status_text=Forbidden")
	if !strings.HasSuffix(got, ": [web] Response Received url=x status=403 status_text=Forbidden") {
		t.Errorf("LogWithLevel() = %q", got)
	}
	if got := LogWithTimestamp("web", "request failed", true); !strings.HasSuffix(got, ": [web] ERROR request failed") {
		t.Errorf("LogWithTimestamp(error) = %q", got)
	}
}
