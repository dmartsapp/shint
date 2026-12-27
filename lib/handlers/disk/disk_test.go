package disk

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
	"unsafe"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

func TestHistogramPercentilesAreWithinOnePercent(t *testing.T) {
	var h histogram
	for i := 1; i <= 10000; i++ {
		h.add(time.Duration(i)*time.Microsecond, 4096)
	}
	for _, c := range []struct {
		p    float64
		want time.Duration
	}{{0.5, 5000 * time.Microsecond}, {0.9, 9000 * time.Microsecond}, {0.99, 9900 * time.Microsecond}} {
		got := h.percentile(c.p)
		if diff := float64(got-c.want) / float64(c.want); diff > 0.01 || diff < -0.01 {
			t.Errorf("p%v = %v, want %v within 1%%", c.p*100, got, c.want)
		}
	}
	if h.min != time.Microsecond || h.max != 10000*time.Microsecond || h.n != 10000 || h.bytes != 10000*4096 {
		t.Errorf("min %v max %v n %d bytes %d", h.min, h.max, h.n, h.bytes)
	}
	if got := h.avg(); got != 5000500*time.Nanosecond {
		t.Errorf("avg = %v", got)
	}
}

func TestHistogramMergeAndClamp(t *testing.T) {
	var a, b, all histogram
	a.add(50*time.Nanosecond, 1) // below the first bucket's floor
	b.add(3*time.Millisecond, 1)
	b.add(time.Hour, 1) // past the last bucket
	all.merge(&a)
	all.merge(&b)
	all.merge(&histogram{})
	if all.n != 3 || all.min != 50*time.Nanosecond || all.max != time.Hour {
		t.Fatalf("merged n %d min %v max %v", all.n, all.min, all.max)
	}
	if p := all.percentile(0.01); p != 50*time.Nanosecond {
		t.Errorf("p1 = %v, want the minimum (a bucket's middle never goes below it)", p)
	}
	if p := all.percentile(1); p != time.Hour {
		t.Errorf("p100 = %v, want the maximum", p)
	}
	var empty histogram
	if empty.percentile(0.5) != 0 || empty.avg() != 0 {
		t.Error("an empty histogram reports 0")
	}
}

func TestEveryBlockIsStampedAndUnique(t *testing.T) {
	p := newPool()
	a, b := make([]byte, 16384), make([]byte, 16384)
	p.fill(a, 8192, 1)
	p.fill(b, 8192, 2)
	for k := 0; k < len(a); k += stampSize {
		if off := binary.LittleEndian.Uint64(a[k:]); off != uint64(8192+k) {
			t.Errorf("block at %d is stamped with offset %d", k, off)
		}
		if c := binary.LittleEndian.Uint64(a[k+8:]); c != 1 {
			t.Errorf("block at %d is stamped with counter %d", k, c)
		}
	}
	if bytes.Equal(a, b) {
		t.Error("two writes of the same offset are identical")
	}
	if bytes.Equal(a[:stampSize], a[stampSize:2*stampSize]) {
		t.Error("two blocks of one write are identical")
	}
	big := make([]byte, poolSize+3*stampSize) // larger than the pool: it wraps
	p.fill(big, 0, 3)
	if binary.LittleEndian.Uint64(big[poolSize:]) != poolSize {
		t.Error("a write larger than the pool is stamped all the way")
	}
}

func TestAlignedBuffer(t *testing.T) {
	for _, size := range []int{4096, 1 << 20} {
		b := alignedBuffer(size, Alignment)
		if len(b) != size || cap(b) != size {
			t.Errorf("len %d cap %d, want %d", len(b), cap(b), size)
		}
		if uintptr(unsafe.Pointer(&b[0]))%Alignment != 0 {
			t.Errorf("a %d-byte buffer is not aligned", size)
		}
	}
}

