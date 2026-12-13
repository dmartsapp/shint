// Package disk is "shint disk" (#85): how a disk performs under sequential and
// random I/O - IOPS, throughput and latency percentiles - through a directory
// (shint's own files, written, read back and removed) or straight from a raw
// device (read only: writing to a device is #133).
//
// The numbers are shint's own: each of its reads and writes timed from the call
// to its return, and the bytes it moved. It never reads the operating system's
// disk counters, which measure at another point (see docs/src/disk.md).
package disk

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math/rand/v2"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

const diskModule = "disk"

// progressInterval is how often a running phase reports how far it got, in text mode.
var progressInterval = 3 * time.Second

// spaceOf is space, swapped in tests for a filesystem of any size.
var spaceOf = space

// fsTypeOf is fsType, swapped in tests for a filesystem of any kind.
var fsTypeOf = fsType

const (
	// Alignment is what every buffer, offset and block size is a multiple of:
	// direct I/O needs the device's logical block size, and 4096 covers both
	// 512-byte and 4K-sector disks. A device reporting a larger one uses that.
	Alignment = 4096
	// DefaultSize is a directory run's working set: the total of its files.
	DefaultSize = 1 << 30
	// DefaultDuration is how long each phase runs.
	DefaultDuration = 10 * time.Second
	// MaxBlockSize bounds --bs: one I/O.
	MaxBlockSize = 64 << 20
	// MaxJobs bounds --jobs: I/Os in flight.
	MaxJobs = 256
	// MaxDuration bounds --duration: an hour a phase.
	MaxDuration = time.Hour
	// minFreePercent is how much of a filesystem a run must leave free.
	minFreePercent = 10
	// fillChunk is the size of the unmeasured writes that fill a directory
	// run's files before it measures anything.
	fillChunk = 1 << 20
)

// Options is what disk is asked to do; main fills it from the flags.
type Options struct {
	Targets    []string
	Sequential bool          // --seq; random otherwise
	Read       bool          // --read
	Write      bool          // --write
	Mix        int           // --mix: the percentage of reads; -1 when not given
	BlockSize  int64         // --bs; 0: 4 KiB random, 1 MiB sequential
	Jobs       int           // --jobs
	Size       int64         // --size: the working set; 0: DefaultSize, or a whole device
	Duration   time.Duration // --duration, of each phase
	Keep       bool          // --keep the directory run's files
}

// Check is the flags' own consistency - a usage error, before anything is opened.
func (o Options) Check() error {
	switch {
	case o.Mix >= 0 && (o.Read || o.Write):
		return errors.New("--mix sets both directions: use it without --read and --write")
	case o.Mix > 100:
		return fmt.Errorf("--mix is the percentage of reads, 0 to 100, got %d", o.Mix)
	case o.Jobs < 1 || o.Jobs > MaxJobs:
		return fmt.Errorf("--jobs must be between 1 and %d, got %d", MaxJobs, o.Jobs)
	case o.BlockSize != 0 && (o.BlockSize < Alignment || o.BlockSize > MaxBlockSize || o.BlockSize%Alignment != 0):
		return fmt.Errorf("--bs must be a multiple of 4K between 4K and 64M (direct I/O needs whole blocks), got %d", o.BlockSize)
	case o.Duration < time.Second || o.Duration > MaxDuration:
		return fmt.Errorf("--duration must be between 1 and %d seconds, got %v", int(MaxDuration/time.Second), o.Duration)
	case o.Size < 0:
		return fmt.Errorf("--size must not be negative")
	}
	return nil
}

func (o Options) blockSize() int64 {
	if o.BlockSize > 0 {
		return o.BlockSize
	}
	if o.Sequential {
		return 1 << 20
	}
	return 4 << 10
}

func (o Options) pattern() string {
	if o.Sequential {
		return "sequential"
	}
	return "random"
}

// phase is one measured stretch of a run: readPercent of its I/Os are reads.
type phase struct {
	name        string // "write", "read" or "mixed"
	readPercent int
}

