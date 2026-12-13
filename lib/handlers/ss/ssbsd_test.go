package ss

import (
	"encoding/binary"
	"fmt"
	"net/netip"
	"slices"
	"strings"
	"testing"

	"github.com/dmartsapp/shint/v4/lib"
)

// The tables here are made up, laid out at the offsets ssbsd.go reads -
// which were measured on FreeBSD 14.4, NetBSD 11.1 and OpenBSD 8.0 - so the
// parsing is tested on any machine. Their agreement with the real systems'
// sockstat, fstat and netstat was checked on those machines.

var ne = binary.NativeEndian

func names(uid uint32) string { return map[uint32]string{0: "root", 1001: "alice"}[uid] }

func noZones(t *testing.T) {
	t.Helper()
	saved := zoneName
	zoneName = func(i int) string { return fmt.Sprintf("if%d", i) }
	t.Cleanup(func() { zoneName = saved })
}

// line is a socket as one comparable string.
func line(s lib.SSStats) string {
	out := fmt.Sprintf("%s/%s %s %s", s.Protocol, s.Family, s.State, hostPort(s.LocalAddress, s.LocalPort))
	if s.RemoteAddress != "" {
		out += " -> " + hostPort(s.RemoteAddress, s.RemotePort)
	}
	if s.RecvQ != nil && s.SendQ != nil && (*s.RecvQ != 0 || *s.SendQ != 0) {
		out += fmt.Sprintf(" q=%d/%d", *s.RecvQ, *s.SendQ)
	}
	if s.UID != nil {
		out += fmt.Sprintf(" uid=%d(%s)", *s.UID, s.User)
	}
	for _, p := range s.Processes {
		out += fmt.Sprintf(" %s[%d]fd%d", p.Name, p.PID, *p.FD)
	}
	return out
}

func lines(stats []lib.SSStats) string {
	var out []string
	for _, s := range stats {
		out = append(out, line(s))
	}
	return strings.Join(out, "\n")
}

func addr16(s string) []byte {
	a := netip.MustParseAddr(s).As16()
	return a[:]
}

// v6Scoped is a link-local address with its interface in bytes 2-3, as a
// KAME kernel keeps it.
func v6Scoped(s string, scope uint16) []byte {
	b := addr16(s)
	binary.BigEndian.PutUint16(b[2:], scope)
	return b
}

func putPort(b []byte, p uint16) { binary.BigEndian.PutUint16(b, p) }

func TestBSDState(t *testing.T) {
	unspec := netip.AddrPortFrom(netip.IPv4Unspecified(), 0)
	peer := netip.MustParseAddrPort("10.0.0.1:53")
	for _, c := range []struct {
		protocol string
		state    uint32
		remote   netip.AddrPort
		want     string
	}{
		{"tcp", 1, unspec, "LISTEN"},
		{"tcp", 4, peer, "ESTABLISHED"},
		{"tcp", 10, peer, "TIME-WAIT"},
		{"tcp", 0, unspec, "CLOSE"},
		{"tcp", 11, peer, "UNKNOWN-11"},
		{"udp", 0, unspec, "UNCONN"},
		{"udp", 0, peer, "ESTABLISHED"},
	} {
		if got := bsdState(c.protocol, c.state, c.remote); got != c.want {
			t.Errorf("bsdState(%s, %d, %v) = %s, want %s", c.protocol, c.state, c.remote, got, c.want)
		}
	}
}

func TestBSDAddr(t *testing.T) {
	noZones(t)
	for _, c := range []struct {
		in   []byte
		v6   bool
		want string
	}{
		{[]byte{192, 168, 1, 5}, false, "192.168.1.5"},
		{addr16("::1"), true, "::1"},
		{addr16("::ffff:10.1.2.3"), true, "::ffff:10.1.2.3"},
		{v6Scoped("fe80::1", 3), true, "fe80::1%if3"},
		{v6Scoped("ff02::1", 2), true, "ff02::1%if2"},
		{addr16("fe80::1"), true, "fe80::1"}, // no scope kept
		{addr16("2001:db8:5::1"), true, "2001:db8:5::1"},
	} {
		if got := bsdAddr(c.in, c.v6).String(); got != c.want {
			t.Errorf("bsdAddr(%v) = %s, want %s", c.in, got, c.want)
		}
	}
}