func TestCheck(t *testing.T) {
	good := Options{Mix: -1, Jobs: 1, Duration: time.Second}
	if err := good.Check(); err != nil {
		t.Fatal(err)
	}
	for name, c := range map[string]struct {
		change func(*Options)
		want   string
	}{
		"mix with read":        {func(o *Options) { o.Mix, o.Read = 50, true }, "--mix sets both directions"},
		"mix over 100":         {func(o *Options) { o.Mix = 101 }, "0 to 100"},
		"no jobs":              {func(o *Options) { o.Jobs = 0 }, "--jobs must be between 1 and 256"},
		"too many jobs":        {func(o *Options) { o.Jobs = 257 }, "--jobs must be between 1 and 256"},
		"odd block":            {func(o *Options) { o.BlockSize = 5000 }, "--bs must be a multiple of 4K"},
		"huge block":           {func(o *Options) { o.BlockSize = 128 << 20 }, "--bs must be a multiple of 4K"},
		"short duration":       {func(o *Options) { o.Duration = 0 }, "--duration must be between 1 and 3600"},
		"long duration":        {func(o *Options) { o.Duration = 2 * time.Hour }, "--duration must be between 1 and 3600"},
		"bs and randombs":      {func(o *Options) { o.BlockSize, o.MinBlock, o.MaxBlock = 8192, 4096, 8192 }, "--bs and --randombs cannot be used together"},
		"randombs upside down": {func(o *Options) { o.MinBlock, o.MaxBlock = 8192, 4096 }, "MIN no more than MAX"},
		"randombs odd":         {func(o *Options) { o.MinBlock, o.MaxBlock = 4096, 5000 }, "both multiples of 4K"},
		"randombs huge":        {func(o *Options) { o.MinBlock, o.MaxBlock = 4096, 128<<20 }, "between 4K and 64M"},
		"negative rate":        {func(o *Options) { o.Rate = -1 }, "--rate is I/Os a second"},
		"huge rate":            {func(o *Options) { o.Rate = MaxRate + 1 }, "--rate is I/Os a second"},
		"small and read":       {func(o *Options) { o.SmallFiles, o.Read = true, true }, "--smallfiles has its own phases"},
		"small and mix":        {func(o *Options) { o.SmallFiles, o.Mix = true, 50 }, "--smallfiles has its own phases"},
		"small and bs":         {func(o *Options) { o.SmallFiles, o.BlockSize = true, 8192 }, "give a file's size with --size"},
		"small too big":        {func(o *Options) { o.SmallFiles, o.Size = true, 2<<20 }, "up to 1M"},
	} {
		o := good
		c.change(&o)
		if err := o.Check(); err == nil || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%s: %v, want %q", name, err, c.want)
		}
	}
}

func TestPhases(t *testing.T) {
	for _, c := range []struct {
		o      Options
		device bool
		want   string
	}{
		{Options{Mix: -1}, false, "write,read"},
		{Options{Mix: -1, Read: true, Write: true}, false, "write,read"},
		{Options{Mix: -1, Read: true}, false, "read"},
		{Options{Mix: -1, Write: true}, false, "write"},
		{Options{Mix: 70}, false, "mixed"},
		{Options{Mix: -1}, true, "read"},
		{Options{Mix: -1, SmallFiles: true}, false, "create,read,delete"},
		{Options{Mix: -1, SmallFiles: true, Keep: true}, false, "create,read"},
	} {
		if got := phaseNames(c.o.phases(c.device)); got != c.want {
			t.Errorf("%+v device=%v: %s, want %s", c.o, c.device, got, c.want)
		}
	}
	if (Options{}).blockSize() != 4096 || (Options{Sequential: true}).blockSize() != 1<<20 || (Options{BlockSize: 8192}).blockSize() != 8192 {
		t.Error("default block sizes: 4K random, 1M sequential")
	}
	if o := (Options{MinBlock: 4096, MaxBlock: 65536}); o.blockSize() != 65536 || o.bsText() != "4KiB-64KiB" {
		t.Error("--randombs: buffers are sized to the largest")
	}
}

func TestBytesAndDurationText(t *testing.T) {
	for n, want := range map[int64]string{512: "512B", 4096: "4KiB", 1 << 30: "1GiB", 50938838: "48.6MiB"} {
		if got := bytesText(n); got != want {
			t.Errorf("bytesText(%d) = %s, want %s", n, got, want)
		}
	}
	for d, want := range map[time.Duration]string{91734 * time.Nanosecond: "91.7µs", 1594321 * time.Nanosecond: "1.59ms", 2500 * time.Millisecond: "2.5s"} {
		if got := durText(d); got != want {
			t.Errorf("durText(%v) = %s, want %s", d, got, want)
		}
	}
}