// phases: a device is read; a directory is written and then read back, unless
// --read, --write or --mix says otherwise.
func (o Options) phases(device bool) []phase {
	switch {
	case device:
		return []phase{{"read", 100}}
	case o.Mix >= 0:
		return []phase{{"mixed", o.Mix}}
	case o.Read && !o.Write:
		return []phase{{"read", 100}}
	case o.Write && !o.Read:
		return []phase{{"write", 0}}
	}
	return []phase{{"write", 0}, {"read", 100}}
}

func phaseNames(ps []phase) string {
	names := make([]string, len(ps))
	for i, p := range ps {
		names[i] = p.name
	}
	return strings.Join(names, ",")
}

// run is one Run's state: what it prints and collects.
type run struct {
	o        Options
	json     bool
	stats    []lib.DiskStats
	warnings []string
	err      string // the first error, the JSON document's
	pool     pool
	fs       fsInfo // the filesystem of the directory being measured; zero for a device
}

func (r *run) line(level, msg string) {
	if !r.json {
		fmt.Println(lib.LogWithLevel(diskModule, level, msg))
	}
}

func (r *run) fail(msg string) {
	if r.err == "" {
		r.err = msg
	}
	r.line(lib.LevelError, msg)
}

func (r *run) warn(msg string) {
	r.warnings = append(r.warnings, msg)
	r.line(lib.LevelWarn, msg)
}

// Run measures each target in turn and reports true when every phase of every
// target ran to the end without an error. Ctrl+C ends the phase running, reports
// what it measured, removes the run's files, and reports false.
func Run(ctx context.Context, o Options, jsonoutput *bool) (ok bool) {
	start := time.Now()
	r := &run{o: o, json: *jsonoutput, pool: newPool()}
	ok = true
	for _, target := range o.Targets {
		if !r.target(ctx, target) {
			ok = false
		}
		if ctx.Err() != nil {
			break
		}
	}
	if r.json {
		end := time.Now()
		devices := devicesOnly(r.stats)
		size := o.Size
		if size == 0 && !devices {
			size = DefaultSize
		}
		settings := &lib.DiskSettings{Pattern: o.pattern(), Phases: phaseNames(o.phases(devices)),
			BlockSizeBytes: o.blockSize(), Jobs: o.Jobs, WorkingSetBytes: size, DurationMs: o.Duration.Milliseconds(), Keep: o.Keep}
		if o.Mix >= 0 && !devices {
			mix := o.Mix
			settings.ReadPercent = &mix
		}
		out := lib.LocalJSONOutput{
			InputParams:    lib.InputParams{Mode: diskModule, Data: strings.Join(o.Targets, ","), Sequential: o.Sequential, Disk: settings},
			ModuleName:     diskModule,
			Stats:          r.stats,
			StartTime:      start.UnixMicro(),
			EndTime:        end.UnixMicro(),
			TotalTimeTaken: end.Sub(start).Microseconds(),
			Error:          r.err,
			Warnings:       r.warnings,
		}
		if out.Stats == nil {
			out.Stats = []lib.DiskStats{}
		}
		js, _ := json.MarshalIndent(out, "", "  ")
		fmt.Println(string(js))
		return ok
	}
	r.line(lib.LevelOK, "done "+lib.Fields("targets", len(o.Targets), "total_time", time.Since(start).Round(time.Millisecond)))
	return ok
}

// devicesOnly: every target measured was a device, so the run's phases were "read".
func devicesOnly(stats []lib.DiskStats) bool {
	for _, s := range stats {
		if s.Kind != "device" {
			return false
		}
	}
	return len(stats) > 0
}

// target measures one directory or device.
func (r *run) target(ctx context.Context, path string) bool {
	if isDevicePath(path) {
		return r.device(ctx, path)
	}
	info, err := os.Stat(path)
	switch {
	case err != nil:
		r.fail("cannot use " + lib.Fields("target", path, "error", term.Reason(err)))
		return false
	case info.IsDir():
		return r.directory(ctx, path)
	case info.Mode()&os.ModeDevice != 0:
		return r.device(ctx, path)
	}
	r.fail("refused " + lib.Fields("target", path, "reason", "not a directory or a device: give a directory to write shint's own files in, or a raw device to read"))
	return false
}

