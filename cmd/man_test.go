package cmd

import (
	"os"
	"os/exec"
	"regexp"
	"sort"
	"strings"
	"testing"
)

// man/shint.1, the manual page every package installs, has every command and
// every option the binary has, and no other: the commands and their flags come
// from --help itself, so a new command or flag fails this test until the page
// has it, and a removed one fails it until the page drops it. The prose is
// written by hand; this keeps it from drifting from the binary, as the README
// once did.
func TestTheManPageHasEveryCommandAndFlag(t *testing.T) {
	t.Setenv("SHINT_TEST_OFFER_ALL", "1") // the page has every command, offered here or not
	b, err := os.ReadFile("../man/shint.1")
	if err != nil {
		t.Fatal(err)
	}
	page := string(b)

	flagRe := regexp.MustCompile(`(?m)^\s+(?:-(\w), )?--([a-z0-9-]+)`)
	commandRe := regexp.MustCompile(`(?m)^  ([a-z0-9-]+)\s`)
	section := func(help, heading string) string {
		i := strings.Index(help, "\n"+heading+"\n")
		if i < 0 {
			return ""
		}
		rest := help[i+len(heading)+2:]
		if j := strings.Index(rest, "\n\n"); j >= 0 {
			rest = rest[:j]
		}
		return rest
	}
	help := func(args ...string) string {
		_, stdout, stderr := runShint(t, append(args, "--help")...)
		return stdout + stderr
	}

	known := map[string]bool{}
	checkFlags := func(where, h string) {
		for _, m := range flagRe.FindAllStringSubmatch(section(h, "Flags:"), -1) {
			short, long := m[1], m[2]
			known[long] = true
			if long == "help" && where != "shint" {
				continue
			}
			if !regexp.MustCompile(`Fl -` + regexp.QuoteMeta(long) + `\b`).MatchString(page) {
				t.Errorf("%s --%s is not in man/shint.1 (as Fl -%s)", where, long, long)
				continue
			}
			if short != "" && !strings.Contains(page, "Fl "+short+" , Fl -"+long) {
				t.Errorf("%s -%s, --%s: man/shint.1 does not give them together (Fl %s , Fl -%s)", where, short, long, short, long)
			}
		}
	}

	root := help()
	checkFlags("shint", root)
	var walk func(args ...string)
	walk = func(args ...string) {
		h := help(args...)
		name := strings.Join(args, " ")
		if !strings.Contains(page, ".It Nm Cm "+name) && !strings.Contains(page, ".It Nm Cm "+name+" ") {
			t.Errorf("shint %s has no entry in man/shint.1 (.It Nm Cm %s)", name, name)
		}
		checkFlags("shint "+name, h)
		for _, m := range commandRe.FindAllStringSubmatch(section(h, "Available Commands:"), -1) {
			walk(append(args, m[1])...)
		}
	}
	commands := 0
	for _, m := range commandRe.FindAllStringSubmatch(section(root, "Available Commands:"), -1) {
		if m[1] == "help" {
			continue
		}
		if m[1] == "completion" { // one entry for all its shells
			if !strings.Contains(page, ".It Nm Cm completion") {
				t.Error("shint completion has no entry in man/shint.1")
			}
			continue
		}
		commands++
		walk(m[1])
	}
	if commands < 16 {
		t.Fatalf("found %d commands in --help; the parsing is broken", commands)
	}

	// and the page names no option the binary does not have
	var unknown []string
	for _, m := range regexp.MustCompile(`Fl -([a-z0-9-]+)`).FindAllStringSubmatch(page, -1) {
		if !known[m[1]] {
			unknown = append(unknown, "--"+m[1])
		}
	}
	if len(unknown) > 0 {
		sort.Strings(unknown)
		t.Errorf("man/shint.1 names options shint does not have: %s", strings.Join(unknown, " "))
	}
}

// The page is valid mdoc: mandoc, which the BSDs and macOS read manual pages
// with, finds nothing wrong in it. Skipped where mandoc is not installed.
func TestTheManPageIsCleanMdoc(t *testing.T) {
	mandoc, err := exec.LookPath("mandoc")
	if err != nil {
		t.Skip("mandoc is not installed")
	}
	out, err := exec.Command(mandoc, "-Tlint", "-W", "warning", "../man/shint.1").CombinedOutput()
	if err != nil {
		t.Errorf("mandoc -Tlint -W warning man/shint.1:\n%s", out)
	}
}