// quick is a run short enough for a test: below what --duration allows.
func quick(targets ...string) Options {
	return Options{Targets: targets, Mix: -1, Jobs: 2, Size: 1 << 20, Duration: 150 * time.Millisecond}
}

func runJSON(t *testing.T, ctx context.Context, o Options) (lib.LocalJSONOutput, []lib.DiskStats, bool) {
	t.Helper()
	yes := true
	var ok bool
	out := testutil.CaptureStdout(t, func() { ok = Run(ctx, o, &yes) })
	var doc lib.LocalJSONOutput
	if err := json.Unmarshal([]byte(out), &doc); err != nil {
		t.Fatalf("not one JSON document: %v\n%s", err, out)
	}
	raw, _ := json.Marshal(doc.Stats)
	var stats []lib.DiskStats
	_ = json.Unmarshal(raw, &stats)
	return doc, stats, ok
}

func TestADirectoryIsWrittenThenReadAndCleanedUp(t *testing.T) {
	dir := t.TempDir()
	doc, stats, ok := runJSON(t, context.Background(), quick(dir))
	if !ok || doc.Error != "" {
		t.Fatalf("ok %v error %q", ok, doc.Error)
	}
	if len(stats) != 2 || stats[0].Phase != "write" || stats[0].Direction != "write" || stats[1].Phase != "read" {
		t.Fatalf("stats %+v", stats)
	}
	for _, s := range stats {
		if s.Ops == 0 || s.Bytes != s.Ops*4096 || s.IOPS <= 0 || s.Kind != "directory" || s.Jobs != 2 || s.WorkingSetBytes != 1<<20 {
			t.Errorf("%s: %+v", s.Phase, s)
		}
		if s.Latency.Min <= 0 || s.Latency.P50 < s.Latency.Min || s.Latency.Max < s.Latency.P99 {
			t.Errorf("%s latency %+v", s.Phase, s.Latency)
		}
		if (s.IO == "buffered") != (s.IONote != "") {
			t.Errorf("%s: io %s note %q", s.Phase, s.IO, s.IONote)
		}
	}
	if d := doc.InputParams.Disk; d == nil || d.Phases != "write,read" || d.BlockSizeBytes != 4096 || d.ReadPercent != nil {
		t.Errorf("settings %+v", d)
	}
	if left, _ := os.ReadDir(dir); len(left) != 0 {
		t.Errorf("left behind: %v", left)
	}
}

func TestKeepAndAMixedPhase(t *testing.T) {
	dir := t.TempDir()
	o := quick(dir)
	o.Mix, o.Keep, o.Sequential, o.BlockSize = 50, true, true, 64<<10
	o.Duration = time.Second // on a slow disk 150 ms may hold only reads, or only writes
	doc, stats, ok := runJSON(t, context.Background(), o)
	if !ok {
		t.Fatal(doc.Error)
	}
	if len(stats) != 2 || stats[0].Phase != "mixed" || stats[0].Direction != "read" || stats[1].Direction != "write" || stats[0].Pattern != "sequential" {
		t.Fatalf("stats %+v", stats)
	}
	if doc.InputParams.Disk.ReadPercent == nil || *doc.InputParams.Disk.ReadPercent != 50 {
		t.Error("a mixed run says its read percentage")
	}
	files, _ := filepath.Glob(filepath.Join(dir, "shint-disk-*", "job*.dat"))
	if len(files) != 2 {
		t.Fatalf("--keep left %v", files)
	}
	if fi, _ := os.Stat(files[0]); fi.Size() != 512<<10 {
		t.Errorf("a job's file is %d bytes, want half the working set", fi.Size())
	}
}