// job is one worker's share of a target: its file and the part of it it works on.
type job struct {
	f            *os.File
	base, length int64
}

// directory measures through the filesystem, in shint's own files.
func (r *run) directory(ctx context.Context, dir string) bool {
	o := r.o
	bs := o.blockSize()
	size := o.Size
	if size == 0 {
		size = DefaultSize
	}
	perJob := size / int64(o.Jobs) / bs * bs
	if perJob < bs {
		r.fail("refused " + lib.Fields("target", dir, "reason", fmt.Sprintf("--size %s is less than one %s block for each of %d jobs", bytesText(size), bytesText(bs), o.Jobs)))
		return false
	}
	working := perJob * int64(o.Jobs)

	free, total, err := spaceOf(dir)
	if err != nil {
		r.fail("refused " + lib.Fields("target", dir, "reason", "cannot tell how much space is free: "+term.Reason(err)))
		return false
	}
	if int64(free)-working < int64(total)/100*minFreePercent {
		r.fail("refused " + lib.Fields("target", dir, "reason", fmt.Sprintf("%s of files would leave less than %d%% of the filesystem free (%s free of %s)",
			bytesText(working), minFreePercent, bytesText(int64(free)), bytesText(int64(total)))))
		return false
	}

	r.fs = fsTypeOf(dir)
	if w := fsWarning(dir, r.fs.name); w != "" {
		r.warn(w)
	}
	if r.fs.network {
		r.line(lib.LevelOK, "network filesystem "+lib.Fields("target", dir, "filesystem", r.fs.name,
			"note", "this run measures the network filesystem as this machine sees it - the server's storage, its cache and the network between - not a local disk"))
	}

	sub, err := os.MkdirTemp(dir, "shint-disk-")
	if err != nil {
		r.fail("cannot write " + lib.Fields("target", dir, "error", term.Reason(err)))
		return false
	}
	var jobs []job
	defer func() {
		for _, j := range jobs {
			_ = j.f.Close()
		}
		if o.Keep {
			r.line(lib.LevelOK, "kept "+lib.Fields("files", sub))
			return
		}
		if err := os.RemoveAll(sub); err != nil {
			r.fail("cannot remove " + lib.Fields("files", sub, "error", term.Reason(err)))
			return
		}
		r.line(lib.LevelOK, "removed "+lib.Fields("files", sub))
	}()

	direct, note := true, ""
	for i := 0; i < o.Jobs; i++ {
		f, d, n, err := openFile(filepath.Join(sub, fmt.Sprintf("job%d.dat", i)), true)
		if err != nil {
			r.fail("cannot write " + lib.Fields("target", dir, "error", term.Reason(err)))
			return false
		}
		jobs = append(jobs, job{f: f, length: perJob})
		if !d {
			direct, note = false, n
		}
	}
	ps := o.phases(false)
	r.start(dir, "directory", direct, note, working, bs, ps)

	// Fill the files before measuring: a read of a hole never reaches the disk,
	// and a write that grows a file measures the filesystem's allocation too.
	fillStart := time.Now()
	if !r.fill(ctx, jobs, direct) {
		return false
	}
	r.line(lib.LevelOK, "filled "+lib.Fields("files", len(jobs), "size", bytesText(working), "time", time.Since(fillStart).Round(time.Millisecond)))

	ok := true
	for _, p := range ps {
		if !r.phase(ctx, dir, "directory", direct, note, p, jobs, working) {
			ok = false
		}
		if ctx.Err() != nil {
			return false
		}
	}
	return ok
}

