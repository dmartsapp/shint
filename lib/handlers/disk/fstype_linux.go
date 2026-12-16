package disk

import (
	"bufio"
	"os"
	"path/filepath"
	"strings"

	"golang.org/x/sys/unix"
)

// fsTypeName: the type of the mount dir is on, from /proc/self/mountinfo, which names it
// as mount does (ext4, xfs, nfs4, cifs, fuse.sshfs ...); from statfs's magic number
// when /proc cannot be read. Linux 6.6 and later accept O_DIRECT on tmpfs and do nothing
// with it, so the run cannot tell from its I/O that no disk is there - only from this.
func fsTypeName(dir string) (string, bool) {
	if name := mountinfoType(dir, "/proc/self/mountinfo"); name != "" {
		return name, false
	}
	var s unix.Statfs_t
	if unix.Statfs(dir, &s) != nil {
		return "", false
	}
	if name, ok := linuxMagic[uint32(s.Type)]; ok { //nolint:gosec // G115: f_type is a 32-bit magic number, signed on some systems
		return name, false
	}
	return "", false
}

// linuxMagic names the statfs types shint says something about (zfs is not in x/sys/unix).
var linuxMagic = map[uint32]string{
	unix.TMPFS_MAGIC: "tmpfs", unix.RAMFS_MAGIC: "ramfs", 0x2fc12fc1: "zfs",
	unix.NFS_SUPER_MAGIC: "nfs", unix.SMB_SUPER_MAGIC: "smb", 0xff534d42: "cifs", 0xfe534d42: "smb2",
	unix.EXT4_SUPER_MAGIC: "ext4", unix.XFS_SUPER_MAGIC: "xfs", unix.BTRFS_SUPER_MAGIC: "btrfs",
}

// mountinfoType is the filesystem type of the deepest mount point holding dir.
func mountinfoType(dir, mountinfo string) string {
	abs, err := filepath.Abs(dir)
	if err != nil {
		return ""
	}
	if real, err := filepath.EvalSymlinks(abs); err == nil {
		abs = real
	}
	f, err := os.Open(mountinfo) //nolint:gosec // G304: /proc/self/mountinfo
	if err != nil {
		return ""
	}
	defer func() { _ = f.Close() }()
	best, bestType := -1, ""
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 64<<10), 1<<20)
	for sc.Scan() {
		// 36 35 98:0 /mnt1 /mnt/parent rw,noatime master:1 - ext3 /dev/root rw,errors=continue
		left, right, ok := strings.Cut(sc.Text(), " - ")
		fields, after := strings.Fields(left), strings.Fields(right)
		if !ok || len(fields) < 5 || len(after) < 1 {
			continue
		}
		mp := unescapeMount(fields[4])
		if !under(abs, mp) || len(mp) <= best {
			continue
		}
		best, bestType = len(mp), after[0]
	}
	return bestType
}

// under: path is mount point mp or inside it.
func under(path, mp string) bool {
	if mp == "/" || path == mp {
		return true
	}
	return strings.HasPrefix(path, mp+"/")
}

// unescapeMount undoes mountinfo's octal escapes (\040 for a space, \011, \012, \134).
func unescapeMount(s string) string {
	if !strings.Contains(s, `\`) {
		return s
	}
	var b strings.Builder
	for i := 0; i < len(s); i++ {
		if s[i] == '\\' && i+4 <= len(s) && isOctal(s[i+1:i+4]) {
			v := (s[i+1]-'0')*64 + (s[i+2]-'0')*8 + (s[i+3] - '0')
			b.WriteByte(v)
			i += 3
			continue
		}
		b.WriteByte(s[i])
	}
	return b.String()
}

func isOctal(s string) bool {
	if len(s) != 3 {
		return false
	}
	for i := 0; i < 3; i++ {
		if s[i] < '0' || s[i] > '7' {
			return false
		}
	}
	return true
}
