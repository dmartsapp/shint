package main

import (
	"errors"
	"fmt"
	"os"
	"runtime"
	"strconv"
	"strings"
	"testing"
)

// testAvailability lets a test run shint as if a module said no, which no
// test machine may: SHINT_TEST_REFUSE=ping,ip-route refuses those (named by
// command path without "shint", with "-" for spaces), and
// SHINT_TEST_TRACE_CHECKS=1 writes "checked <path>" to stderr for each check
// asked, and SHINT_TEST_OFFER_ALL=1 offers every command whatever its module
// says - the man page lists them all. Only the test binary has this.
func testAvailability() {
	refused := map[string]bool{}
	for _, name := range strings.Split(os.Getenv("SHINT_TEST_REFUSE"), ",") {
		refused[name] = name != ""
	}
	trace := os.Getenv("SHINT_TEST_TRACE_CHECKS") == "1"
	all := os.Getenv("SHINT_TEST_OFFER_ALL") == "1"
	for i := range availability {
		a := &availability[i]
		cmd, check := a.cmd, a.check
		a.check = func() error {
			// asked once main has built the tree: "ip route" -> "ip-route"
			name := strings.ReplaceAll(strings.TrimPrefix(cmd.CommandPath(), cmd.Root().Name()+" "), " ", "-")
			if trace {
				fmt.Fprintln(os.Stderr, "checked", name)
			}
			switch {
			case refused[name]:
				return errors.New(name + " is refused by the test")
			case all:
				return nil
			}
			return check()
		}
	}
}

// commandsListed is the commands a help text lists under Available Commands.
func commandsListed(help string) []string {
	i := strings.Index(help, "Available Commands:\n")
	if i < 0 {
		return nil
	}
	var names []string
	for _, line := range strings.Split(help[i+len("Available Commands:\n"):], "\n") {
		if line == "" {
			break
		}
		names = append(names, strings.Fields(line)[0])
	}
	return names
}

func listed(names []string, name string) bool {
	for _, n := range names {
		if n == name {
			return true
		}
	}
	return false
}

// #151: a command its module says cannot run here is not offered - not in
// the help, the command list or completion - and typed anyway says why in one
// line, exit status 2, doing nothing.
func TestACommandThatCannotRunHereIsNotOffered(t *testing.T) {
	t.Setenv("SHINT_TEST_REFUSE", "ping,ip-route")

	_, out, _ := runShint(t, "--help")
	if cmds := commandsListed(out); listed(cmds, "ping") || !listed(cmds, "telnet") {
		t.Errorf("shint --help lists %v: ping is refused, telnet is not", cmds)
	}
	if first, _, _ := strings.Cut(out, "\n"); strings.Contains(first, "ping") {
		t.Errorf("the description still names ping: %s", first)
	}
	if !strings.Contains(out, "ip          List this machine's interfaces and addresses - and with ip arp, its neighbours\n") {
		t.Errorf("ip's description should name ip arp alone:\n%s", out)
	}

	for _, c := range []struct {
		name string
		args []string
	}{
		{"ping", []string{"ping", "127.0.0.1"}}, {"ping", []string{"ping"}}, {"ping", []string{"ping", "--help"}},
		{"ping", []string{"ping", "127.0.0.1", "--json", "--count", "x"}}, {"ip-route", []string{"ip", "route"}},
	} {
		code, out, errs := runShint(t, c.args...)
		if code != 2 || out != "" || strings.Count(errs, "\n") != 1 || !strings.Contains(errs, ": "+c.name+" is refused") {
			t.Errorf("%v: exit %d, stdout %q, stderr %q: want exit 2 and one line on stderr saying why", c.args, code, out, errs)
		}
	}

	_, out, _ = runShint(t, "ip", "--help")
	if cmds := commandsListed(out); listed(cmds, "route") || !listed(cmds, "arp") {
		t.Errorf("ip --help lists %v", cmds)
	}
	_, out, _ = runShint(t, "__complete", "p")
	if strings.Contains(out, "ping") {
		t.Errorf("completion offers ping:\n%s", out)
	}
	_, out, _ = runShint(t, "__complete", "ip", "")
	if strings.Contains(out, "route") || !strings.Contains(out, "arp") {
		t.Errorf("completing ip offers:\n%s", out)
	}
}