// device reads a raw device, as the user running shint: it never asks for privileges.
func (r *run) device(ctx context.Context, path string) bool {
	o := r.o
	if o.Write || o.Mix >= 0 {
		r.fail("refused " + lib.Fields("target", path, "reason", "writing to a raw device is not in this release (#133): shint disk only reads a device - give a directory to measure writes"))
		return false
	}
	f, direct, note, err := openFile(path, false)
	if err != nil {
		reason := term.Reason(err)
		if errors.Is(err, os.ErrPermission) {
			reason += " - reading a raw device needs " + devicePrivileges() + "; shint never asks for privileges"
		}
		r.fail("cannot read " + lib.Fields("target", path, "error", reason))
		return false
	}
	defer func() { _ = f.Close() }() // only read: nothing to flush
	size, logical, err := deviceInfo(f)
	if err != nil || size <= 0 {
		why := "the system does not say"
		if err != nil {
			why = term.Reason(err)
		}
		r.fail("cannot read " + lib.Fields("target", path, "error", "cannot tell the device's size: "+why))
		return false
	}
	bs := o.blockSize()
	if logical > Alignment && bs%int64(logical) != 0 {
		r.fail("refused " + lib.Fields("target", path, "reason", fmt.Sprintf("the device's blocks are %d bytes: --bs must be a multiple of that", logical)))
		return false
	}
	region := size
	if o.Size > 0 && o.Size < region {
		region = o.Size
	}
	perJob := region / int64(o.Jobs) / bs * bs
	if perJob < bs {
		r.fail("refused " + lib.Fields("target", path, "reason", fmt.Sprintf("%s is less than one %s block for each of %d jobs", bytesText(region), bytesText(bs), o.Jobs)))
		return false
	}
	jobs := make([]job, o.Jobs)
	for i := range jobs {
		jobs[i] = job{f: f, base: int64(i) * perJob, length: perJob}
	}
	working := perJob * int64(o.Jobs)
	ps := o.phases(true)
	r.fs = fsInfo{}
	r.start(path, "device", direct, note, working, bs, ps)
	return r.phase(ctx, path, "device", direct, note, ps[0], jobs, working)
}

func (r *run) start(target, kind string, direct bool, note string, working, bs int64, ps []phase) {
	io := "direct"
	if !direct {
		io = "buffered"
		r.warn(fmt.Sprintf("buffered I/O on %s: %s - every write is followed by fsync, but reads may be answered from memory", target, note))
	}
	fields := []any{"target", target, "kind", kind}
	if r.fs.name != "" {
		fields = append(fields, "filesystem", r.fs.name)
	}
	fields = append(fields, "io", io, "working_set", bytesText(working),
		"pattern", r.o.pattern(), "bs", bytesText(bs), "jobs", r.o.Jobs, "phases", phaseNames(ps), "duration", r.o.Duration)
	r.line(lib.LevelOK, "start "+lib.Fields(fields...))
}

// fill writes every job's file from start to end, unmeasured.
func (r *run) fill(ctx context.Context, jobs []job, direct bool) bool {
	buf := alignedBuffer(fillChunk, Alignment)
	var counter uint64
	for _, j := range jobs {
		for off := int64(0); off < j.length; off += fillChunk {
			if ctx.Err() != nil {
				r.fail("interrupted " + lib.Fields("while", "filling the files"))
				return false
			}
			n := int64(fillChunk)
			if j.length-off < n {
				n = j.length - off
			}
			counter++
			r.pool.fill(buf[:n], off, counter)
			if _, err := j.f.WriteAt(buf[:n], off); err != nil {
				r.fail("write failed " + lib.Fields("while", "filling the files", "offset", off, "error", term.Reason(err)))
				return false
			}
		}
		if !direct {
			if err := j.f.Sync(); err != nil {
				r.fail("write failed " + lib.Fields("while", "filling the files", "error", term.Reason(err)))
				return false
			}
		}
	}
	return true
}

// worker's results: a histogram per direction, and the first error.
type workerResult struct {
	read, write histogram
	err         error
	errOp       string
	errOffset   int64
}

