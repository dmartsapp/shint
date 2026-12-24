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

// sharedDelivered is the shared switches each command delivers, as its help
// must list them - written out here, not read from the declarations.
var sharedDelivered = func() map[string][]string {
	check := []string{"count", "delay", "ipv4", "ipv6", "json", "throttle", "timeout", "verbose"}
	withPayload := []string{"count", "delay", "ipv4", "ipv6", "json", "payload", "throttle", "timeout", "verbose"}
	family := []string{"ipv4", "ipv6", "json"}
	return map[string][]string{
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
	}
}()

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
	for cmd, want := range sharedDelivered {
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

// #151: every command names each shared switch it does not deliver, given on
// its command line, in --json's params_ignored, and none that it does; the
// exit status is the run's own. Each runs against nothing that answers - the
// notice does not depend on the outcome.
func TestEveryCommandNamesTheSharedSwitchesItIgnores(t *testing.T) {
	values := map[string][]string{"count": {"--count", "1"}, "delay": {"--delay", "0"}, "timeout": {"--timeout", "1"},
		"payload": {"--payload", "8"}, "throttle": {"--throttle"}, "ipv4": {"-4"}, "verbose": {"--verbose"}}
	shared := []string{"count", "delay", "ipv4", "payload", "throttle", "timeout", "verbose"} // -6 with -4 is a usage error
	for cmd, args := range map[string][]string{
		"telnet": {"telnet", "127.0.0.1", "1"}, "ping": {"ping", "127.0.0.1"}, "web": {"web", "http://127.0.0.1:1"},
		"tls": {"tls", "127.0.0.1", "1"}, "nmap": {"nmap", "127.0.0.1", "-p", "1"}, "udp": {"udp", "127.0.0.1", "9"},
		"rdns": {"rdns", "127.0.0.1"}, "dns": {"dns", "localhost", "A", "@127.0.0.1:1"}, "ntp": {"ntp", "127.0.0.1"},
		"wol": {"wol", "aa:bb:cc:dd:ee:ff", "--broadcast", "127.0.0.1"}, "cidr": {"cidr", "10.0.0.0/8"}, "ip": {"ip"},
		"ip route": {"ip", "route"}, "ip arp": {"ip", "arp"}, "ss": {"ss", "-l"}, "speed": {"speed", "127.0.0.1", "1"},
	} {
		if cmd == "ss" && !ssRunsHere() {
			continue
		}
		delivered := map[string]bool{}
		for _, name := range sharedDelivered[cmd] {
			delivered[name] = true
		}
		var given, want []string
		var usedArgs []string
		for _, name := range shared {
			if cmd == "web" && name == "payload" {
				continue // web's -P/--payload is its own: the request body
			}
			if delivered[name] {
				usedArgs = append(usedArgs, values[name]...)
			} else {
				given = append(given, values[name]...)
				want = append(want, "--"+name)
			}
		}
		for _, c := range []struct {
			extra []string
			want  []string
		}{{given, want}, {usedArgs, nil}} {
			run := append(append(append([]string{}, args...), c.extra...), "--json")
			code, out, errs := runShint(t, run...)
			if code == 2 {
				if cmd == "ping" && strings.Contains(errs, "ping ") {
					break // not offered here, as this user
				}
				t.Errorf("%v: usage error: %s", run, errs)
				continue
			}
			var doc struct {
				Ignored []string `json:"params_ignored"`
			}
			if err := json.Unmarshal([]byte(out), &doc); err != nil {
				t.Errorf("%v: not JSON (%v):\n%s", run, err, out)
				continue
			}
			if !reflect.DeepEqual(doc.Ignored, c.want) {
				t.Errorf("%v: params_ignored %v, want %v", run, doc.Ignored, c.want)
			}
		}
	}
}

// #151, the other way: a shared switch a command lists reaches it. Two runs
// that differ in that switch alone must say so in --json's input_params - a
// switch the command never passed on would leave them alike. -4/-6 and
// --verbose have tests of their own (lib/family_test.go, lib/output_test.go).
func TestEverySharedSwitchACommandListsReachesIt(t *testing.T) {
	variants := map[string][2][]string{
		"count": {{"--count", "1"}, {"--count", "2"}}, "delay": {{"--delay", "0"}, {"--delay", "1"}},
		"timeout": {{"--timeout", "1"}, {"--timeout", "2"}}, "payload": {{"--payload", "8"}, {"--payload", "16"}},
		"throttle": {{}, {"--throttle"}},
	}
	for cmd, args := range map[string][]string{
		"telnet": {"telnet", "127.0.0.1", "1"}, "ping": {"ping", "127.0.0.1"}, "web": {"web", "http://127.0.0.1:1"},
		"tls": {"tls", "127.0.0.1", "1"}, "nmap": {"nmap", "127.0.0.1", "-p", "1"}, "udp": {"udp", "127.0.0.1", "9"},
		"rdns": {"rdns", "127.0.0.1"}, "dns": {"dns", "localhost", "A", "@127.0.0.1:1"}, "ntp": {"ntp", "127.0.0.1"},
		"wol": {"wol", "aa:bb:cc:dd:ee:ff", "--broadcast", "127.0.0.1"},
	} {
		for _, name := range sharedDelivered[cmd] {
			v, ok := variants[name]
			if !ok {
				continue
			}
			var params [2]string
			skip := false
			for i := range v {
				run := append(append(append([]string{}, args...), v[i]...), "--json")
				code, out, errs := runShint(t, run...)
				if code == 2 && cmd == "ping" {
					skip = true // not offered here, as this user
					break
				}
				var doc struct {
					Params json.RawMessage `json:"input_params"`
				}
				if err := json.Unmarshal([]byte(out), &doc); err != nil {
					t.Fatalf("%v: exit %d, not JSON (%v): %s", run, code, err, errs)
				}
				params[i] = string(doc.Params)
			}
			if !skip && params[0] == params[1] {
				t.Errorf("%s lists --%s, but %v and %v give the same input_params: %s", cmd, name, v[0], v[1], params[0])
			}
		}
	}
}
