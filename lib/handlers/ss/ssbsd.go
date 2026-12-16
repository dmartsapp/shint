package ss

import (
	"encoding/binary"
	"fmt"
	"net"
	"net/netip"
	"slices"
	"strconv"
	"strings"

	"github.com/dmartsapp/shint/v4/lib"
)

// This file reads the socket tables of FreeBSD, NetBSD and OpenBSD (#105):
// binary kernel structures from sysctl. It has no build tag, so its tests
// run everywhere against made-up tables; ss_freebsd.go, ss_netbsd.go and
// ss_openbsd.go read the real ones.
//
// Every offset here was measured with offsetof() against the system's own
// headers on a running kernel - FreeBSD 14.4, NetBSD 11.1 and OpenBSD 8.0, all
// amd64 (arm64 lays the same fixed-width fields out the same way). FreeBSD
// stamps each record with its size, and a size other than the one measured is
// refused, never guessed at. NetBSD and OpenBSD write their tables in the
// record size the caller asks for, which those systems keep stable: a newer
// kernel adds fields at the end, and shint asks for the size it knows.

// bsdTCPStates are the TCP states of netinet/tcp_fsm.h, the same numbers on
// all three systems, named as ss names them on Linux.
var bsdTCPStates = map[uint32]string{
	0: "CLOSE", 1: "LISTEN", 2: "SYN-SENT", 3: "SYN-RECV", 4: "ESTABLISHED", 5: "CLOSE-WAIT",
	6: "FIN-WAIT-1", 7: "CLOSING", 8: "LAST-ACK", 9: "FIN-WAIT-2", 10: "TIME-WAIT",
}

// bsdState is a TCP state's name; a UDP socket is ESTABLISHED when it has a
// peer and UNCONN when not, as Linux reports them.
func bsdState(protocol string, tcpState uint32, remote netip.AddrPort) string {
	if protocol == "udp" {
		if remote.Addr().IsUnspecified() && remote.Port() == 0 {
			return "UNCONN"
		}
		return "ESTABLISHED"
	}
	if s, ok := bsdTCPStates[tcpState]; ok {
		return s
	}
	return fmt.Sprintf("UNKNOWN-%d", tcpState)
}

// bsdSocket is one socket from a BSD table, with what it takes to find the
// processes holding it: the kernel address of the socket (0 when the table
// does not give it) and its owner's user ID.
type bsdSocket struct {
	stat   lib.SSStats
	so     uint64
	uid    uint32
	hasUID bool
}

// bsdOwner is a descriptor some process holds on a socket.
type bsdOwner struct {
	pid, fd int
	uid     uint32
	name    string
}

// bsdStat is the record of one socket.
func bsdStat(protocol, family string, tcpState uint32, local, remote netip.AddrPort, recvQ, sendQ uint64) lib.SSStats {
	s := lib.SSStats{Protocol: protocol, Family: family, State: bsdState(protocol, tcpState, remote),
		LocalAddress: local.Addr().String(), LocalPort: int(local.Port())}
	rq, sq := clampQueue(recvQ), clampQueue(sendQ)
	s.RecvQ, s.SendQ = &rq, &sq
	setRemote(&s, remote)
	return s
}

func clampQueue(n uint64) uint32 {
	if n > 1<<32-1 {
		return 1<<32 - 1
	}
	return uint32(n)
}

// bsdAddr is an address from a table: IPv4's four bytes or IPv6's sixteen,
// an IPv4-mapped IPv6 address kept as it is (ss on Linux shows it so too). A
// link-local IPv6 address carries its interface in bytes 2-3 inside the
// kernel (the KAME convention); that is moved out into the zone, as netstat
// does.
func bsdAddr(b []byte, v6 bool) netip.Addr {
	if !v6 {
		return netip.AddrFrom4([4]byte(b[:4]))
	}
	a16 := [16]byte(b[:16])
	if a16[0] == 0xfe && a16[1]&0xc0 == 0x80 || a16[0] == 0xff && a16[1]&0x0f == 0x02 {
		if scope := binary.BigEndian.Uint16(a16[2:4]); scope != 0 {
			a16[2], a16[3] = 0, 0
			return netip.AddrFrom16(a16).WithZone(zoneName(int(scope)))
		}
	}
	return netip.AddrFrom16(a16)
}