// phase runs one measured phase on every job at once, for --duration or until
// Ctrl+C, and reports its result lines.
func (r *run) phase(ctx context.Context, target, kind string, direct bool, note string, p phase, jobs []job, working int64) bool {
	bs := r.o.blockSize()
	results := make([]workerResult, len(jobs))
	var ops, moved atomic.Int64
	var stop atomic.Bool
	start := time.Now()
	deadline := start.Add(r.o.Duration)

	var wg sync.WaitGroup
	for i := range jobs {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			r.work(ctx, &results[i], jobs[i], i, p, bs, direct, deadline, &stop, &ops, &moved)
		}(i)
	}

	done := make(chan struct{})
	var progressWG sync.WaitGroup
	if !r.json {
		progressWG.Add(1)
		go func() {
			defer progressWG.Done()
			ticker := time.NewTicker(progressInterval)
			defer ticker.Stop()
			for {
				select {
				case <-done:
					return
				case <-ticker.C:
					if time.Until(deadline) < progressInterval/3 {
						continue // the result line is about to say it
					}
					el := time.Since(start)
					n, b := ops.Load(), moved.Load()
					r.line(lib.LevelOK, "progress "+lib.Fields("phase", p.name, "ops", n, "iops", fmt.Sprintf("%.0f", float64(n)/el.Seconds()),
						"throughput", bytesText(int64(float64(b)/el.Seconds()))+"/s", "elapsed", el.Round(time.Second)))
				}
			}
		}()
	}
	wg.Wait()
	close(done)
	progressWG.Wait()
	elapsed := time.Since(start)

	var read, write histogram
	ok := true
	for _, res := range results {
		read.merge(&res.read)
		write.merge(&res.write)
		if res.err != nil && ok {
			ok = false
			r.fail(res.errOp + " failed " + lib.Fields("target", target, "phase", p.name, "offset", res.errOffset, "error", term.Reason(res.err)))
		}
	}
	interrupted := ctx.Err() != nil
	for _, d := range []struct {
		name string
		h    *histogram
	}{{"read", &read}, {"write", &write}} {
		only := (p.readPercent == 100 && d.name == "read") || (p.readPercent == 0 && d.name == "write")
		if d.h.n == 0 && !only {
			continue // a mixed phase that made none of this direction
		}
		st := r.result(target, kind, direct, note, p, d.name, d.h, bs, working, elapsed, interrupted)
		r.stats = append(r.stats, st)
	}
	if interrupted {
		r.fail("interrupted " + lib.Fields("target", target, "phase", p.name, "time", elapsed.Round(time.Millisecond)))
		return false
	}
	return ok
}

// work is one worker: I/O after I/O on its job until the deadline, Ctrl+C, or an error.
func (r *run) work(ctx context.Context, res *workerResult, j job, id int, p phase, bs int64, direct bool, deadline time.Time,
	stop *atomic.Bool, ops, moved *atomic.Int64) {
	buf := alignedBuffer(int(bs), Alignment)
	rng := rand.New(rand.NewPCG(uint64(time.Now().UnixNano()), uint64(id)))
	blocks := j.length / bs
	cursor := int64(0)
	var counter uint64
	for ctx.Err() == nil && !stop.Load() && time.Now().Before(deadline) {
		var off int64
		if r.o.Sequential {
			off = j.base + cursor*bs
			cursor = (cursor + 1) % blocks
		} else {
			off = j.base + rng.Int64N(blocks)*bs
		}
		reading := p.readPercent >= 100 || (p.readPercent > 0 && rng.IntN(100) < p.readPercent)
		var n int
		var err error
		t0 := time.Now()
		if reading {
			n, err = j.f.ReadAt(buf, off)
		} else {
			counter++
			r.pool.fill(buf, off, counter)
			n, err = j.f.WriteAt(buf, off)
			if err == nil && !direct {
				err = j.f.Sync()
			}
		}
		took := time.Since(t0)
		if err == nil && n != len(buf) {
			err = fmt.Errorf("moved %d of %d bytes", n, len(buf))
		}
		if err != nil {
			if ctx.Err() != nil {
				return // cut short by Ctrl+C: not an error of the disk's
			}
			res.err, res.errOffset = err, off
			res.errOp = map[bool]string{true: "read", false: "write"}[reading]
			stop.Store(true)
			return
		}
		if reading {
			res.read.add(took, n)
		} else {
			res.write.add(took, n)
		}
		ops.Add(1)
		moved.Add(int64(n))
	}
}

func micros(d time.Duration) float64 {
	return float64(d.Nanoseconds()/100) / 10 // µs, to one decimal
}

