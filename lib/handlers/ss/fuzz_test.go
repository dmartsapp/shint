package ss

import (
	"encoding/binary"
	"slices"
	"strings"
	"testing"
)

// The socket tables are bytes from the kernel - /proc/net text on Linux, binary
// records on Windows and the BSDs, laid out by a struct that can change between
// releases. Whatever the bytes, the parsers refuse what they cannot read instead
// of reading past the end and panicking: ss on a system whose layout moved says
// so, it does not crash. The seeds are the tables the other tests build.

func FuzzParseProcNet(f *testing.F) {
	f.Add(procTCP)
	f.Add(procUDP)
	f.Add("  sl  local_address\n   0: 00000000000000000000000000000000:0016 00000000000000000000000000000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 1 1\n")
	f.Fuzz(func(t *testing.T, table string) {
		for _, c := range [][2]string{{"tcp", "ipv4"}, {"tcp", "ipv6"}, {"udp", "ipv4"}, {"udp", "ipv6"}} {
			for _, order := range []binary.ByteOrder{binary.LittleEndian, binary.BigEndian} {
				_, _ = parseProcNet(strings.NewReader(table), c[0], c[1], order)
			}
		}
	})
}

func FuzzParseWinTable(f *testing.F) {
	f.Add(winTable(cat(dw(2), wv4("0.0.0.0"), wport(445), wv4("0.0.0.0"), wport(0), dw(4))), uint8(0))
	f.Add(winTable(cat(wv6("::1"), dw(0), wport(80), wv6("::1"), dw(0), wport(5000), dw(5), dw(77))), uint8(1))
	f.Add(winTable(cat(wv4("127.0.0.1"), wport(53), dw(9))), uint8(2))
	f.Add([]byte{0xff, 0xff, 0xff, 0x7f}, uint8(3))
	f.Fuzz(func(t *testing.T, b []byte, kind uint8) {
		c := [][2]string{{"tcp", "ipv4"}, {"tcp", "ipv6"}, {"udp", "ipv4"}, {"udp", "ipv6"}}[kind%4]
		_, _ = parseWinTable(b, c[0], c[1])
	})
}

func FuzzParseFreeBSD(f *testing.F) {
	tcp := fbTable("tcp",
		fbPcb{so: 0xa1, local: []byte{0, 0, 0, 0}, remote: []byte{0, 0, 0, 0}, lport: 22, state: 1},
		fbPcb{so: 0xa2, uid: 1001, v6: true, local: v6Scoped("fe80::1", 2), remote: v6Scoped("fe80::9", 2), lport: 22, rport: 50000, state: 4, snd: 72},
	)
	files := fbFiles(fbFile{pid: 858, fd: 6, typ: 2, data: 0xa1}, fbFile{pid: 858, fd: 3, typ: 1, data: 0xa1})
	proc := make([]byte, fbKinfoProc)
	ne.PutUint32(proc, fbKinfoProc)
	copy(proc[fbKiComm:], "sshd-session")
	f.Add(tcp, files, proc)
	f.Add(fbTable("udp", fbPcb{so: 0xb1, uid: 123, local: []byte{127, 0, 0, 1}, remote: []byte{0, 0, 0, 0}, lport: 123}), []byte{}, []byte{})
	f.Fuzz(func(t *testing.T, pcbs, files, proc []byte) {
		_, _ = parseFreeBSDPcbs(pcbs, "tcp")
		_, _ = parseFreeBSDPcbs(pcbs, "udp")
		_, _ = parseFreeBSDFiles(files)
		_, _ = parseFreeBSDProc(proc)
	})
}

func FuzzParseNetBSD(f *testing.F) {
	tcp4 := slices.Concat(nbPcb(0xc1, 1, "0.0.0.0:22", "0.0.0.0:0", 0, 0), nbPcb(0xc2, 4, "192.168.1.111:22", "192.168.1.92:60280", 0, 44))
	files := slices.Concat(nbFile(972, 7, 0, 2, 0xc1), nbFile(345, 1, 0, 1, 0xd1))
	procs := slices.Concat(nbProc(972, "sshd"), nbProc(345, "dhcpcd"))
	f.Add(tcp4, files, procs, uint8(0))
	f.Add(nbPcb(0xd1, 0, "[::]:546", "[::]:0", 0, 0), []byte{}, []byte{}, uint8(3))
	f.Fuzz(func(t *testing.T, pcbs, files, procs []byte, kind uint8) {
		c := [][2]string{{"tcp", "ipv4"}, {"tcp", "ipv6"}, {"udp", "ipv4"}, {"udp", "ipv6"}}[kind%4]
		_, _ = parseNetBSDPcbs(pcbs, c[0], c[1])
		_, _ = parseNetBSDFiles(files)
		_, _ = parseNetBSDProcs(procs)
	})
}

func FuzzParseOpenBSD(f *testing.F) {
	const hidden = 1<<64 - 1
	ssh := obRec{pcb: hidden, proto: 6, family: 2, local: ap("192.168.1.89:22"), remote: ap("192.168.1.92:50670"), state: 4}
	listen := obRec{pcb: hidden, proto: 6, family: 24, local: ap("[::]:22"), remote: ap("[::]:0"), state: 1}
	owned := ssh
	owned.pid, owned.fd, owned.comm = 29501, 7, "sshd-session"
	f.Add(obTable(ssh, listen), obTable(owned, obRec{typ: 1, pid: 1}))
	f.Add([]byte{}, []byte{})
	names := func(uint32) string { return "" }
	f.Fuzz(func(t *testing.T, byFile, byPID []byte) {
		_, _ = parseOpenBSD(byFile, byPID, names)
	})
}
