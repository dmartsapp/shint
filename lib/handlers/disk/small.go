package disk

import (
	"fmt"
	"math/rand/v2"
	"os"
	"path/filepath"
	"strconv"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

// --smallfiles: what a mail spool, a build tree or a package cache does to a
// disk - many files, each made, written whole and closed. Three phases, each
// timed per file: create (open new, write, fsync, close), read (open, read whole,
// close) and delete (unlink). The numbers are files a second; latency is the
// whole file's.

// prepareSmall makes shint's own directory inside dir, with one directory for
// each job's files.
func (r *run) prepareSmall(dir string) *target {
	o := r.o
	t := &target{path: dir, kind: "directory", align: Alignment, phases: o.phases(false), fileSize: o.fileSize(), direct: true}
	room := r.roomFor(dir, onDisk(t.fileSize)*int64(o.Jobs))
	if room < 0 {
		return nil
	}
	t.budget = room
	t.fs = r.filesystem(dir)
	if !r.mkdir(t) {
		return nil
	}
	for i := 0; i < o.Jobs; i++ {
		jd := filepath.Join(t.sub, fmt.Sprintf("job%d", i))
		if err := os.Mkdir(jd, 0o700); err != nil {
			r.fail("cannot write " + lib.Fields("target", dir, "error", term.Reason(err)))
			r.cleanup(t)
			return nil
		}
		t.jobs = append(t.jobs, job{dir: jd})
	}
	// Direct I/O needs whole blocks: a file of another size is written buffered,
	// as most programs write small files.
	if t.fileSize%Alignment != 0 {
		t.direct, t.note = false, fmt.Sprintf("--size %s is not a multiple of 4K, which direct I/O needs", bytesText(t.fileSize))
	} else {
		probe := filepath.Join(t.sub, "probe")
		f, d, n, err := openFile(probe, true)
		if err != nil {
			r.fail("cannot write " + lib.Fields("target", dir, "error", term.Reason(err)))
			r.cleanup(t)
			return nil
		}
		_ = f.Close()
		_ = os.Remove(probe)
		t.direct, t.note = d, n
	}
	r.start(t, bytesText(room))
	return t
}

// onDisk is what a file of size bytes takes at least: whole 4K blocks.
func onDisk(size int64) int64 {
	return (size + Alignment - 1) / Alignment * Alignment
}

func (j *job) file(i int64) string {
	return filepath.Join(j.dir, strconv.FormatInt(i, 10))
}

// create opens a new file for writing: direct when the target is.
func (t *target) create(name string) (*os.File, error) {
	if t.direct {
		f, _, _, err := openFile(name, true)
		return f, err
	}
	return os.OpenFile(name, os.O_RDWR|os.O_CREATE|os.O_EXCL, 0o600) //nolint:gosec // G304: a file of the run's own, in the target the user named
}

func (t *target) open(name string) (*os.File, error) {
	if t.direct {
		f, _, _, err := openFile(name, false)
		return f, err
	}
	return os.Open(name) //nolint:gosec // G304: a file of the run's own, in the target the user named
}

// files is one worker of a small-file phase: file after file in its own
// directory until the deadline, Ctrl+C, or an error; create also stops when the
// next file would break the 10% rule, and delete when its files are gone.
func (w *worker) files() {
	t, j := w.t, w.j
	size := int(t.fileSize)
	buf := alignedBuffer(size, Alignment)
	rng := rand.New(rand.NewPCG(uint64(time.Now().UnixNano()), uint64(w.id))) //nolint:gosec // G404, G115: which file is next, not a secret
	pace := newPacer(w.r.o.Rate)
	var cursor int64
	for w.going() {
		var name string
		switch w.p.name {
		case "create":
			if t.used.Add(onDisk(t.fileSize)) > t.budget {
				t.full.Store(true)
				return
			}
			name = j.file(j.created)
		case "read":
			if j.created == 0 {
				return
			}
			i := rng.Int64N(j.created)
			if w.r.o.Sequential {
				i, cursor = cursor, (cursor+1)%j.created
			}
			name = j.file(i)
		case "delete":
			if j.deleted >= j.created {
				return
			}
			name = j.file(j.deleted)
		}
		if !pace.wait(w.ctx, w.deadline) {
			return
		}
		t0 := clock.Now()
		n, err := w.one(name, buf)
		took := clock.Since(t0)
		if err != nil {
			w.failed(w.p.name, 0, name, err)
			return
		}
		switch w.p.name {
		case "create":
			j.created++
			w.res.write.add(took, n)
		case "read":
			w.res.read.add(took, n)
		case "delete":
			j.deleted++
			w.res.write.add(took, 0)
		}
		w.ops.Add(1)
		w.moved.Add(int64(n))
	}
}

// one is one file's work in the phase: what is timed.
func (w *worker) one(name string, buf []byte) (int, error) {
	switch w.p.name {
	case "delete":
		return 0, os.Remove(name)
	case "read":
		f, err := w.t.open(name)
		if err != nil {
			return 0, err
		}
		n, err := f.ReadAt(buf, 0)
		if cerr := f.Close(); err == nil {
			err = cerr
		}
		if err == nil && n != len(buf) {
			err = fmt.Errorf("read %d of %d bytes", n, len(buf))
		}
		return n, err
	}
	f, err := w.t.create(name)
	if err != nil {
		return 0, err
	}
	w.r.pool.fill(buf, 0, uint64(w.j.created+1)<<8|uint64(w.id)) //nolint:gosec // G115: counters, not negative
	n, err := f.WriteAt(buf, 0)
	if err == nil {
		err = f.Sync() // a file is made when it is on the disk
	}
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	if err == nil && n != len(buf) {
		err = fmt.Errorf("wrote %d of %d bytes", n, len(buf))
	}
	return n, err
}