// zoneName is an interface's name from its index, or the number when the
// interface is gone. It is a variable so tests do not depend on the machine.
var zoneName = func(index int) string {
	if ifi, err := net.InterfaceByIndex(index); err == nil {
		return ifi.Name
	}
	return strconv.Itoa(index)
}

// bsdJoin puts to each socket the processes holding it, joined on the
// socket's kernel address, and the user it belongs to. names is the user
// name of a user ID. A socket with no process found is one no process holds
// (TIME-WAIT) or one held by a process the table did not list.
func bsdJoin(sockets []bsdSocket, owners map[uint64][]bsdOwner, names func(uint32) string) []lib.SSStats {
	users := map[uint32]string{}
	user := func(uid uint32) string {
		name, seen := users[uid]
		if !seen {
			name = names(uid)
			users[uid] = name
		}
		return name
	}
	out := make([]lib.SSStats, 0, len(sockets))
	for _, s := range sockets {
		procs := owners[s.so]
		if s.so == 0 {
			procs = nil
		}
		if !s.hasUID && len(procs) > 0 {
			s.uid, s.hasUID = procs[0].uid, true
		}
		if s.hasUID {
			uid := s.uid
			s.stat.UID = &uid
			s.stat.User = user(uid)
		}
		for _, p := range procs {
			fd := p.fd
			s.stat.Processes = append(s.stat.Processes, lib.SSProcess{PID: p.pid, Name: p.name, FD: &fd})
		}
		out = append(out, s.stat)
	}
	return out
}

// sortOwners lists a socket's processes by PID, then descriptor.
func sortOwners(owners map[uint64][]bsdOwner) {
	for _, list := range owners {
		slices.SortFunc(list, func(a, b bsdOwner) int {
			if a.pid != b.pid {
				return a.pid - b.pid
			}
			return a.fd - b.fd
		})
	}
}

// cString is a NUL-terminated name from a fixed-size field.
func cString(b []byte) string {
	if i := slices.Index(b, 0); i >= 0 {
		b = b[:i]
	}
	return string(b)
}

// layoutError is a table whose records are not the size this shint was
// built for: a kernel whose layout has not been checked.
func layoutError(goos, table string, got, want uint64) error {
	return fmt.Errorf("the %s %s table has records of %d bytes, not the %d this shint knows: this kernel's layout has not been checked, so ss refuses to guess at it", goos, table, got, want)
}

// ---- FreeBSD ----

// FreeBSD's records, sizes and offsets (amd64 and arm64, FreeBSD 14).
const (
	fbXinpgenSize = 64  // struct xinpgen: the table's header and trailer
	fbXtcpcbSize  = 744 // struct xtcpcb: one TCP socket
	fbXinpcbSize  = 400 // struct xinpcb: one UDP socket, and the start of each xtcpcb's
	fbXfileSize   = 128 // struct xfile, kern.file
	fbKinfoProc   = 1088

	fbXtInp   = 8   // xtcpcb.xt_inp
	fbTState  = 568 // xtcpcb.t_state
	fbXsoSo   = 16  // xinpcb.xi_socket.xso_so: the socket's kernel address
	fbSoUID   = 128 // xinpcb.xi_socket.so_uid
	fbRcvCC   = 176 // xinpcb.xi_socket.so_rcv.sb_cc
	fbSndCC   = 212 // xinpcb.xi_socket.so_snd.sb_cc
	fbFport   = 252 // xinpcb.inp_inc.inc_ie.ie_fport, network order
	fbLport   = 254 // ... ie_lport
	fbFaddr   = 256 // ... ie_dependfaddr: IPv6, or IPv4 in its last four bytes
	fbLaddr   = 272 // ... ie_dependladdr
	fbVflag   = 392 // xinpcb.inp_vflag: INP_IPV4 1, INP_IPV6 2
	fbXfPID   = 8   // xfile.xf_pid
	fbXfUID   = 12  // xfile.xf_uid
	fbXfFD    = 16  // xfile.xf_fd
	fbXfType  = 32  // xfile.xf_type (short): DTYPE_SOCKET 2
	fbXfData  = 56  // xfile.xf_data: the socket's kernel address
	fbKiPID   = 72  // kinfo_proc.ki_pid
	fbKiComm  = 447 // kinfo_proc.ki_comm, 20 bytes
	fbCommLen = 20
)