func TestWordPort(t *testing.T) {
	// OpenBSD copies the 16-bit port, in network order, into a 32-bit field.
	var b [4]byte
	b[0], b[1] = 0x1f, 0x90 // 8080, as it lies in memory
	if got := wordPort(ne.Uint32(b[:])); got != 8080 {
		t.Errorf("wordPort = %d, want 8080", got)
	}
}

// ---- FreeBSD ----

type fbPcb struct {
	so            uint64
	uid           uint32
	v6            bool
	local, remote []byte
	lport, rport  uint16
	state         int32
	rcv, snd      uint32
}

func fbHeader() []byte {
	b := make([]byte, fbXinpgenSize)
	ne.PutUint64(b, fbXinpgenSize)
	return b
}

func fbTable(protocol string, pcbs ...fbPcb) []byte {
	b := fbHeader()
	for _, p := range pcbs {
		var r, inp []byte
		if protocol == "tcp" {
			r = make([]byte, fbXtcpcbSize)
			ne.PutUint64(r, fbXtcpcbSize)
			ne.PutUint32(r[fbTState:], uint32(p.state))
			inp = r[fbXtInp : fbXtInp+fbXinpcbSize]
		} else {
			r = make([]byte, fbXinpcbSize)
			inp = r
		}
		ne.PutUint64(inp, fbXinpcbSize)
		ne.PutUint64(inp[fbXsoSo:], p.so)
		ne.PutUint32(inp[fbSoUID:], p.uid)
		ne.PutUint32(inp[fbRcvCC:], p.rcv)
		ne.PutUint32(inp[fbSndCC:], p.snd)
		putPort(inp[fbLport:], p.lport)
		putPort(inp[fbFport:], p.rport)
		if p.v6 {
			inp[fbVflag] = 2
			copy(inp[fbLaddr:], p.local)
			copy(inp[fbFaddr:], p.remote)
		} else {
			inp[fbVflag] = 1
			copy(inp[fbLaddr+12:], p.local)
			copy(inp[fbFaddr+12:], p.remote)
		}
		b = append(b, r...)
	}
	return append(b, fbHeader()...)
}

type fbFile struct {
	pid, fd int
	uid     uint32
	typ     uint16
	data    uint64
}

func fbFiles(files ...fbFile) []byte {
	var b []byte
	for _, f := range files {
		r := make([]byte, fbXfileSize)
		ne.PutUint64(r, fbXfileSize)
		ne.PutUint32(r[fbXfPID:], uint32(f.pid))
		ne.PutUint32(r[fbXfFD:], uint32(f.fd))
		ne.PutUint32(r[fbXfUID:], f.uid)
		ne.PutUint16(r[fbXfType:], f.typ)
		ne.PutUint64(r[fbXfData:], f.data)
		b = append(b, r...)
	}
	return b
}

