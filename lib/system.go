package lib

import "runtime"

// SystemName is how shint names the system it was built for, in a sentence:
// "macOS", "FreeBSD", "illumos". A module that is not available here says so
// with it ("ss is not in the macOS build yet").
func SystemName() string {
	return SystemNameOf(runtime.GOOS)
}

// SystemNameOf is SystemName for another GOOS: what a test, or a line about
// another system, calls it.
func SystemNameOf(goos string) string {
	if name, ok := map[string]string{
		"aix": "AIX", "android": "Android", "darwin": "macOS", "dragonfly": "DragonFly BSD", "freebsd": "FreeBSD",
		"illumos": "illumos", "ios": "iOS", "linux": "Linux", "netbsd": "NetBSD", "openbsd": "OpenBSD",
		"solaris": "Solaris", "windows": "Windows",
	}[goos]; ok {
		return name
	}
	return goos
}