// parseFreeBSDPcbs reads net.inet.tcp.pcblist or net.inet.udp.pcblist: an
// xinpgen, a record per socket, and an xinpgen again at the end.
func parseFreeBSDPcbs(b []byte, protocol string) ([]bsdSocket, error) {
	ne := binary.NativeEndian
	table := "net.inet." + protocol + ".pcblist"
	want := uint64(fbXinpcbSize)
	if protocol == "tcp" {
		want = fbXtcpcbSize
	}
	if len(b) < 8 {
		return nil, fmt.Errorf("the FreeBSD %s table is %d bytes, too short for its header", table, len(b))
	}
	if n := ne.Uint64(b); n != fbXinpgenSize {
		return nil, layoutError("FreeBSD", table, n, fbXinpgenSize)
	}
	var out []bsdSocket
	for at := uint64(fbXinpgenSize); ; {
		if at+8 > uint64(len(b)) {
			return nil, fmt.Errorf("the FreeBSD %s table ends without its trailer", table)
		}
		n := ne.Uint64(b[at:])
		if n == fbXinpgenSize {
			return out, nil // the trailer
		}
		if n != want {
			return nil, layoutError("FreeBSD", table, n, want)
		}
		if at+n > uint64(len(b)) {
			return nil, fmt.Errorf("the FreeBSD %s table ends inside a record", table)
		}
		r := b[at : at+n]
		inp := r
		var tstate uint32
		if protocol == "tcp" {
			inp = r[fbXtInp : fbXtInp+fbXinpcbSize]
			tstate = ne.Uint32(r[fbTState:]) // t_state, a C int: its bits as they are
		}
		if l := ne.Uint64(inp); l != fbXinpcbSize {
			return nil, layoutError("FreeBSD", table+" (xinpcb)", l, fbXinpcbSize)
		}
		v6 := inp[fbVflag]&2 != 0
		family, local, remote := "ipv4", inp[fbLaddr+12:], inp[fbFaddr+12:]
		if v6 {
			family, local, remote = "ipv6", inp[fbLaddr:], inp[fbFaddr:]
		}
		s := bsdSocket{so: ne.Uint64(inp[fbXsoSo:])}
		s.stat = bsdStat(protocol, family, tstate,
			netip.AddrPortFrom(bsdAddr(local, v6), binary.BigEndian.Uint16(inp[fbLport:])),
			netip.AddrPortFrom(bsdAddr(remote, v6), binary.BigEndian.Uint16(inp[fbFport:])),
			uint64(ne.Uint32(inp[fbRcvCC:])), uint64(ne.Uint32(inp[fbSndCC:])))
		if s.so != 0 { // a socket in TIME-WAIT has none, and no owner
			s.uid, s.hasUID = ne.Uint32(inp[fbSoUID:]), true
		}
		out = append(out, s)
		at += n
	}
}

// parseFreeBSDFiles reads kern.file: the descriptors of every process this
// user may see, keeping the sockets.
func parseFreeBSDFiles(b []byte) (map[uint64][]bsdOwner, error) {
	ne := binary.NativeEndian
	owners := map[uint64][]bsdOwner{}
	for at := 0; at < len(b); at += fbXfileSize {
		if at+8 > len(b) {
			return nil, fmt.Errorf("the FreeBSD kern.file table ends inside a record")
		}
		if n := ne.Uint64(b[at:]); n != fbXfileSize {
			return nil, layoutError("FreeBSD", "kern.file", n, fbXfileSize)
		}
		if at+fbXfileSize > len(b) {
			return nil, fmt.Errorf("the FreeBSD kern.file table ends inside a record")
		}
		r := b[at : at+fbXfileSize]
		if int16(ne.Uint16(r[fbXfType:])) != 2 { //nolint:gosec // G115: f_type, a C short; 2 is DTYPE_SOCKET
			continue
		}
		so := ne.Uint64(r[fbXfData:])
		owners[so] = append(owners[so], bsdOwner{pid: int(int32(ne.Uint32(r[fbXfPID:]))), fd: int(int32(ne.Uint32(r[fbXfFD:]))), uid: ne.Uint32(r[fbXfUID:])}) //nolint:gosec // G115: C ints, read back as ones
	}
	sortOwners(owners)
	return owners, nil
}

