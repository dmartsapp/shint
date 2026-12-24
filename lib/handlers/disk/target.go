package disk

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

// target is one directory or device being measured, ready for its phases.
type target struct {
	path, kind string // kind: "directory" or "device"
	fs         fsInfo // a directory's filesystem; zero for a device
	direct     bool
	note       string // why buffered
	align      int64  // offsets, and --randombs sizes, are multiples of this
	jobs       []job
	working    int64
	phases     []phase
	sub        string     // shint's own directory inside a directory target, removed at the end
	files      []*os.File // to close at the end

	// --smallfiles
	fileSize int64
	budget   int64        // bytes of files the 10% rule lets the run create here
	used     atomic.Int64 // bytes of files created so far
	full     atomic.Bool  // the budget ran out: creating stopped
}

// job is one worker's share of a target: its file and the part of it it works
// on; with --smallfiles its own directory, and how many files it made there.
type job struct {
	f            *os.File
	base, length int64

	dir              string
	created, deleted int64
}

// has: the target takes part in phase p.
func (t *target) has(p phase) bool {
	for _, q := range t.phases {
		if q == p {
			return true
		}
	}
	return false
}

// isDevice: the target is a raw device, as prepare will take it.
func isDevice(path string) bool {
	if isDevicePath(path) {
		return true
	}
	info, err := os.Stat(path)
	return err == nil && info.Mode()&os.ModeDevice != 0
}

// AllDevices reports whether every one of targets - at least one - is a raw
// device, as a run would take it: nothing is written then, and no files are
// made, so --write, --mix, --smallfiles and --keep have nothing to do.
func AllDevices(targets []string) bool {
	for _, path := range targets {
		if !isDevice(path) {
			return false
		}
	}
	return len(targets) > 0
}

// prepare opens one directory or device for measuring, and prints its start
// line; nil when it cannot be used, said in an ERROR line.
func (r *run) prepare(path string) *target {
	if isDevicePath(path) {
		return r.prepareDevice(path)
	}
	info, err := os.Stat(path)
	switch {
	case err != nil:
		r.fail("cannot use " + lib.Fields("target", path, "error", term.Reason(err)))
		return nil
	case info.IsDir() && r.o.SmallFiles:
		return r.prepareSmall(path)
	case info.IsDir():
		return r.prepareDirectory(path)
	case info.Mode()&os.ModeDevice != 0:
		return r.prepareDevice(path)
	}
	r.fail("refused " + lib.Fields("target", path, "reason", "not a directory or a device: give a directory to write shint's own files in, or a raw device to read"))
	return nil
}

// device measures one device on its own (the tests' way in).
func (r *run) device(ctx context.Context, path string) bool {
	t := r.prepareDevice(path)
	if t == nil {
		return false
	}
	return r.measure(ctx, []*target{t})
}

// roomFor checks the 10% rule for need bytes of files in dir: how much more the
// run may write there, or -1 after an ERROR line.
func (r *run) roomFor(dir string, need int64) int64 {
	free, total, err := spaceOf(dir)
	if err != nil {
		r.fail("refused " + lib.Fields("target", dir, "reason", "cannot tell how much space is free: "+term.Reason(err)))
		return -1
	}
	room := int64(free) - int64(total)/100*minFreePercent //nolint:gosec // G115: bytes of a filesystem, far below 2^63
	if room < need {
		r.fail("refused " + lib.Fields("target", dir, "reason", fmt.Sprintf("%s of files would leave less than %d%% of the filesystem free (%s free of %s)",
			bytesText(need), minFreePercent, bytesText(int64(free)), bytesText(int64(total))))) //nolint:gosec // G115: bytes of a filesystem, far below 2^63
		return -1
	}
	return room
}

// filesystem names dir's filesystem, with a WARN line when it is in memory or
// ZFS, and a line saying so when it is on another machine.
func (r *run) filesystem(dir string) fsInfo {
	fs := fsTypeOf(dir)
	if w := fsWarning(dir, fs.name); w != "" {
		r.warn(w)
	}
	if fs.network {
		r.line(lib.LevelOK, "network filesystem "+lib.Fields("target", dir, "filesystem", fs.name,
			"note", "this run measures the network filesystem as this machine sees it - the server's storage, its cache and the network between - not a local disk"))
	}
	return fs
}