func TestFreeBSDTables(t *testing.T) {
	noZones(t)
	tcp := fbTable("tcp",
		fbPcb{so: 0xa1, uid: 0, local: []byte{0, 0, 0, 0}, remote: []byte{0, 0, 0, 0}, lport: 22, state: 1},
		fbPcb{so: 0xa2, uid: 1001, v6: true, local: v6Scoped("fe80::1", 2), remote: v6Scoped("fe80::9", 2), lport: 22, rport: 50000, state: 4, snd: 72},
		fbPcb{so: 0, uid: 1001, local: []byte{10, 0, 0, 1}, remote: []byte{10, 0, 0, 2}, lport: 40000, rport: 80, state: 10},
	)
	udp := fbTable("udp", fbPcb{so: 0xb1, uid: 123, local: []byte{127, 0, 0, 1}, remote: []byte{0, 0, 0, 0}, lport: 123})
	var sockets []bsdSocket
	for _, c := range []struct {
		b        []byte
		protocol string
	}{{tcp, "tcp"}, {udp, "udp"}} {
		got, err := parseFreeBSDPcbs(c.b, c.protocol)
		if err != nil {
			t.Fatal(err)
		}
		sockets = append(sockets, got...)
	}
	owners, err := parseFreeBSDFiles(fbFiles(
		fbFile{pid: 858, fd: 6, typ: 2, data: 0xa1},
		fbFile{pid: 1155, fd: 7, typ: 2, data: 0xa2, uid: 1001},
		fbFile{pid: 1153, fd: 7, typ: 2, data: 0xa2},
		fbFile{pid: 819, fd: 20, typ: 2, data: 0xb1, uid: 123},
		fbFile{pid: 858, fd: 3, typ: 1, data: 0xa1}, // a vnode: not a socket
	))
	if err != nil {
		t.Fatal(err)
	}
	for so, list := range owners {
		for i := range list {
			owners[so][i].name = map[int]string{858: "sshd", 1153: "sshd-session", 1155: "sshd-session", 819: "ntpd"}[list[i].pid]
		}
	}
	got := lines(bsdJoin(sockets, owners, names))
	want := strings.Join([]string{
		"tcp/ipv4 LISTEN 0.0.0.0:22 uid=0(root) sshd[858]fd6",
		"tcp/ipv6 ESTABLISHED [fe80::1%if2]:22 -> [fe80::9%if2]:50000 q=0/72 uid=1001(alice) sshd-session[1153]fd7 sshd-session[1155]fd7",
		"tcp/ipv4 TIME-WAIT 10.0.0.1:40000 -> 10.0.0.2:80",
		"udp/ipv4 UNCONN 127.0.0.1:123 uid=123() ntpd[819]fd20",
	}, "\n")
	if got != want {
		t.Errorf("FreeBSD sockets:\n%s\nwant:\n%s", got, want)
	}
}

func TestFreeBSDRefusesAnUnknownLayout(t *testing.T) {
	good := fbTable("tcp", fbPcb{so: 1, lport: 22, local: []byte{0, 0, 0, 0}, remote: []byte{0, 0, 0, 0}, state: 1})
	for name, mangle := range map[string]func([]byte) []byte{
		"header size":       func(b []byte) []byte { ne.PutUint64(b, 72); return b },
		"record size":       func(b []byte) []byte { ne.PutUint64(b[fbXinpgenSize:], fbXtcpcbSize+8); return b },
		"inner xinpcb size": func(b []byte) []byte { ne.PutUint64(b[fbXinpgenSize+fbXtInp:], 408); return b },
		"no trailer":        func(b []byte) []byte { return b[:len(b)-fbXinpgenSize] },
		"cut in a record":   func(b []byte) []byte { return b[:fbXinpgenSize+100] },
		"empty":             func([]byte) []byte { return nil },
	} {
		b := mangle(append([]byte(nil), good...))
		if _, err := parseFreeBSDPcbs(b, "tcp"); err == nil {
			t.Errorf("%s: parsed, want an error", name)
		} else if strings.Contains(name, "size") && !strings.Contains(err.Error(), "has not been checked") {
			t.Errorf("%s: %v, want it to say the layout has not been checked", name, err)
		}
	}
	files := fbFiles(fbFile{pid: 1, fd: 1, typ: 2, data: 1})
	ne.PutUint64(files, 136)
	if _, err := parseFreeBSDFiles(files); err == nil || !strings.Contains(err.Error(), "has not been checked") {
		t.Errorf("kern.file with 136-byte records: %v, want refused", err)
	}
}

func TestFreeBSDProc(t *testing.T) {
	b := make([]byte, fbKinfoProc)
	ne.PutUint32(b, fbKinfoProc)
	copy(b[fbKiComm:], "sshd-session")
	if got, err := parseFreeBSDProc(b); err != nil || got != "sshd-session" {
		t.Errorf("parseFreeBSDProc = %q %v", got, err)
	}
	if got, err := parseFreeBSDProc(nil); err != nil || got != "" {
		t.Errorf("a process that is gone: %q %v, want no name and no error", got, err)
	}
	ne.PutUint32(b, 1096)
	if _, err := parseFreeBSDProc(b); err == nil {
		t.Error("a 1096-byte kinfo_proc parsed, want refused")
	}
}