// parseFreeBSDProc is a process's command name from kern.proc.pid.<pid>.
func parseFreeBSDProc(b []byte) (string, error) {
	if len(b) < 4 {
		return "", nil // the process is gone
	}
	if n := binary.NativeEndian.Uint32(b); n != fbKinfoProc || len(b) < fbKinfoProc {
		return "", layoutError("FreeBSD", "kern.proc", uint64(n), fbKinfoProc)
	}
	return cString(b[fbKiComm : fbKiComm+fbCommLen]), nil
}

// ---- NetBSD ----

// NetBSD's records, sizes and offsets (NetBSD 11). The tables are asked for
// in these sizes.
const (
	nbKinfoPcb   = 640 // struct kinfo_pcb, net.inet.tcp.pcblist and friends
	nbKinfoFile  = 120 // struct kinfo_file, kern.file2
	nbKinfoProc2 = 680 // struct kinfo_proc2, kern.proc2

	nbPcbSockaddr = 16  // kinfo_pcb.ki_sockaddr: the socket's kernel address
	nbPcbTstate   = 48  // kinfo_pcb.ki_tstate
	nbPcbRcvq     = 56  // kinfo_pcb.ki_rcvq
	nbPcbSndq     = 64  // kinfo_pcb.ki_sndq
	nbPcbSrc      = 72  // kinfo_pcb.ki_s: a sockaddr_in or sockaddr_in6
	nbPcbDst      = 336 // kinfo_pcb.ki_d
	nbFileType    = 16  // kinfo_file.ki_ftype: DTYPE_SOCKET 2
	nbFileUID     = 40  // kinfo_file.ki_fuid
	nbFileData    = 64  // kinfo_file.ki_fdata: the socket's kernel address
	nbFilePID     = 104 // kinfo_file.ki_pid
	nbFileFD      = 108 // kinfo_file.ki_fd
	nbProcPID     = 116 // kinfo_proc2.p_pid
	nbProcComm    = 368 // kinfo_proc2.p_comm, 24 bytes
	nbCommLen     = 24
)

// sockaddrPort is a sockaddr_in or sockaddr_in6 (len, family, port in
// network order, then the address: at 4 for IPv4, at 8 for IPv6).
func sockaddrPort(b []byte, v6 bool) netip.AddrPort {
	port := binary.BigEndian.Uint16(b[2:])
	if v6 {
		return netip.AddrPortFrom(bsdAddr(b[8:], true), port)
	}
	return netip.AddrPortFrom(bsdAddr(b[4:], false), port)
}

// parseNetBSDPcbs reads one of net.inet.tcp.pcblist, net.inet6.tcp6.pcblist,
// net.inet.udp.pcblist and net.inet6.udp6.pcblist.
func parseNetBSDPcbs(b []byte, protocol, family string) ([]bsdSocket, error) {
	if len(b)%nbKinfoPcb != 0 {
		return nil, fmt.Errorf("the NetBSD %s %s table is %d bytes, not a whole number of %d-byte records", family, protocol, len(b), nbKinfoPcb)
	}
	ne := binary.NativeEndian
	v6 := family == "ipv6"
	var out []bsdSocket
	for at := 0; at < len(b); at += nbKinfoPcb {
		r := b[at : at+nbKinfoPcb]
		s := bsdSocket{so: ne.Uint64(r[nbPcbSockaddr:])}
		s.stat = bsdStat(protocol, family, ne.Uint32(r[nbPcbTstate:]), // ki_tstate, a C int: its bits as they are
			sockaddrPort(r[nbPcbSrc:], v6), sockaddrPort(r[nbPcbDst:], v6),
			ne.Uint64(r[nbPcbRcvq:]), ne.Uint64(r[nbPcbSndq:]))
		out = append(out, s)
	}
	return out, nil
}

