package listen

import (
	"fmt"
	"io"
	"net"
	"os"
	"strconv"
	"strings"

	"github.com/dmartsapp/shint/v4/lib"
)

// A listener binds every interface by default - checking that a port is
// reachable from another machine is what listen is for - and it has no
// authentication. So when it is reachable from the network it says so as it
// starts (#102), and how to keep it to this machine.

// reachableFromNetwork is whether a listener bound to bind accepts
// connections from other machines: every address but loopback - an
// unspecified one (0.0.0.0, ::, or none: every interface) and any specific
// address of the machine's. A name other than localhost is taken to be one.
func reachableFromNetwork(bind string) bool {
	b := strings.Trim(strings.TrimSpace(bind), "[]")
	if b == "" {
		return true
	}
	if strings.EqualFold(b, "localhost") {
		return false
	}
	ip := net.ParseIP(b)
	return ip == nil || !ip.IsLoopback()
}

// exposureNotice prints, in text mode, the line that says a listener can be
// reached from other machines.
func exposureNotice(module, bind, addr string) {
	if !reachableFromNetwork(bind) {
		return
	}
	fmt.Println(lib.LogWithLevel(module, lib.LevelWarn, "reachable from other machines "+lib.Fields("address", addr,
		"note", "no authentication: anyone who can reach this port can use it; --bind 127.0.0.1 keeps it to this machine")))
}

// v4.8.0 is the last release with listen tcp: from v5.0.0, `listen tcp <port>`
// runs listen http on the port (#48). Until then it says so as it starts - on
// stderr, in text and JSON mode alike, so that stdout, the lines and the JSON
// a script reads, stays exactly as it was.

// tcpEndsPage is where the change is explained.
const tcpEndsPage = "https://shint.dmarts.app/docs/listen.html#listen-tcp-after-v4-8-0"

// noticeOut is where tcpEndsNotice writes: stderr, or a buffer in a test.
var noticeOut io.Writer = os.Stderr

// tcpEndsNotice prints the line that says listen tcp ends after v4.8.0, and
// what to run instead.
func tcpEndsNotice(port int) {
	_, _ = fmt.Fprintln(noticeOut, lib.LogWithLevel(listenTCPModule, lib.LevelWarn, "v4.8.0 is the last release with listen tcp "+lib.Fields(
		"use", "shint listen http "+strconv.Itoa(port),
		"note", "from v5.0.0 listen tcp runs listen http on its port",
		"see", tcpEndsPage)))
}
