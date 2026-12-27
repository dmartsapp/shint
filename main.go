// Command shint - "Simple Host INspection Toolkit" - bundles the everyday
// network checks into one static binary. The command line is the cmd package;
// this file holds only the version and hands it over.
package main

import (
	"os"

	"github.com/dmartsapp/shint/v4/cmd"
)

var (
	// Version is what `shint --version` prints. The default is the release
	// this source describes (make release stamps it); the Makefile,
	// the release workflow (tag/commit/time) and the Dockerfile each override
	// it at link time with -ldflags "-X main.Version=...", so every kind of
	// build reports something traceable. See docs/src/tech-release.md.
	Version string = "4.6.0"
)

func main() {
	os.Exit(cmd.Execute(Version))
}