// parseNetBSDFiles reads kern.file2 by process: every descriptor, keeping
// the sockets.
func parseNetBSDFiles(b []byte) (map[uint64][]bsdOwner, error) {
	if len(b)%nbKinfoFile != 0 {
		return nil, fmt.Errorf("the NetBSD kern.file2 table is %d bytes, not a whole number of %d-byte records", len(b), nbKinfoFile)
	}
	ne := binary.NativeEndian
	owners := map[uint64][]bsdOwner{}
	for at := 0; at < len(b); at += nbKinfoFile {
		r := b[at : at+nbKinfoFile]
		if ne.Uint32(r[nbFileType:]) != 2 { // DTYPE_SOCKET
			continue
		}
		so := ne.Uint64(r[nbFileData:])
		owners[so] = append(owners[so], bsdOwner{pid: int(int32(ne.Uint32(r[nbFilePID:]))), fd: int(int32(ne.Uint32(r[nbFileFD:]))), uid: ne.Uint32(r[nbFileUID:])}) //nolint:gosec // G115: C ints, read back as ones
	}
	sortOwners(owners)
	return owners, nil
}

// parseNetBSDProcs reads kern.proc2: the command name of every process.
func parseNetBSDProcs(b []byte) (map[int]string, error) {
	if len(b)%nbKinfoProc2 != 0 {
		return nil, fmt.Errorf("the NetBSD kern.proc2 table is %d bytes, not a whole number of %d-byte records", len(b), nbKinfoProc2)
	}
	ne := binary.NativeEndian
	names := map[int]string{}
	for at := 0; at < len(b); at += nbKinfoProc2 {
		r := b[at : at+nbKinfoProc2]
		names[int(int32(ne.Uint32(r[nbProcPID:])))] = cString(r[nbProcComm : nbProcComm+nbCommLen]) //nolint:gosec // G115: C ints, read back as ones
	}
	return names, nil
}

// ---- OpenBSD ----

// OpenBSD's struct kinfo_file (OpenBSD 8.0): each socket's addresses, TCP
// state, queues and the process holding it. It is asked for in this size.
const (
	obKinfoFile = 632

	obType      = 16  // f_type: DTYPE_SOCKET 2
	obSoPCB     = 280 // so_pcb: the control block's address; -1 unless root
	obSoProto   = 288 // so_protocol: IPPROTO_TCP 6, IPPROTO_UDP 17
	obSoFamily  = 292 // so_family: AF_INET 2, AF_INET6 24
	obLport     = 304 // inp_lport, network order
	obLaddr     = 308 // inp_laddru[4]
	obFport     = 324 // inp_fport
	obFaddr     = 328 // inp_faddru[4]
	obPID       = 376 // p_pid
	obFD        = 380 // fd_fd
	obUID       = 388 // p_uid
	obComm      = 400 // p_comm, 24 bytes
	obCommLen   = 24
	obRcvCC     = 448 // so_rcv_cc
	obSndCC     = 456 // so_snd_cc
	obTState    = 596 // t_state
	obAFInet6   = 24
	obIPPROTTCP = 6
	obIPPROUDP  = 17
)

// obRecord is one socket descriptor of OpenBSD's kern.file.
type obRecord struct {
	stat  lib.SSStats
	key   string // what ties it to the same socket in the other table
	owner bsdOwner
}