func TestTooSmallAndTooFull(t *testing.T) {
	dir := t.TempDir()
	o := quick(dir)
	o.Size, o.Jobs = 4096, 2
	doc, _, ok := runJSON(t, context.Background(), o)
	if ok || !strings.Contains(doc.Error, "less than one 4KiB block for each of 2 jobs") {
		t.Errorf("ok %v error %q", ok, doc.Error)
	}
	spaceOf = func(string) (uint64, uint64, error) { return 50 << 20, 100 << 20, nil }
	defer func() { spaceOf = space }()
	o = quick(dir)
	o.Size = 48 << 20 // would leave 2 MiB of 100
	doc, _, ok = runJSON(t, context.Background(), o)
	if ok || !strings.Contains(doc.Error, "would leave less than 10% of the filesystem free") {
		t.Errorf("ok %v error %q", ok, doc.Error)
	}
	if left, _ := os.ReadDir(dir); len(left) != 0 {
		t.Errorf("a refused run made %v", left)
	}
}

func TestRefusals(t *testing.T) {
	file := filepath.Join(t.TempDir(), "plain")
	_ = os.WriteFile(file, []byte("x"), 0o600)
	for _, c := range []struct {
		target, want string
	}{
		{file, "not a directory or a device"},
		{filepath.Join(t.TempDir(), "missing"), "cannot use"},
	} {
		doc, _, ok := runJSON(t, context.Background(), quick(c.target))
		if ok || !strings.Contains(doc.Error, c.want) {
			t.Errorf("%s: ok %v error %q, want %q", c.target, ok, doc.Error, c.want)
		}
	}
}

// A regular file stands in for a device: device() reads it like one.
func TestADeviceIsOnlyRead(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("Windows: a device's size comes from IOCTL_DISK_GET_LENGTH_INFO, which a regular file does not answer")
	}
	dev := filepath.Join(t.TempDir(), "disk.img")
	if err := os.WriteFile(dev, make([]byte, 2<<20), 0o600); err != nil {
		t.Fatal(err)
	}
	for _, write := range []bool{false, true} {
		o := quick(dev)
		o.Write, o.Size = write, 0
		r := &run{o: o, json: true, pool: newPool()}
		ok := r.device(context.Background(), dev)
		if write {
			if ok || !strings.Contains(r.err, "writing to a raw device is not in this release (#133)") {
				t.Errorf("a write to a device: ok %v error %q", ok, r.err)
			}
			continue
		}
		if !ok || len(r.stats) != 1 || r.stats[0].Direction != "read" || r.stats[0].Kind != "device" || r.stats[0].Ops == 0 {
			t.Fatalf("ok %v error %q stats %+v", ok, r.err, r.stats)
		}
		if r.stats[0].WorkingSetBytes != 2<<20 {
			t.Errorf("the whole device is the working set by default: %d", r.stats[0].WorkingSetBytes)
		}
	}
	if data, _ := os.ReadFile(dev); !bytes.Equal(data, make([]byte, 2<<20)) {
		t.Error("the device was written to")
	}
}

func TestCtrlCReportsWhatItMeasuredAndCleansUp(t *testing.T) {
	dir := t.TempDir()
	ctx, cancel := context.WithCancel(context.Background())
	o := quick(dir)
	o.Duration = time.Minute
	go func() {
		for {
			if m, _ := filepath.Glob(filepath.Join(dir, "shint-disk-*", "job1.dat")); len(m) > 0 {
				time.Sleep(time.Second) // the file is there before it is filled: a slow disk is still at it
				cancel()
				return
			}
			time.Sleep(5 * time.Millisecond)
		}
	}()
	start := time.Now()
	doc, stats, ok := runJSON(t, ctx, o)
	if ok || !strings.HasPrefix(doc.Error, "interrupted") {
		t.Fatalf("ok %v error %q", ok, doc.Error)
	}
	if time.Since(start) > 10*time.Second {
		t.Error("Ctrl+C did not stop the run")
	}
	if len(stats) == 0 || !stats[len(stats)-1].Interrupted {
		t.Errorf("the phase cut short is reported, marked: %+v", stats)
	}
	if left, _ := os.ReadDir(dir); len(left) != 0 {
		t.Errorf("left behind: %v", left)
	}
}

