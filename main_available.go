package main

import (
	"strings"

	"github.com/spf13/cobra"
)

// A command is offered only when it can run here, as this user (#151): this
// build, on this system, run with these privileges. The module decides - its
// Available function - and shint only asks it: ss and ip route know from the
// system they were built for, ping by trying to open an ICMP socket. So the
// same binary run with sudo may list ping where a normal user's run does not.
//
// A command that is not available is left out of the help, the command list
// and shell completion. Typed anyway - from the docs, a script, another
// machine's habits - it answers in one line with the reason, exit status 2,
// and does nothing: something was asked that cannot be done here.

// availability is the commands whose module may say no, with its check.
var availability []struct {
	cmd   *cobra.Command
	check func() error
}

// availableWhen registers check as the module's answer for cmd.
func availableWhen(cmd *cobra.Command, check func() error) {
	availability = append(availability, struct {
		cmd   *cobra.Command
		check func() error
	}{cmd, check})
}

// offerOnlyWhatRuns asks each module whose answer matters to this run - the
// command run, or one at or below target, whose help or completion lists or
// describes it - and takes out those that say no. A check is asked only then:
// ping's opens a socket.
func offerOnlyWhatRuns(target *cobra.Command) {
	if target == nil {
		return
	}
	for _, a := range availability {
		if !within(a.cmd, target) {
			continue
		}
		if err := a.check(); err != nil {
			refuse(a.cmd, err.Error())
		}
	}
	describeWhatIsOffered()
}

// within is whether cmd is target or below it.
func within(cmd, target *cobra.Command) bool {
	for c := cmd; c != nil; c = c.Parent() {
		if c == target {
			return true
		}
	}
	return false
}

// refuse takes cmd out of what shint offers; typed anyway, it says why.
func refuse(cmd *cobra.Command, why string) {
	cmd.Hidden = true
	cmd.DisableFlagParsing = true // --help too is a use of it
	cmd.Args = cobra.ArbitraryArgs
	cmd.Run = func(*cobra.Command, []string) {
		usage(rootCmd.Name() + ": " + why)
	}
}

// describeWhatIsOffered words the root's and ip's descriptions from the
// commands still offered, so neither names one that is not.
func describeWhatIsOffered() {
	byName := map[string]*cobra.Command{}
	for _, c := range rootCmd.Commands() {
		byName[c.Name()] = c
	}
	offered := func(c *cobra.Command) bool { return c != nil && !c.Hidden }
	var names []string
	for _, name := range []string{"telnet", "ping", "nmap", "udp", "web", "tls", "ntp", "wol", "rdns", "dns", "cidr", "ip", "ss", "disk", "speed", "listen"} {
		if offered(byName[name]) {
			if display, ok := map[string]string{"web": "web client", "listen": "listener"}[name]; ok {
				name = display
			}
			names = append(names, name)
		}
	}
	rootCmd.Long = "A simple network utility tool that provides " + strings.Join(names[:len(names)-1], ", ") + " and " + names[len(names)-1] + " functionalities."

	var more []string
	if offered(ipRouteCmd) {
		more = append(more, "ip route")
	}
	if offered(ipArpCmd) {
		more = append(more, "ip arp")
	}
	switch len(more) {
	case 0:
		ipCmd.Short = "List this machine's interfaces and addresses"
	case 1:
		ipCmd.Short = "List this machine's interfaces and addresses - and with " + more[0] + ", its " + map[string]string{"ip route": "routes", "ip arp": "neighbours"}[more[0]]
	}
}
