package disk

import (
	"os"
	"path/filepath"
	"testing"
)

func TestMountinfoFindsTheDeepestMount(t *testing.T) {
	mi := filepath.Join(t.TempDir(), "mountinfo")
	_ = os.WriteFile(mi, []byte(`22 1 8:1 / / rw,relatime shared:1 - ext4 /dev/sda1 rw
30 22 0:40 / /mnt/nas rw,relatime shared:9 - nfs4 nas:/export rw,vers=4.2
31 30 0:41 / /mnt/nas/sub\040dir rw shared:10 - cifs //nas/share rw
32 22 0:42 / /mnt/nasty rw shared:11 - fuse.sshfs me@host: rw
`), 0o600)
	for dir, want := range map[string]string{
		"/":                    "ext4",
		"/home/me":             "ext4",
		"/mnt/nas":             "nfs4",
		"/mnt/nas/a/b":         "nfs4",
		"/mnt/nas/sub dir/x":   "cifs",
		"/mnt/nasty/x":         "fuse.sshfs", // not under /mnt/nas: a prefix is not a parent
		"/mnt/nas/sub dir-x/y": "nfs4",
	} {
		if got := mountinfoType(dir, mi); got != want {
			t.Errorf("%s: %q, want %q", dir, got, want)
		}
	}
	if got := mountinfoType("/x", filepath.Join(t.TempDir(), "none")); got != "" {
		t.Errorf("no mountinfo: %q", got)
	}
}