// parseOpenBSDRecords reads one of the two views of kern.file, keeping
// TCP and UDP over IPv4 and IPv6.
func parseOpenBSDRecords(b []byte, view string) ([]obRecord, error) {
	if len(b)%obKinfoFile != 0 {
		return nil, fmt.Errorf("the OpenBSD kern.file table (%s) is %d bytes, not a whole number of %d-byte records", view, len(b), obKinfoFile)
	}
	ne := binary.NativeEndian
	var out []obRecord
	for at := 0; at < len(b); at += obKinfoFile {
		r := b[at : at+obKinfoFile]
		if ne.Uint32(r[obType:]) != 2 { // DTYPE_SOCKET
			continue
		}
		var protocol string
		switch ne.Uint32(r[obSoProto:]) {
		case obIPPROTTCP:
			protocol = "tcp"
		case obIPPROUDP:
			protocol = "udp"
		default:
			continue
		}
		family, v6 := "ipv4", false
		switch ne.Uint32(r[obSoFamily:]) {
		case 2:
		case obAFInet6:
			family, v6 = "ipv6", true
		default:
			continue
		}
		local := netip.AddrPortFrom(bsdAddr(r[obLaddr:], v6), wordPort(ne.Uint32(r[obLport:])))
		remote := netip.AddrPortFrom(bsdAddr(r[obFaddr:], v6), wordPort(ne.Uint32(r[obFport:])))
		rec := obRecord{
			stat:  bsdStat(protocol, family, ne.Uint32(r[obTState:]), local, remote, ne.Uint64(r[obRcvCC:]), ne.Uint64(r[obSndCC:])),
			owner: bsdOwner{pid: int(int32(ne.Uint32(r[obPID:]))), fd: int(int32(ne.Uint32(r[obFD:]))), uid: ne.Uint32(r[obUID:]), name: cString(r[obComm : obComm+obCommLen])}, //nolint:gosec // G115: C ints, read back as ones
		}
		// The protocol control block's address ties the two views together
		// exactly, but only root is shown it: anyone else sees -1.
		if pcb := ne.Uint64(r[obSoPCB:]); pcb != 0 && pcb != 1<<64-1 {
			rec.key = fmt.Sprintf("pcb %x", pcb)
		} else {
			rec.key = strings.Join([]string{protocol, family, local.String(), remote.String()}, " ")
		}
		out = append(out, rec)
	}
	return out, nil
}

// parseOpenBSD joins OpenBSD's two views of kern.file, as its netstat and
// fstat read them: sockets, the view by file of type socket, which lists
// every TCP and UDP socket once - those no process holds, in TIME-WAIT, too -
// and owners, the view by process, a record per descriptor with the process
// and the socket's queues. They are joined on the control block's address
// when the table gives it (root), and otherwise on the protocol and both
// ends, which only sockets bound to no port yet share: those are paired one
// to one, in order, the same in every field shown.
func parseOpenBSD(sockets, owners []byte, names func(uint32) string) ([]lib.SSStats, error) {
	socks, err := parseOpenBSDRecords(sockets, "by file")
	if err != nil {
		return nil, err
	}
	descs, err := parseOpenBSDRecords(owners, "by process")
	if err != nil {
		return nil, err
	}
	slices.SortStableFunc(descs, func(a, b obRecord) int {
		if a.owner.pid != b.owner.pid {
			return a.owner.pid - b.owner.pid
		}
		return a.owner.fd - b.owner.fd
	})
	byKey := map[string][]int{}
	for i, s := range socks {
		byKey[s.key] = append(byKey[s.key], i)
	}
	held := make([][]obRecord, len(socks))
	taken := map[string]int{}
	for _, d := range descs {
		idx := byKey[d.key]
		if len(idx) == 0 {
			// Opened between the two reads: the descriptor tells all.
			socks = append(socks, d)
			held = append(held, nil)
			idx = []int{len(socks) - 1}
			byKey[d.key] = idx
		}
		i := idx[min(taken[d.key], len(idx)-1)]
		if len(idx) > 1 {
			taken[d.key]++
		}
		held[i] = append(held[i], d)
	}
	out := make([]lib.SSStats, 0, len(socks))
	users := map[uint32]string{}
	for i, s := range socks {
		st := s.stat
		if h := held[i]; len(h) > 0 {
			// The queues are in the view by process only.
			st.RecvQ, st.SendQ = h[0].stat.RecvQ, h[0].stat.SendQ
			uid := h[0].owner.uid // OpenBSD gives the process's user, not the socket's
			name, seen := users[uid]
			if !seen {
				name = names(uid)
				users[uid] = name
			}
			st.UID, st.User = &uid, name
			for _, d := range h {
				fd := d.owner.fd
				st.Processes = append(st.Processes, lib.SSProcess{PID: d.owner.pid, Name: d.owner.name, FD: &fd})
			}
		}
		out = append(out, st)
	}
	return out, nil
}

// wordPort is a port OpenBSD copied, still in network order, into a 32-bit
// field: the low 16 bits, as they lie in memory, read big-endian.
func wordPort(v uint32) uint16 {
	var b [2]byte
	binary.NativeEndian.PutUint16(b[:], uint16(v)) //nolint:gosec // G115: the low 16 bits, as the comment says
	return binary.BigEndian.Uint16(b[:])
}