func TestTextMode(t *testing.T) {
	dir := t.TempDir()
	no := false
	o := quick(dir)
	var ok bool
	out := testutil.CaptureStdout(t, func() { ok = Run(context.Background(), o, &no) })
	if !ok {
		t.Fatal(out)
	}
	for _, want := range []string{"[disk] OK start target=", "kind=directory", "phases=write,read", "[disk] OK filled target=", "files=2 size=1MiB",
		"[disk] OK write target=", "[disk] OK read target=", " p99.9=", "[disk] OK removed files=", "[disk] OK done targets=1"} {
		if !strings.Contains(out, want) {
			t.Errorf("missing %q in\n%s", want, out)
		}
	}
}

func TestAFilesystemInMemoryIsNamed(t *testing.T) {
	fsTypeOf = func(string) fsInfo { return fsInfo{name: "tmpfs"} }
	defer func() { fsTypeOf = fsType }()
	dir := t.TempDir()
	o := quick(dir)
	o.Read = true
	doc, _, ok := runJSON(t, context.Background(), o)
	// OpenBSD adds its own "no direct I/O" warning: look for this one among them
	if !ok || !strings.Contains(strings.Join(doc.Warnings, "\n"), "is on tmpfs, a filesystem in memory") {
		t.Errorf("ok %v warnings %q", ok, doc.Warnings)
	}
}

func TestZFSIsNamed(t *testing.T) {
	if w := fsWarning("/tank", "zfs"); !strings.Contains(w, "ARC") || !strings.Contains(w, "/tank is on ZFS") {
		t.Errorf("zfs warning: %q", w)
	}
	if w := fsWarning("/data", ""); w != "" {
		t.Errorf("an ordinary filesystem got a warning: %q", w)
	}
}

func TestANetworkFilesystemIsSaid(t *testing.T) {
	fsTypeOf = func(string) fsInfo { return fsInfo{name: "nfs4", network: true} }
	defer func() { fsTypeOf = fsType }()
	o := quick(t.TempDir())
	o.Write = true
	doc, stats, ok := runJSON(t, context.Background(), o)
	// a network filesystem is said, not warned about (OpenBSD warns that it has no direct I/O)
	if !ok || len(stats) != 1 || stats[0].Filesystem != "nfs4" || !stats[0].NetworkFilesystem || strings.Contains(strings.Join(doc.Warnings, "\n"), "nfs4") {
		t.Fatalf("ok %v stats %+v warnings %q", ok, stats, doc.Warnings)
	}
	yes := false
	out := testutil.CaptureStdout(t, func() { Run(context.Background(), o, &yes) })
	for _, want := range []string{"filesystem=nfs4 io=", "OK network filesystem target=", "the server's storage, its cache and the network between"} {
		if !strings.Contains(out, want) {
			t.Errorf("text lacks %q:\n%s", want, out)
		}
	}
}

func TestNetworkAndMemoryFilesystemsByName(t *testing.T) {
	for name, want := range map[string]bool{"nfs": true, "nfs4": true, "cifs": true, "smbfs": true, "smb2": true, "fuse.sshfs": true,
		"fusefs.sshfs": true, "9p": true, "ceph": true, "ext4": false, "apfs": false, "zfs": false, "tmpfs": false, "fuse.gocryptfs": false, "": false} {
		if isNetworkFS(name) != want {
			t.Errorf("isNetworkFS(%q) = %v", name, !want)
		}
	}
	for name, want := range map[string]bool{"tmpfs": true, "ramfs": true, "mfs": true, "ext4": false, "nfs": false} {
		if inMemoryFS(name) != want {
			t.Errorf("inMemoryFS(%q) = %v", name, !want)
		}
	}
}

func TestTheRealFilesystemIsNamed(t *testing.T) {
	info := fsType(t.TempDir())
	switch runtime.GOOS {
	case "linux", "darwin", "freebsd", "netbsd", "openbsd", "solaris", "illumos", "windows":
		if info.name == "" {
			t.Errorf("no filesystem name for the temporary directory on %s", runtime.GOOS)
		}
	}
	t.Logf("temporary directory: %+v", info)
}