// prepareDirectory makes shint's own directory inside dir, with one file for
// each job (filled later, by fill).
func (r *run) prepareDirectory(dir string) *target {
	o := r.o
	bs := o.blockSize()
	size := o.Size
	if size == 0 {
		size = DefaultSize
	}
	perJob := size / int64(o.Jobs) / bs * bs
	if perJob < bs {
		r.fail("refused " + lib.Fields("target", dir, "reason", fmt.Sprintf("--size %s is less than one %s block for each of %d jobs", bytesText(size), bytesText(bs), o.Jobs)))
		return nil
	}
	t := &target{path: dir, kind: "directory", align: Alignment, working: perJob * int64(o.Jobs), phases: o.phases(false), direct: true}
	if r.roomFor(dir, t.working) < 0 {
		return nil
	}
	t.fs = r.filesystem(dir)
	if !r.mkdir(t) {
		return nil
	}
	for i := 0; i < o.Jobs; i++ {
		f, d, n, err := openFile(filepath.Join(t.sub, fmt.Sprintf("job%d.dat", i)), true)
		if err != nil {
			r.fail("cannot write " + lib.Fields("target", dir, "error", term.Reason(err)))
			r.cleanup(t)
			return nil
		}
		t.files = append(t.files, f)
		t.jobs = append(t.jobs, job{f: f, length: perJob})
		if !d {
			t.direct, t.note = false, n
		}
	}
	r.start(t, bytesText(t.working))
	return t
}

func (r *run) mkdir(t *target) bool {
	sub, err := os.MkdirTemp(t.path, "shint-disk-")
	if err != nil {
		r.fail("cannot write " + lib.Fields("target", t.path, "error", term.Reason(err)))
		return false
	}
	t.sub = sub
	return true
}

// prepareDevice opens a raw device, as the user running shint: it never asks for privileges.
func (r *run) prepareDevice(path string) *target {
	o := r.o
	if o.Write || o.Mix >= 0 {
		r.fail("refused " + lib.Fields("target", path, "reason", "writing to a raw device is not in this release (#133): shint disk only reads a device - give a directory to measure writes"))
		return nil
	}
	if o.SmallFiles {
		r.fail("refused " + lib.Fields("target", path, "reason", "--smallfiles makes files: give a directory, not a device"))
		return nil
	}
	f, direct, note, err := openFile(path, false)
	if err != nil {
		reason := term.Reason(err)
		if errors.Is(err, os.ErrPermission) {
			reason += " - reading a raw device needs " + devicePrivileges() + "; shint never asks for privileges"
		}
		r.fail("cannot read " + lib.Fields("target", path, "error", reason))
		return nil
	}
	size, logical, err := deviceInfo(f)
	if err != nil || size <= 0 {
		why := "the system does not say"
		if err != nil {
			why = term.Reason(err)
		}
		_ = f.Close()
		r.fail("cannot read " + lib.Fields("target", path, "error", "cannot tell the device's size: "+why))
		return nil
	}
	t := &target{path: path, kind: "device", direct: direct, note: note, align: Alignment, phases: o.phases(true), files: []*os.File{f}}
	bs := o.blockSize()
	if logical > Alignment {
		t.align = int64(logical)
		if bs%t.align != 0 || o.MinBlock%t.align != 0 {
			_ = f.Close()
			r.fail("refused " + lib.Fields("target", path, "reason", fmt.Sprintf("the device's blocks are %d bytes: --bs and --randombs must be multiples of that", logical)))
			return nil
		}
	}
	region := size
	if o.Size > 0 && o.Size < region {
		region = o.Size
	}
	perJob := region / int64(o.Jobs) / bs * bs
	if perJob < bs {
		_ = f.Close()
		r.fail("refused " + lib.Fields("target", path, "reason", fmt.Sprintf("%s is less than one %s block for each of %d jobs", bytesText(region), bytesText(bs), o.Jobs)))
		return nil
	}
	for i := 0; i < o.Jobs; i++ {
		t.jobs = append(t.jobs, job{f: f, base: int64(i) * perJob, length: perJob})
	}
	t.working = perJob * int64(o.Jobs)
	r.start(t, bytesText(t.working))
	return t
}