// ---- NetBSD ----

func nbSockaddr(b []byte, a netip.AddrPort) {
	putPort(b[2:], a.Port())
	if a.Addr().Is4() {
		b[0], b[1] = 16, 2
		a4 := a.Addr().As4()
		copy(b[4:], a4[:])
		return
	}
	b[0], b[1] = 28, 24
	copy(b[8:], addr16(a.Addr().String()))
}

func nbPcb(so uint64, state int32, local, remote string, rcv, snd uint64) []byte {
	r := make([]byte, nbKinfoPcb)
	ne.PutUint64(r[nbPcbSockaddr:], so)
	ne.PutUint32(r[nbPcbTstate:], uint32(state))
	ne.PutUint64(r[nbPcbRcvq:], rcv)
	ne.PutUint64(r[nbPcbSndq:], snd)
	nbSockaddr(r[nbPcbSrc:], netip.MustParseAddrPort(local))
	nbSockaddr(r[nbPcbDst:], netip.MustParseAddrPort(remote))
	return r
}

func nbFile(pid, fd int, uid uint32, typ uint32, data uint64) []byte {
	r := make([]byte, nbKinfoFile)
	ne.PutUint32(r[nbFileType:], typ)
	ne.PutUint32(r[nbFileUID:], uid)
	ne.PutUint64(r[nbFileData:], data)
	ne.PutUint32(r[nbFilePID:], uint32(pid))
	ne.PutUint32(r[nbFileFD:], uint32(fd))
	return r
}

func nbProc(pid int, comm string) []byte {
	r := make([]byte, nbKinfoProc2)
	ne.PutUint32(r[nbProcPID:], uint32(pid))
	copy(r[nbProcComm:], comm)
	return r
}

func TestNetBSDTables(t *testing.T) {
	cat := slices.Concat[[]byte]
	tcp4 := cat(nbPcb(0xc1, 1, "0.0.0.0:22", "0.0.0.0:0", 0, 0), nbPcb(0xc2, 4, "192.168.1.111:22", "192.168.1.92:60280", 0, 44), nbPcb(0xc3, 10, "127.0.0.1:5174", "127.0.0.1:15561", 0, 0))
	udp6 := cat(nbPcb(0xd1, 0, "[::]:546", "[::]:0", 0, 0))
	var sockets []bsdSocket
	for _, c := range []struct {
		b                []byte
		protocol, family string
	}{{tcp4, "tcp", "ipv4"}, {nil, "tcp", "ipv6"}, {nil, "udp", "ipv4"}, {udp6, "udp", "ipv6"}} {
		got, err := parseNetBSDPcbs(c.b, c.protocol, c.family)
		if err != nil {
			t.Fatal(err)
		}
		sockets = append(sockets, got...)
	}
	owners, err := parseNetBSDFiles(cat(nbFile(972, 7, 0, 2, 0xc1), nbFile(2280, 7, 1001, 2, 0xc2), nbFile(1989, 7, 0, 2, 0xc2), nbFile(345, 6, 0, 2, 0xd1), nbFile(345, 1, 0, 1, 0xd1)))
	if err != nil {
		t.Fatal(err)
	}
	procs, err := parseNetBSDProcs(cat(nbProc(972, "sshd"), nbProc(2280, "sshd-session"), nbProc(1989, "sshd-session"), nbProc(345, "dhcpcd")))
	if err != nil {
		t.Fatal(err)
	}
	for so, list := range owners {
		for i, o := range list {
			owners[so][i].name = procs[o.pid]
		}
	}
	got := lines(bsdJoin(sockets, owners, names))
	want := strings.Join([]string{
		"tcp/ipv4 LISTEN 0.0.0.0:22 uid=0(root) sshd[972]fd7",
		"tcp/ipv4 ESTABLISHED 192.168.1.111:22 -> 192.168.1.92:60280 q=0/44 uid=0(root) sshd-session[1989]fd7 sshd-session[2280]fd7",
		"tcp/ipv4 TIME-WAIT 127.0.0.1:5174 -> 127.0.0.1:15561",
		"udp/ipv6 UNCONN [::]:546 uid=0(root) dhcpcd[345]fd6",
	}, "\n")
	if got != want {
		t.Errorf("NetBSD sockets:\n%s\nwant:\n%s", got, want)
	}
	for name, err := range map[string]error{
		"pcblist": func() error { _, err := parseNetBSDPcbs(make([]byte, nbKinfoPcb+8), "tcp", "ipv4"); return err }(),
		"file2":   func() error { _, err := parseNetBSDFiles(make([]byte, nbKinfoFile-1)); return err }(),
		"proc2":   func() error { _, err := parseNetBSDProcs(make([]byte, nbKinfoProc2*2+4)); return err }(),
	} {
		if err == nil {
			t.Errorf("%s: a table that is not whole records parsed, want an error", name)
		}
	}
}

