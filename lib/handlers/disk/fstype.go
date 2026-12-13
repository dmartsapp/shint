package disk

import "strings"

// fsInfo is what a directory run says about the filesystem it measured through.
type fsInfo struct {
	name    string // as the system names it: ext4, apfs, zfs, nfs4, cifs, NTFS ... ("" when unknown)
	network bool   // a network filesystem: the run measures the server and the network too
}

// fsType is the filesystem dir is on, from fsTypeName: what shint says it measured.
func fsType(dir string) fsInfo {
	name, remote := fsTypeName(dir)
	return fsInfo{name: name, network: remote || isNetworkFS(name)}
}

// isNetworkFS tells a filesystem whose files live on another machine by its type's name,
// as Linux (mountinfo), the BSDs and macOS (f_fstypename) and Solaris (f_basetype) give it.
func isNetworkFS(name string) bool {
	n := strings.ToLower(name)
	switch n {
	case "cifs", "smb", "smb2", "smb3", "smbfs", "afpfs", "webdav", "davfs", "9p", "ceph", "glusterfs", "lustre",
		"afs", "openafs", "ncpfs", "coda", "beegfs", "gpfs", "orangefs", "pvfs2", "ocfs2", "gfs2":
		return true
	}
	if strings.HasPrefix(n, "nfs") { // nfs, nfs3, nfs4
		return true
	}
	// FUSE filesystems carry their program's name: fuse.sshfs on Linux, fusefs.sshfs on FreeBSD,
	// macfuse_sshfs-like names on macOS. The ones that reach another machine:
	for _, remote := range []string{"sshfs", "rclone", "s3fs", "gcsfuse", "goofys", "juicefs", "glusterfs", "ceph", "smb", "nfs", "davfs"} {
		if strings.Contains(n, "fuse") && strings.Contains(n, remote) {
			return true
		}
	}
	return false
}

// inMemoryFS: a filesystem whose files are in memory, never on a disk.
func inMemoryFS(name string) bool {
	switch strings.ToLower(name) {
	case "tmpfs", "ramfs", "mfs":
		return true
	}
	return false
}
