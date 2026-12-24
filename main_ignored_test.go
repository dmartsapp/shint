package main

import (
	"encoding/json"
	"reflect"
	"strings"
	"testing"
)

// #151: disk uses only --json of the shared switches. The others, set on the
// command line, are named on its first line and in its JSON; its own switches,
// and shared ones left at their defaults, never are; the exit status is the
// run's own.
func TestDiskNamesTheSharedSwitchesItIgnores(t *testing.T) {
	run := func(extra ...string) (int, string, string) {
		return runShint(t, append([]string{"disk", t.TempDir(), "--size", "1M", "--duration", "1", "--read", "--jobs", "2"}, extra...)...)
	}

	code, out, errs := run("--json", "--delay", "5", "-4", "--count", "3", "--verbose")
	if code != 0 {
		t.Fatalf("exit %d: %s", code, errs)
	}
	var doc struct {
		Ignored []string `json:"params_ignored"`
	}
	if err := json.Unmarshal([]byte(out), &doc); err != nil {
		t.Fatalf("not JSON: %v\n%s", err, out)
	}
	if want := []string{"--count", "--delay", "--ipv4", "--verbose"}; !reflect.DeepEqual(doc.Ignored, want) {
		t.Errorf("params_ignored %v, want %v (the long form, in name order; --json and disk's own switches never)", doc.Ignored, want)
	}

	code, out, errs = run("--timeout", "9", "--throttle", "--payload", "64", "-6")
	if code != 0 {
		t.Fatalf("exit %d: %s", code, errs)
	}
	first, _, _ := strings.Cut(out, "\n")
	if !strings.Contains(first, "[disk] OK start ") || !strings.HasSuffix(first, " ignored=--ipv6,--payload,--throttle,--timeout") {
		t.Errorf("the first line does not end with what was ignored: %s", first)
	}
	if strings.Count(out, "ignored=") != 1 {
		t.Errorf("ignored= said more than once:\n%s", out)
	}

	_, out, _ = run("--json")
	if strings.Contains(out, "params_ignored") {
		t.Errorf("params_ignored with nothing ignored:\n%s", out)
	}
	_, out, _ = run()
	if strings.Contains(out, "ignored=") {
		t.Errorf("ignored= with nothing ignored:\n%s", out)
	}
}
