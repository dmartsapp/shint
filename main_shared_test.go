package main

import (
	"encoding/json"
	"os"
	"reflect"
	"regexp"
	"runtime"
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

// flagsIn is the long names of the flags in one section ("Flags:", "Global
// Flags:") of a help text, in order; nil if it has no such section.
func flagsIn(help, heading string) []string {
	i := strings.Index(help, "\n"+heading+"\n")
	if i < 0 {
		return nil
	}
	rest := help[i+len(heading)+2:]
	if j := strings.Index(rest, "\n\n"); j >= 0 {
		rest = rest[:j]
	}
	var names []string
	for _, m := range regexp.MustCompile(`(?m)^\s+(?:-\w, )?--([a-z0-9-]+)`).FindAllStringSubmatch(rest, -1) {
		names = append(names, m[1])
	}
	return names
}

// #151: a command's help lists the shared switches it delivers and no other:
// what it cannot do, or has no use for, is not offered.
func TestEachCommandsHelpListsOnlyTheSharedSwitchesItDelivers(t *testing.T) {
	check := []string{"count", "delay", "ipv4", "ipv6", "json", "throttle", "timeout", "verbose"}
	withPayload := []string{"count", "delay", "ipv4", "ipv6", "json", "payload", "throttle", "timeout", "verbose"}
	family := []string{"ipv4", "ipv6", "json"}
	for cmd, want := range map[string][]string{
		"telnet": check, "web": check, "tls": check, "nmap": check, "rdns": check, "dns": check, "ntp": check,
		"ping": withPayload, "udp": withPayload,
		"wol":             {"count", "delay", "json", "throttle", "timeout"},
		"speed":           {"ipv4", "ipv6", "json", "verbose"},
		"cidr":            {"json"},
		"disk":            {"json"},
		"ip":              family,
		"ip route":        family,
		"ip arp":          family,
		"ss":              family,
		"listen":          {"json", "timeout"},
		"listen tcp":      {"bind", "count", "echo", "json", "timeout"},
		"listen udp":      {"bind", "count", "echo", "json"},
		"listen http":     {"bind", "count", "json", "timeout"},
		"listen speed":    {"bind", "count", "json"},
		"completion":      nil,
		"completion bash": nil,
	} {
		args := append(strings.Fields(cmd), "--help")
		code, out, errs := runShint(t, args...)
		if cmd == "ss" && !ssRunsHere() {
			continue // not offered here: TestACommandThatCannotRunHereIsNotOffered
		}
		if code != 0 {
			t.Errorf("%s --help: exit %d: %s", cmd, code, errs)
			continue
		}
		if got := flagsIn(out, "Global Flags:"); !reflect.DeepEqual(got, want) {
			t.Errorf("%s --help lists the shared switches %v, want %v", cmd, got, want)
		}
	}

	// shint help disk is disk --help; the root's own help still lists them all.
	_, out, _ := runShint(t, "help", "disk")
	if got := flagsIn(out, "Global Flags:"); !reflect.DeepEqual(got, []string{"json"}) {
		t.Errorf("shint help disk lists %v, want [json]", got)
	}
	_, out, _ = runShint(t, "--help")
	if got := flagsIn(out, "Flags:"); len(got) < 9 {
		t.Errorf("shint --help lists only %v", got)
	}

	// A usage error's help is the command's too.
	_, _, errs := runShint(t, "disk")
	if got := flagsIn(errs, "Global Flags:"); !reflect.DeepEqual(got, []string{"json"}) {
		t.Errorf("disk's usage text lists %v, want [json]", got)
	}

	// Shell completion offers what help shows.
	_, out, _ = runShint(t, "__complete", "disk", "--")
	if !strings.Contains(out, "--json") || strings.Contains(out, "--count") || strings.Contains(out, "--verbose") {
		t.Errorf("completing disk offers:\n%s", out)
	}
}

// With only devices to measure, disk's help leaves out what writes or makes
// files; with a directory, or no target, it lists them.
func TestDiskHelpForDevicesLeavesOutWhatTheyCannotDo(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip(os.DevNull + " is not a device path here")
	}
	directoryOnly := []string{"keep", "mix", "smallfiles", "write"}
	has := func(names []string, name string) bool {
		for _, n := range names {
			if n == name {
				return true
			}
		}
		return false
	}
	for _, c := range []struct {
		args  []string
		shown bool
	}{
		{[]string{"disk", "--help"}, true},
		{[]string{"disk", t.TempDir(), "--help"}, true},
		{[]string{"disk", os.DevNull, t.TempDir(), "--help"}, true},
		{[]string{"disk", os.DevNull, "--rand", "--help"}, false},
	} {
		_, out, _ := runShint(t, c.args...)
		own := flagsIn(out, "Flags:")
		for _, name := range directoryOnly {
			if has(own, name) != c.shown {
				t.Errorf("%v: --%s listed %v, want %v", c.args, name, has(own, name), c.shown)
			}
		}
		if !has(own, "size") || !has(own, "rate") {
			t.Errorf("%v: --size or --rate missing: %v", c.args, own)
		}
	}
}

// ssRunsHere: the systems ss reads the socket tables of.
func ssRunsHere() bool {
	switch runtime.GOOS {
	case "linux", "windows", "freebsd", "netbsd", "openbsd":
		return true
	}
	return false
}