// ---- OpenBSD ----

type obRec struct {
	pcb           uint64
	proto, family uint32
	local, remote netip.AddrPort
	state         uint32
	pid, fd       int
	uid           uint32
	comm          string
	rcv, snd      uint64
	typ           uint32
}

func obTable(recs ...obRec) []byte {
	var b []byte
	for _, x := range recs {
		r := make([]byte, obKinfoFile)
		typ := x.typ
		if typ == 0 {
			typ = 2
		}
		ne.PutUint32(r[obType:], typ)
		ne.PutUint64(r[obSoPCB:], x.pcb)
		ne.PutUint32(r[obSoProto:], x.proto)
		ne.PutUint32(r[obSoFamily:], x.family)
		var lp, fp [4]byte
		putPort(lp[:], x.local.Port())
		putPort(fp[:], x.remote.Port())
		copy(r[obLport:], lp[:])
		copy(r[obFport:], fp[:])
		if x.family == 2 {
			a, f := x.local.Addr().As4(), x.remote.Addr().As4()
			copy(r[obLaddr:], a[:])
			copy(r[obFaddr:], f[:])
		} else {
			a, f := x.local.Addr().As16(), x.remote.Addr().As16()
			copy(r[obLaddr:], a[:])
			copy(r[obFaddr:], f[:])
		}
		ne.PutUint32(r[obTState:], x.state)
		ne.PutUint32(r[obPID:], uint32(x.pid))
		ne.PutUint32(r[obFD:], uint32(x.fd))
		ne.PutUint32(r[obUID:], x.uid)
		copy(r[obComm:], x.comm)
		ne.PutUint64(r[obRcvCC:], x.rcv)
		ne.PutUint64(r[obSndCC:], x.snd)
		b = append(b, r...)
	}
	return b
}

func ap(s string) netip.AddrPort { return netip.MustParseAddrPort(s) }

