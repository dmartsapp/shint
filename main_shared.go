package main

import (
	"strings"

	"github.com/spf13/cobra"
	"github.com/spf13/pflag"
)

// The shared switches are defined once, on the command above the ones that
// share them - --count, --timeout, --json, ... on the root, --bind, --echo,
// listen's --count on listen - and every command below parses all of them.
// Each command declares which of them it delivers, and only those are its
// (#151's relevance rule): its help and its shell completion show only those,
// and one it does not deliver, set on the command line anyway, still parses,
// and is named on its first line and in its JSON's "params_ignored" where the
// command reports that.

// sharedAnnotation is the cobra annotation a command's declaration is kept in.
const sharedAnnotation = "shint/shared"

// The shared switches a checking command - one that sends something, --count
// times, --delay apart - delivers. --payload is not among them: only ping and
// udp send a payload.
var checkSwitches = []string{"count", "timeout", "delay", "throttle", "json", "ipv4", "ipv6", "verbose"}

// delivers declares the shared switches cmd delivers, by long name. A command
// with no declaration takes its parent's; the root has none, and shows them
// all.
func delivers(cmd *cobra.Command, names ...string) {
	if cmd.Annotations == nil {
		cmd.Annotations = map[string]string{}
	}
	cmd.Annotations[sharedAnnotation] = strings.Join(names, ",")
}

// delivered is the set of shared switches cmd delivers, and false if neither
// it nor any parent declared one.
func delivered(cmd *cobra.Command) (map[string]bool, bool) {
	for c := cmd; c != nil; c = c.Parent() {
		list, ok := c.Annotations[sharedAnnotation]
		if !ok {
			continue
		}
		used := map[string]bool{"help": true}
		for _, name := range strings.Split(list, ",") {
			if name != "" {
				used[name] = true
			}
		}
		return used, true
	}
	return nil, false
}

// commandFor is the command the command line args names, without the
// program name: "help disk" and a completion request name the one after them
// (a request ends with the word being completed, "" after a space).
// nil if it names none (cobra says so when it runs).
func commandFor(args []string) *cobra.Command {
	if len(args) > 0 && (args[0] == cobra.ShellCompRequestCmd || args[0] == cobra.ShellCompNoDescRequestCmd) {
		args = args[1:] // and the last word is the one being completed
		if len(args) > 0 {
			args = args[:len(args)-1]
		}
	}
	cmd, rest, err := rootCmd.Find(args)
	if err != nil {
		return nil
	}
	if cmd.Name() == "help" && cmd.Parent() == rootCmd {
		if target, _, err := rootCmd.Find(rest); err == nil {
			cmd = target
		}
	}
	return cmd
}

// hideUndelivered hides, for this run, the shared switches cmd - the command
// being run - does not deliver, so its help, its usage text and its shell
// completion list only what it can do. Each run is one command, so hiding a
// shared switch - one flag, which every command under it shares - hides it
// for that command alone. A hidden switch still parses.
func hideUndelivered(cmd *cobra.Command) {
	if cmd == nil {
		return
	}
	used, ok := delivered(cmd)
	if !ok {
		return
	}
	cmd.InheritedFlags().VisitAll(func(f *pflag.Flag) {
		f.Hidden = !used[f.Name]
	})
}

// ignoredFlags is the shared switches set on the command line that cmd does
// not deliver: what its first line names as ignored=... and its JSON as
// "params_ignored". Its own switches are its own business. Only a switch set
// on the command line counts - one left at its default never does - and each
// is named in its long form, in the order of their names.
func ignoredFlags(cmd *cobra.Command) []string {
	used, ok := delivered(cmd)
	if !ok {
		return nil
	}
	var ignored []string
	cmd.InheritedFlags().VisitAll(func(f *pflag.Flag) {
		if f.Changed && !used[f.Name] {
			ignored = append(ignored, "--"+f.Name)
		}
	})
	return ignored
}
