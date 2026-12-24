//go:build linux || windows || darwin || dragonfly || freebsd || netbsd || openbsd

package ip

import (
	"errors"
	"fmt"
	"io/fs"
	"runtime"
	"strings"

	"github.com/dmartsapp/go-net/neigh"
	"github.com/dmartsapp/go-net/route"
)

// The routing and neighbour tables come from go-net's route and neigh modules
// (Linux: /proc and netlink; macOS and the BSDs: the routing socket; Windows:
// the IP Helper API), which began as shint's own readers. Here they are put in
// shint's shape, with shint's wording.

// RoutesAvailable says whether ip route works in this build: here it does,
// for any user.
func RoutesAvailable() error { return nil }

// NeighboursAvailable says whether ip arp works in this build: here it does,
// for any user.
func NeighboursAvailable() error { return nil }

// platformRoutes reads the routing table.
func platformRoutes() ([]sysRoute, error) {
	table, err := route.Table()
	if err != nil {
		return nil, withoutPath(err)
	}
	out := make([]sysRoute, 0, len(table))
	for _, r := range table {
		out = append(out, sysRoute{Prefix: r.Prefix, Gateway: r.Gateway, Iface: r.Interface, Metric: r.Metric,
			HasMetric: r.HasMetric, Scoped: r.Scoped, Reject: r.Reject})
	}
	return out, nil
}

// platformNeighbours reads the neighbour table.
func platformNeighbours() ([]sysNeighbour, error) {
	table, err := neigh.Table()
	if err != nil {
		if inner := errors.Unwrap(err); inner != nil {
			err = inner // go-net's own "neigh: reading the neighbour table"
		}
		return nil, fmt.Errorf("could not read the neighbour table: %w", err)
	}
	out := make([]sysNeighbour, 0, len(table))
	for _, n := range table {
		state := n.State.String()
		if runtime.GOOS == "windows" && n.State == neigh.Failed {
			state = "UNREACHABLE" // Windows's own word for it
		}
		out = append(out, sysNeighbour{Addr: n.Addr, MAC: macText(n.MAC), Iface: n.Interface, State: state, Router: n.Router})
	}
	return out, nil
}

// withoutPath drops the file name an error repeats: "could not read
// /proc/net/route: open /proc/net/route: permission denied" says it once.
func withoutPath(err error) error {
	var pe *fs.PathError
	if !errors.As(err, &pe) {
		return err
	}
	if head, ok := strings.CutSuffix(err.Error(), ": "+pe.Error()); ok {
		return fmt.Errorf("%s: %w", head, pe.Err)
	}
	return err
}