// start is a target's first line: what will be measured, and how.
func (r *run) start(t *target, working string) {
	io := "direct"
	if !t.direct {
		io = "buffered"
		r.warn(fmt.Sprintf("buffered I/O on %s: %s - every write is followed by fsync, but reads may be answered from memory", t.path, t.note))
	}
	fields := []any{"target", t.path, "kind", t.kind}
	if t.fs.name != "" {
		fields = append(fields, "filesystem", t.fs.name)
	}
	fields = append(fields, "io", io)
	if r.o.SmallFiles {
		fields = append(fields, "file_size", bytesText(t.fileSize), "room", working)
	} else {
		fields = append(fields, "working_set", working, "pattern", r.o.pattern(), "bs", r.o.bsText())
	}
	fields = append(fields, "jobs", r.o.Jobs)
	if r.o.Rate > 0 {
		fields = append(fields, "rate", fmt.Sprintf("%d/s per job", r.o.Rate))
	}
	fields = append(fields, "phases", phaseNames(t.phases), "duration", r.o.Duration)
	if !r.said && len(r.ignored) > 0 { // the run's first start line: what it ignores (#151)
		fields = append(fields, "ignored", strings.Join(r.ignored, ","))
		r.said = true
	}
	r.line(lib.LevelOK, "start "+lib.Fields(fields...))
}

// cleanup closes a target's files and removes shint's own directory, unless --keep.
func (r *run) cleanup(t *target) {
	for _, f := range t.files {
		_ = f.Close()
	}
	t.files = nil
	if t.sub == "" {
		return
	}
	if r.o.Keep {
		r.line(lib.LevelOK, "kept "+lib.Fields("files", t.sub))
		return
	}
	if err := os.RemoveAll(t.sub); err != nil {
		r.fail("cannot remove " + lib.Fields("files", t.sub, "error", term.Reason(err)))
		return
	}
	r.line(lib.LevelOK, "removed "+lib.Fields("files", t.sub))
}

// fillAll fills every directory target's files at once, unmeasured: a read of a
// hole never reaches the disk, and a write that grows a file measures the
// filesystem's allocation too. It reports the targets that are ready.
func (r *run) fillAll(ctx context.Context, ts []*target) []*target {
	ok := make([]bool, len(ts))
	var wg sync.WaitGroup
	for i, t := range ts {
		if t.kind != "directory" || r.o.SmallFiles {
			ok[i] = true
			continue
		}
		wg.Add(1)
		go func() {
			defer wg.Done()
			ok[i] = r.fill(ctx, t)
		}()
	}
	wg.Wait()
	var ready []*target
	for i, t := range ts {
		if ok[i] {
			ready = append(ready, t)
		}
	}
	return ready
}

func (r *run) fill(ctx context.Context, t *target) bool {
	fillStart := time.Now()
	buf := alignedBuffer(fillChunk, Alignment)
	var counter uint64
	for _, j := range t.jobs {
		for off := int64(0); off < j.length; off += fillChunk {
			if ctx.Err() != nil {
				r.fail("interrupted " + lib.Fields("target", t.path, "while", "filling the files"))
				return false
			}
			n := int64(fillChunk)
			if j.length-off < n {
				n = j.length - off
			}
			counter++
			r.pool.fill(buf[:n], off, counter)
			if _, err := j.f.WriteAt(buf[:n], off); err != nil {
				r.fail("write failed " + lib.Fields("target", t.path, "while", "filling the files", "offset", off, "error", term.Reason(err)))
				return false
			}
		}
		if !t.direct {
			if err := j.f.Sync(); err != nil {
				r.fail("write failed " + lib.Fields("target", t.path, "while", "filling the files", "error", term.Reason(err)))
				return false
			}
		}
	}
	r.line(lib.LevelOK, "filled "+lib.Fields("target", t.path, "files", len(t.jobs), "size", bytesText(t.working), "time", time.Since(fillStart).Round(time.Millisecond)))
	return true
}