func TestOpenBSDJoinsItsTwoViews(t *testing.T) {
	const hidden = 1<<64 - 1 // what a normal user is shown for a pointer
	any4, any6 := ap("0.0.0.0:0"), ap("[::]:0")
	ssh := obRec{pcb: hidden, proto: 6, family: 2, local: ap("192.168.1.89:22"), remote: ap("192.168.1.92:50670"), state: 4}
	listen := obRec{pcb: hidden, proto: 6, family: 24, local: ap("[::]:22"), remote: any6, state: 1}
	timeWait := obRec{pcb: hidden, proto: 6, family: 2, local: ap("127.0.0.1:5174"), remote: ap("127.0.0.1:15561"), state: 10}
	unbound := obRec{pcb: hidden, proto: 17, family: 2, local: any4, remote: any4}
	raw := obRec{pcb: hidden, proto: 1, family: 2, local: any4, remote: any4} // ICMP: left out
	byFile := obTable(ssh, listen, timeWait, unbound, unbound, raw)

	withOwner := func(r obRec, pid, fd int, uid uint32, comm string, snd uint64) obRec {
		r.pid, r.fd, r.uid, r.comm, r.snd = pid, fd, uid, comm, snd
		return r
	}
	late := obRec{pcb: hidden, proto: 6, family: 2, local: ap("127.0.0.1:7000"), remote: any4, state: 1}
	byPID := obTable(
		withOwner(ssh, 29501, 7, 0, "sshd-session", 72),
		withOwner(ssh, 26183, 7, 1001, "sshd-session", 72),
		withOwner(listen, 21104, 7, 0, "sshd", 0),
		withOwner(unbound, 71017, 8, 0, "dhcpleased", 0),
		withOwner(unbound, 40260, 4, 77, "dhcpleased", 0),
		withOwner(late, 500, 3, 1001, "nc", 0), // opened between the two reads
		obRec{typ: 1, pid: 1, fd: 0},           // a vnode
	)
	got, err := parseOpenBSD(byFile, byPID, names)
	if err != nil {
		t.Fatal(err)
	}
	want := strings.Join([]string{
		"tcp/ipv4 ESTABLISHED 192.168.1.89:22 -> 192.168.1.92:50670 q=0/72 uid=1001(alice) sshd-session[26183]fd7 sshd-session[29501]fd7",
		"tcp/ipv6 LISTEN [::]:22 uid=0(root) sshd[21104]fd7",
		"tcp/ipv4 TIME-WAIT 127.0.0.1:5174 -> 127.0.0.1:15561",
		"udp/ipv4 UNCONN 0.0.0.0:0 uid=77() dhcpleased[40260]fd4",
		"udp/ipv4 UNCONN 0.0.0.0:0 uid=0(root) dhcpleased[71017]fd8",
		"tcp/ipv4 LISTEN 127.0.0.1:7000 uid=1001(alice) nc[500]fd3",
	}, "\n")
	if lines(got) != want {
		t.Errorf("OpenBSD sockets:\n%s\nwant:\n%s", lines(got), want)
	}
}

func TestOpenBSDJoinsOnTheControlBlockAsRoot(t *testing.T) {
	// Root sees the control blocks: two sockets with the same ends (here two
	// listeners on one port) are told apart by them.
	a := obRec{pcb: 0xffff800001, proto: 6, family: 2, local: ap("0.0.0.0:80"), remote: ap("0.0.0.0:0"), state: 1}
	b := a
	b.pcb = 0xffff800002
	byFile := obTable(a, b)
	a.pid, a.fd, a.comm = 10, 3, "httpd"
	b.pid, b.fd, b.comm = 11, 3, "httpd"
	a2 := a
	a2.pid = 12
	got, err := parseOpenBSD(byFile, obTable(b, a, a2), names)
	if err != nil {
		t.Fatal(err)
	}
	want := "tcp/ipv4 LISTEN 0.0.0.0:80 uid=0(root) httpd[10]fd3 httpd[12]fd3\n" +
		"tcp/ipv4 LISTEN 0.0.0.0:80 uid=0(root) httpd[11]fd3"
	if lines(got) != want {
		t.Errorf("as root:\n%s\nwant:\n%s", lines(got), want)
	}
}

func TestOpenBSDRefusesPartRecords(t *testing.T) {
	if _, err := parseOpenBSD(make([]byte, obKinfoFile+1), nil, names); err == nil {
		t.Error("a by-file table that is not whole records parsed, want an error")
	}
	if _, err := parseOpenBSD(nil, make([]byte, obKinfoFile-8), names); err == nil {
		t.Error("a by-process table that is not whole records parsed, want an error")
	}
}

