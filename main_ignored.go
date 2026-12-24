package main

import (
	"github.com/spf13/cobra"
	"github.com/spf13/pflag"
)

// ignoredFlags is the shared switches (#151's relevance rule) set on the
// command line that cmd does not use: what its first line names as
// ignored=... and its JSON as "params_ignored". uses is the shared switches
// cmd does use, by name ("json"); its own switches are its own business. Only
// a switch set on the command line counts - one left at its default never
// does - and each is named in its long form, in the order of their names.
func ignoredFlags(cmd *cobra.Command, uses ...string) []string {
	used := map[string]bool{"help": true}
	for _, name := range uses {
		used[name] = true
	}
	var ignored []string
	cmd.InheritedFlags().VisitAll(func(f *pflag.Flag) {
		if f.Changed && !used[f.Name] {
			ignored = append(ignored, "--"+f.Name)
		}
	})
	return ignored
}
