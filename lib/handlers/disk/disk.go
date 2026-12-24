// Package disk is "shint disk" (#85): how a disk performs under sequential and
// random I/O - IOPS, throughput and latency percentiles - through a directory
// (shint's own files, written, read back and removed) or straight from a raw
// device (read only: writing to a device is #133). Several directories and
// devices are measured at the same time, each with its own --jobs.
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
	"runtime"
	"strings"
	"sync"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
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
	// DefaultSize is a directory's working set: the total of its files.
	DefaultSize = 1 << 30
	// DefaultSmallFile is a file's size with --smallfiles when --size is not given.
	DefaultSmallFile = 4 << 10
	// MaxSmallFile bounds --size with --smallfiles: past it a file is not small.
	MaxSmallFile = 1 << 20
	// DefaultDuration is how long each phase runs.
	DefaultDuration = 10 * time.Second
	// MaxBlockSize bounds --bs and --randombs: one I/O.
	MaxBlockSize = 64 << 20
	// MaxJobs bounds --jobs: I/Os in flight in each directory or device.
	MaxJobs = 256
	// MaxRate bounds --rate: I/Os a second for each job.
	MaxRate = 1_000_000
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
	MinBlock   int64         // --randombs MIN-MAX: each I/O's size picked at random between
	MaxBlock   int64         // the two, in 4K steps; both 0 without it
	Jobs       int           // --jobs, in each target
	Rate       int           // --rate: I/Os (files with --smallfiles) a second for each job; 0: as fast as it goes
	SmallFiles bool          // --smallfiles: create, read and delete small files
	Size       int64         // --size: each target's working set (0: DefaultSize, or a whole device); a file's size with --smallfiles
	Duration   time.Duration // --duration, of each phase
	Keep       bool          // --keep the directory run's files
	// Ignored is the shared switches set on the command line that disk does not
	// use (all but --json), as main found them; Run adds its own that did
	// nothing in this run (--keep when every target is a device). The first line
	// names them as ignored=..., the JSON as "params_ignored" (#151).
	Ignored []string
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
	case o.MaxBlock > 0 && o.BlockSize != 0:
		return errors.New("--bs and --randombs cannot be used together: --bs is one size for every I/O, --randombs a range to pick from")
	case (o.MinBlock != 0 || o.MaxBlock != 0) && (o.MinBlock < Alignment || o.MaxBlock > MaxBlockSize || o.MinBlock > o.MaxBlock ||
		o.MinBlock%Alignment != 0 || o.MaxBlock%Alignment != 0):
		return fmt.Errorf("--randombs is MIN-MAX, such as 4K-64K: both multiples of 4K between 4K and 64M, MIN no more than MAX, got %d-%d", o.MinBlock, o.MaxBlock)
	case o.Rate < 0 || o.Rate > MaxRate:
		return fmt.Errorf("--rate is I/Os a second for each job, 1 to %d (0: as fast as it goes), got %d", MaxRate, o.Rate)
	case o.SmallFiles && (o.Read || o.Write || o.Mix >= 0):
		return errors.New("--smallfiles has its own phases (create, read, delete): use it without --read, --write and --mix")
	case o.SmallFiles && (o.BlockSize != 0 || o.MaxBlock != 0):
		return errors.New("--smallfiles writes and reads each file whole: give a file's size with --size, not --bs or --randombs")
	case o.SmallFiles && o.Size > MaxSmallFile:
		return fmt.Errorf("--smallfiles makes small files: --size is a file's size, up to 1M, got %s", bytesText(o.Size))
	case o.Duration < time.Second || o.Duration > MaxDuration:
		return fmt.Errorf("--duration must be between 1 and %d seconds, got %v", int(MaxDuration/time.Second), o.Duration)
	case o.Size < 0:
		return fmt.Errorf("--size must not be negative")
	}
	return nil
}

// blockSize is one I/O's size, or with --randombs the largest: what buffers and
// each job's share are sized by.
func (o Options) blockSize() int64 {
	switch {
	case o.MaxBlock > 0:
		return o.MaxBlock
	case o.BlockSize > 0:
		return o.BlockSize
	case o.Sequential:
		return 1 << 20
	}
	return 4 << 10
}

// bsText is the block size as a line says it: 4KiB, or 4KiB-64KiB with --randombs.
func (o Options) bsText() string {
	if o.MaxBlock > 0 {
		return bytesText(o.MinBlock) + "-" + bytesText(o.MaxBlock)
	}
	return bytesText(o.blockSize())
}

// fileSize is a file's size with --smallfiles.
func (o Options) fileSize() int64 {
	if o.Size > 0 {
		return o.Size
	}
	return DefaultSmallFile
}

func (o Options) pattern() string {
	if o.Sequential {
		return "sequential"
	}
	return "random"
}

// phase is one measured stretch of a run: readPercent of its I/Os are reads.
// A small-file phase (create, read or delete) works on whole files instead.
type phase struct {
	name        string // "write", "read", "mixed"; "create", "read", "delete" with --smallfiles
	readPercent int
	small       bool
}