// result is one direction of a phase: its stats, and its line in text mode.
func (r *run) result(target, kind string, direct bool, note string, p phase, dir string, h *histogram, bs, working int64,
	elapsed time.Duration, interrupted bool) lib.DiskStats {
	io := "direct"
	if !direct {
		io = "buffered"
	}
	secs := elapsed.Seconds()
	st := lib.DiskStats{
		Target: target, Kind: kind, Filesystem: r.fs.name, NetworkFilesystem: r.fs.network, IO: io, IONote: note, Phase: p.name, Direction: dir, Pattern: r.o.pattern(),
		BlockSizeBytes: bs, Jobs: r.o.Jobs, WorkingSetBytes: working, Ops: h.n, Bytes: h.bytes,
		Duration: elapsed.Microseconds(), Interrupted: interrupted,
		Latency: lib.DiskLatency{Min: micros(h.min), Avg: micros(h.avg()), P50: micros(h.percentile(0.50)), P90: micros(h.percentile(0.90)),
			P99: micros(h.percentile(0.99)), P999: micros(h.percentile(0.999)), Max: micros(h.max)},
	}
	if secs > 0 {
		st.IOPS = float64(int64(float64(h.n)/secs*10)) / 10
		st.BytesPerSecond = float64(int64(float64(h.bytes) / secs))
	}
	what := dir
	if p.name == "mixed" {
		what = fmt.Sprintf("%s (mixed, %d%% reads)", dir, p.readPercent)
	}
	r.line(lib.LevelOK, what+" "+lib.Fields("target", target, "io", io, "pattern", r.o.pattern(), "bs", bytesText(bs), "jobs", r.o.Jobs,
		"ops", h.n, "iops", fmt.Sprintf("%.1f", st.IOPS), "throughput", bytesText(int64(st.BytesPerSecond))+"/s",
		"p50", durText(h.percentile(0.50)), "p90", durText(h.percentile(0.90)), "p99", durText(h.percentile(0.99)),
		"p99.9", durText(h.percentile(0.999)), "max", durText(h.max), "time", elapsed.Round(time.Millisecond)))
	return st
}

// durText rounds a latency to three significant figures or so: 72.3µs, 1.21ms.
func durText(d time.Duration) string {
	switch {
	case d < time.Microsecond:
		return d.String()
	case d < time.Millisecond:
		return d.Round(100 * time.Nanosecond).String()
	case d < time.Second:
		return d.Round(10 * time.Microsecond).String()
	}
	return d.Round(time.Millisecond).String()
}

// bytesText is a size in binary units: 4KiB, 1GiB, 48.2MiB.
func bytesText(n int64) string {
	const unit = 1024
	if n < unit {
		return fmt.Sprintf("%dB", n)
	}
	v, suffix := float64(n), ""
	for _, s := range []string{"KiB", "MiB", "GiB", "TiB"} {
		v /= unit
		suffix = s
		if v < unit {
			break
		}
	}
	if v == float64(int64(v)) {
		return fmt.Sprintf("%d%s", int64(v), suffix)
	}
	return fmt.Sprintf("%.1f%s", v, suffix)
}

func nonNegative(v int64) uint64 {
	if v < 0 {
		return 0
	}
	return uint64(v)
}

// fsWarning is what a run on a filesystem of type fs should be read with, or "".
func fsWarning(dir, fs string) string {
	switch {
	case inMemoryFS(fs):
		return fmt.Sprintf("%s is on %s, a filesystem in memory: these are memory's numbers, not a disk's - give a directory on the disk to measure", dir, fs)
	case strings.EqualFold(fs, "zfs"):
		return fmt.Sprintf("%s is on ZFS, which may answer reads from its own cache (the ARC) even with direct I/O - always before OpenZFS 2.3, and for I/O smaller than the dataset's recordsize after it: use a --size larger than the machine's memory, or a --bs of the recordsize", dir)
	}
	return ""
}

// devicePrivileges is who may read a raw device on this system, for the
// message when it cannot be opened.
func devicePrivileges() string {
	switch runtime.GOOS {
	case "linux", "android":
		return "root, or the disk group"
	case "freebsd", "netbsd", "openbsd", "dragonfly":
		return "root, or the operator group"
	case "windows":
		return "an elevated (Administrator) prompt"
	}
	return "root"
}
