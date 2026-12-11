package telnet

import (
	"context"
	"encoding/json"
	"regexp"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

func TestTelnetHandlerInterruptedReportsHowFarItGot(t *testing.T) {
	port, closeFn := testutil.EchoListener(t)
	defer closeFn()
	jsonOutput, throttle := false, false
	var ok bool
	ctx := testutil.CancelAfter(t, 400*time.Millisecond)
	out := testutil.RunWithin(t, 3*time.Second, func() {
		ok = Run(ctx, &jsonOutput, 200, 40, &throttle, 2, 4, port, "127.0.0.1")
	})
	if ok {
		t.Error("an interrupted run was cut short: it must not report success")
	}
	completed, planned := testutil.InterruptedCounts(t, out)
	if planned != 200 || completed < 3 || completed >= 200 {
		t.Errorf("completed %d of %d, want a few of 200", completed, planned)
	}
	if !strings.Contains(out, "Requests sent: "+strconv.Itoa(completed)+", Response received: "+strconv.Itoa(completed)) {
		t.Errorf("the statistics must describe the %d attempts that ran:\n%s", completed, out)
	}
	if got := strings.Count(out, "connect ok"); got != completed {
		t.Errorf("%d \"connect ok\" lines for %d completed attempts", got, completed)
	}
	if strings.Contains(out, "connect failed") {
		t.Errorf("an attempt cut off by Ctrl+C is not a failure:\n%s", out)
	}
	if !strings.Contains(out, "[telnet] OK done") {
		t.Errorf("an interrupted run still ends with its done line:\n%s", out)
	}
}

// The --delay between attempts is cut short too: a long delay must not make
// Ctrl+C wait it out. The first attempt starts at once (go-net's pacing), so
// the run is interrupted in the wait after it.
func TestTelnetHandlerInterruptCutsTheDelayShort(t *testing.T) {
	port, closeFn := testutil.EchoListener(t)
	defer closeFn()
	jsonOutput, throttle := false, false
	ctx := testutil.CancelAfter(t, 200*time.Millisecond)
	out := testutil.RunWithin(t, 1500*time.Millisecond, func() {
		Run(ctx, &jsonOutput, 5, 30000, &throttle, 2, 4, port, "127.0.0.1")
	})
	completed, planned := testutil.InterruptedCounts(t, out)
	if completed != 1 || planned != 5 {
		t.Errorf("completed %d of %d, want 1 of 5 (the first at once, then in the 30 s delay)", completed, planned)
	}
}

// --delay 0 runs the attempts at once; any other delay one at a time, each
// --delay after the previous one ended (#86); --throttle one at a time with a
// random wait.
func TestNewCheckerPacing(t *testing.T) {
	if c := newChecker(5, 0, false, 2); c.FromEnd || c.Interval >= 0 || c.MaxInFlight < 1 {
		t.Errorf("--delay 0: %+v, want concurrent attempts with no wait", c)
	}
	if c := newChecker(5, 250, false, 2); !c.FromEnd || c.Interval != 250*time.Millisecond {
		t.Errorf("--delay 250: %+v, want one at a time, 250ms after each ended", c)
	}
	if c := newChecker(5, 250, true, 2); !c.FromEnd || c.Interval >= 0 || c.Jitter != 10*time.Second {
		t.Errorf("--throttle: %+v, want one at a time with a random 0-10s wait", c)
	}
	if c := newChecker(5, 0, false, 3); c.Timeout != 3*time.Second || c.Count != 5 {
		t.Errorf("--timeout/--count not applied: %+v", c)
	}
}

// With a delay, attempts never overlap however slow the target: the next
// starts --delay after the previous one ended (#86).
func TestTelnetHandlerDelayIsFromTheEnd(t *testing.T) {
	// A port nothing answers on in time: 192.0.2.1 (TEST-NET-1) is never
	// routed, so each attempt runs its full 1 s timeout.
	jsonOutput, throttle := true, false
	start := time.Now()
	out := testutil.CaptureStdout(t, func() {
		Run(context.Background(), &jsonOutput, 2, 200, &throttle, 1, 4, 9, "192.0.2.1")
	})
	took := time.Since(start)
	if !strings.Contains(out, `"module_name": "telnet"`) {
		t.Fatalf("no JSON document:\n%s", out)
	}
	// start-to-start pacing would take about 1.2s; from the end, 2 x 1s + 200ms
	if took < 2100*time.Millisecond {
		t.Errorf("2 attempts of 1s, 200ms apart from the end, took %v: they overlapped", took)
	}
}

func TestTelnetHandlerInterruptedJSONIsOneCompleteDocument(t *testing.T) {
	port, closeFn := testutil.EchoListener(t)
	defer closeFn()
	jsonOutput, throttle := true, false
	ctx := testutil.CancelAfter(t, 350*time.Millisecond)
	var ok bool
	out := testutil.RunWithin(t, 3*time.Second, func() {
		ok = Run(ctx, &jsonOutput, 200, 40, &throttle, 2, 4, port, "127.0.0.1")
	})
	var doc struct {
		Error string `json:"error"`
		Stats []struct {
			Success bool `json:"success"`
		} `json:"stats"`
	}
	if err := json.Unmarshal([]byte(out), &doc); err != nil {
		t.Fatalf("not one JSON document: %v\n%s", err, out)
	}
	m := regexp.MustCompile(`^interrupted: (\d+) of 200 attempts completed$`).FindStringSubmatch(doc.Error)
	if ok || m == nil {
		t.Fatalf("ok=%v, error=%q", ok, doc.Error)
	}
	if n, _ := strconv.Atoi(m[1]); n != len(doc.Stats) || n == 0 {
		t.Errorf("error says %s attempts completed, stats has %d", m[1], len(doc.Stats))
	}
}