// phases: a device is read; a directory is written and then read back, unless
// --read, --write or --mix says otherwise; --smallfiles creates, reads and
// deletes files (--keep leaves them, so it does not delete).
func (o Options) phases(device bool) []phase {
	switch {
	case device:
		return []phase{{name: "read", readPercent: 100}}
	case o.SmallFiles && o.Keep:
		return []phase{{"create", 0, true}, {"read", 100, true}}
	case o.SmallFiles:
		return []phase{{"create", 0, true}, {"read", 100, true}, {"delete", 0, true}}
	case o.Mix >= 0:
		return []phase{{name: "mixed", readPercent: o.Mix}}
	case o.Read && !o.Write:
		return []phase{{name: "read", readPercent: 100}}
	case o.Write && !o.Read:
		return []phase{{name: "write"}}
	}
	return []phase{{name: "write"}, {name: "read", readPercent: 100}}
}

func phaseNames(ps []phase) string {
	names := make([]string, len(ps))
	for i, p := range ps {
		names[i] = p.name
	}
	return strings.Join(names, ",")
}

// run is one Run's state: what it prints and collects. Its methods may be
// called from the goroutines that fill several targets at once.
type run struct {
	o        Options
	json     bool
	mu       sync.Mutex
	stats    []lib.DiskStats
	warnings []string
	err      string // the first error, the JSON document's
	pool     pool
	// ignored is the switches that did nothing (Options.Ignored, and --keep with
	// only devices); said is set once the first start line has named them.
	ignored []string
	said    bool
}

func (r *run) line(level, msg string) {
	if !r.json {
		fmt.Println(lib.LogWithLevel(diskModule, level, msg))
	}
}

func (r *run) fail(msg string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.err == "" {
		r.err = msg
	}
	r.line(lib.LevelError, msg)
}

func (r *run) warn(msg string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.warnings = append(r.warnings, msg)
	r.line(lib.LevelWarn, msg)
}

// Run measures every target at the same time - each phase starts on all of
// them together and runs for --duration - and reports true when every phase of
// every target ran to the end without an error. A target that cannot be used is
// reported and the others still run. Ctrl+C ends the phase running, reports what
// it measured, removes the run's files, and reports false.
func Run(ctx context.Context, o Options, jsonoutput *bool) (ok bool) {
	start := time.Now()
	r := &run{o: o, json: *jsonoutput, pool: newPool(), ignored: ignored(o)}
	ok = true
	var ts []*target
	for _, path := range o.Targets {
		if ctx.Err() != nil {
			break
		}
		t := r.prepare(path)
		if t == nil {
			ok = false
			continue
		}
		ts = append(ts, t)
	}
	if ctx.Err() == nil && len(ts) > 0 && !r.measure(ctx, ts) {
		ok = false
	}
	if ctx.Err() != nil {
		ok = false
	}
	if r.json {
		r.printJSON(start, ts)
		return ok
	}
	fields := []any{"targets", len(o.Targets), "total_time", time.Since(start).Round(time.Millisecond)}
	if !r.said && len(r.ignored) > 0 { // no target started: the done line says it instead
		fields = append(fields, "ignored", strings.Join(r.ignored, ","))
	}
	r.line(lib.LevelOK, "done "+lib.Fields(fields...))
	return ok
}

// ignored is what a run says it ignored: the shared switches main found, and
// --keep when every target is a device - a device has no files to keep. With a
// directory among the targets --keep does keep that directory's files, so it
// is not ignored.
func ignored(o Options) []string {
	out := append([]string(nil), o.Ignored...)
	if o.Keep && !o.SmallFiles && len(o.Targets) > 0 {
		for _, path := range o.Targets {
			if !isDevice(path) {
				return out
			}
		}
		out = append(out, "--keep")
	}
	return out
}

func (r *run) printJSON(start time.Time, ts []*target) {
	o := r.o
	end := time.Now()
	devices := len(ts) > 0
	for _, t := range ts {
		if t.kind != "device" {
			devices = false
		}
	}
	size := o.Size
	if size == 0 && !devices {
		size = DefaultSize
	}
	settings := &lib.DiskSettings{Pattern: o.pattern(), Phases: phaseNames(o.phases(devices)),
		BlockSizeBytes: o.blockSize(), Jobs: o.Jobs, WorkingSetBytes: size, DurationMs: o.Duration.Milliseconds(), Keep: o.Keep,
		BlockSizeMinBytes: o.MinBlock, BlockSizeMaxBytes: o.MaxBlock, RatePerJob: o.Rate, SmallFiles: o.SmallFiles}
	if o.MaxBlock > 0 {
		settings.BlockSizeBytes = 0
	}
	if o.SmallFiles {
		settings.BlockSizeBytes, settings.WorkingSetBytes, settings.FileSizeBytes = 0, 0, o.fileSize()
	}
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
		ParamsIgnored:  r.ignored,
	}
	if out.Stats == nil {
		out.Stats = []lib.DiskStats{}
	}
	js, _ := json.MarshalIndent(out, "", "  ")
	fmt.Println(string(js))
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