// A module is asked only when its answer matters to the run: ping's check
// opens a socket, and disk has no business doing that.
func TestAModuleIsAskedOnlyWhenItMatters(t *testing.T) {
	t.Setenv("SHINT_TEST_TRACE_CHECKS", "1")
	for _, c := range []struct {
		args []string
		want []string
	}{
		{[]string{"cidr", "10.0.0.0/8"}, nil},
		{[]string{"disk", "--help"}, []string{"disk"}},
		{[]string{"ip", "--help"}, []string{"ip-route", "ip-arp"}},
		{[]string{"ping", "--help"}, []string{"ping"}},
		{[]string{"help", "ping"}, []string{"ping"}},
		{[]string{"--help"}, []string{"ping", "disk", "ip-route", "ip-arp"}},
		{[]string{"__complete", "p"}, []string{"ping", "disk", "ip-route", "ip-arp"}},
	} {
		_, _, errs := runShint(t, c.args...)
		var got []string
		for _, line := range strings.Split(errs, "\n") {
			if name, ok := strings.CutPrefix(line, "checked "); ok {
				got = append(got, name)
			}
		}
		for _, w := range c.want {
			if !listed(got, w) {
				t.Errorf("%v asked %v, want %s asked", c.args, got, w)
			}
		}
		if len(got) > len(c.want)+1 { // + ss, where it is built
			t.Errorf("%v asked %v, want only %v", c.args, got, c.want)
		}
	}
}

// What this binary offers, on this system, as this user, is what each
// command is known to do here - worked out here independently of the modules'
// own checks. The suite runs as a normal user and, in the release checks, as
// root: each sees its own list.
func TestTheCommandsOfferedHereAreTheOnesThatRunHere(t *testing.T) {
	_, out, _ := runShint(t, "--help")
	cmds := commandsListed(out)
	if listed(cmds, "ss") != ssRunsHere() {
		t.Errorf("ss offered: %v on %s: %v", listed(cmds, "ss"), runtime.GOOS, cmds)
	}
	if want, known := pingRunsHere(); known && listed(cmds, "ping") != want {
		t.Errorf("ping offered: %v; it runs here (euid %d): %v", listed(cmds, "ping"), os.Geteuid(), want)
	}
	_, out, _ = runShint(t, "ip", "--help")
	ipCmds := commandsListed(out)
	switch runtime.GOOS {
	case "solaris", "illumos", "aix":
		if listed(ipCmds, "route") || listed(ipCmds, "arp") {
			t.Errorf("ip offers %v on %s", ipCmds, runtime.GOOS)
		}
	default:
		if !listed(ipCmds, "route") || !listed(ipCmds, "arp") {
			t.Errorf("ip offers only %v", ipCmds)
		}
	}
}

// pingRunsHere is whether a ping can open its socket here, as the docs'
// permissions table says, and whether that is known.
func pingRunsHere() (runs, known bool) {
	switch runtime.GOOS {
	case "darwin", "windows":
		return true, true
	case "linux":
		if os.Geteuid() == 0 {
			return true, true
		}
		b, err := os.ReadFile("/proc/sys/net/ipv4/ping_group_range")
		if err != nil {
			return false, false
		}
		f := strings.Fields(string(b))
		if len(f) != 2 {
			return false, false
		}
		lo, err1 := strconv.Atoi(f[0])
		hi, err2 := strconv.Atoi(f[1])
		groups, err3 := os.Getgroups()
		if err1 != nil || err2 != nil || err3 != nil {
			return false, false
		}
		for _, g := range append(groups, os.Getgid()) {
			if g >= lo && g <= hi {
				return true, true
			}
		}
		return false, true
	case "freebsd", "netbsd", "openbsd", "dragonfly", "solaris", "illumos", "aix":
		return os.Geteuid() == 0, true
	}
	return false, false
}