// TestOffsetsAreTheMeasuredOnes pins every offset to what offsetof() gave
// against each system's headers on a running kernel (FreeBSD 14.4, NetBSD
// 11.1, OpenBSD 8.0, amd64). The tables above are built from the same
// constants, so they cannot catch an offset changed by mistake; this can. A
// change here means a new kernel layout: measure it on that kernel first.
func TestOffsetsAreTheMeasuredOnes(t *testing.T) {
	for name, c := range map[string][2]int{
		"FreeBSD xinpgen":          {fbXinpgenSize, 64},
		"FreeBSD xtcpcb":           {fbXtcpcbSize, 744},
		"FreeBSD xinpcb":           {fbXinpcbSize, 400},
		"FreeBSD xfile":            {fbXfileSize, 128},
		"FreeBSD kinfo_proc":       {fbKinfoProc, 1088},
		"FreeBSD xt_inp":           {fbXtInp, 8},
		"FreeBSD t_state":          {fbTState, 568},
		"FreeBSD xi_socket.xso_so": {fbXsoSo, 8 + 8},
		"FreeBSD xi_socket.so_uid": {fbSoUID, 8 + 120},
		"FreeBSD so_rcv.sb_cc":     {fbRcvCC, 8 + 168},
		"FreeBSD so_snd.sb_cc":     {fbSndCC, 8 + 204},
		"FreeBSD ie_fport":         {fbFport, 252},
		"FreeBSD ie_lport":         {fbLport, 254},
		"FreeBSD ie_dependfaddr":   {fbFaddr, 256},
		"FreeBSD ie_dependladdr":   {fbLaddr, 272},
		"FreeBSD inp_vflag":        {fbVflag, 392},
		"FreeBSD xf_pid":           {fbXfPID, 8},
		"FreeBSD xf_uid":           {fbXfUID, 12},
		"FreeBSD xf_fd":            {fbXfFD, 16},
		"FreeBSD xf_type":          {fbXfType, 32},
		"FreeBSD xf_data":          {fbXfData, 56},
		"FreeBSD ki_pid":           {fbKiPID, 72},
		"FreeBSD ki_comm":          {fbKiComm, 447},
		"NetBSD kinfo_pcb":         {nbKinfoPcb, 640},
		"NetBSD kinfo_file":        {nbKinfoFile, 120},
		"NetBSD kinfo_proc2":       {nbKinfoProc2, 680},
		"NetBSD ki_sockaddr":       {nbPcbSockaddr, 16},
		"NetBSD ki_tstate":         {nbPcbTstate, 48},
		"NetBSD ki_rcvq":           {nbPcbRcvq, 56},
		"NetBSD ki_sndq":           {nbPcbSndq, 64},
		"NetBSD ki_s":              {nbPcbSrc, 72},
		"NetBSD ki_d":              {nbPcbDst, 336},
		"NetBSD ki_ftype":          {nbFileType, 16},
		"NetBSD ki_fuid":           {nbFileUID, 40},
		"NetBSD ki_fdata":          {nbFileData, 64},
		"NetBSD ki_pid":            {nbFilePID, 104},
		"NetBSD ki_fd":             {nbFileFD, 108},
		"NetBSD p_pid":             {nbProcPID, 116},
		"NetBSD p_comm":            {nbProcComm, 368},
		"OpenBSD kinfo_file":       {obKinfoFile, 632},
		"OpenBSD f_type":           {obType, 16},
		"OpenBSD so_pcb":           {obSoPCB, 280},
		"OpenBSD so_protocol":      {obSoProto, 288},
		"OpenBSD so_family":        {obSoFamily, 292},
		"OpenBSD inp_lport":        {obLport, 304},
		"OpenBSD inp_laddru":       {obLaddr, 308},
		"OpenBSD inp_fport":        {obFport, 324},
		"OpenBSD inp_faddru":       {obFaddr, 328},
		"OpenBSD p_pid":            {obPID, 376},
		"OpenBSD fd_fd":            {obFD, 380},
		"OpenBSD p_uid":            {obUID, 388},
		"OpenBSD p_comm":           {obComm, 400},
		"OpenBSD so_rcv_cc":        {obRcvCC, 448},
		"OpenBSD so_snd_cc":        {obSndCC, 456},
		"OpenBSD t_state":          {obTState, 596},
	} {
		if c[0] != c[1] {
			t.Errorf("%s is at %d here, but was measured at %d", name, c[0], c[1])
		}
	}
}
