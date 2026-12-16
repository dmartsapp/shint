package disk

import (
	"context"
	"fmt"
	"math/rand/v2"
	"sort"
	"sync"
	"sync/atomic"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

// measure fills the targets' files, runs each phase on every target that has it
// - all of them at the same time - and cleans up. It reports true when every
// phase of every target ran to the end without an error.
func (r *run) measure(ctx context.Context, ts []*target) bool {
	defer func() {
		for _, t := range ts {
			r.cleanup(t)
		}
	}()
	ready := r.fillAll(ctx, ts)
	ok := len(ready) == len(ts)
	for _, p := range phaseOrder(ready) {
		if ctx.Err() != nil {
			return false
		}
		var in []*target
		for _, t := range ready {
			if t.has(p) {
				in = append(in, t)
			}
		}
		if !r.phase(ctx, p, in) {
			ok = false
		}
	}
	return ok && ctx.Err() == nil
}

// phaseOrder is every phase of the targets, once each: writes before reads, so
// that a device read alongside a directory runs with the directory's read.
func phaseOrder(ts []*target) []phase {
	rank := map[string]int{"write": 0, "create": 0, "mixed": 1, "read": 2, "delete": 3}
	var ps []phase
	for _, t := range ts {
		for _, p := range t.phases {
			if !contains(ps, p) {
				ps = append(ps, p)
			}
		}
	}
	sort.SliceStable(ps, func(i, j int) bool { return rank[ps[i].name] < rank[ps[j].name] })
	return ps
}

func contains(ps []phase, p phase) bool {
	for _, q := range ps {
		if q == p {
			return true
		}
	}
	return false
}

// worker's results: a histogram per direction, the first error, and when it stopped.
type workerResult struct {
	read, write histogram
	err         error
	errOp       string
	errOffset   int64
	errFile     string
	end         time.Time
}

// worker is one job's goroutine in one phase.
type worker struct {
	r          *run
	ctx        context.Context
	res        *workerResult
	t          *target
	j          *job
	id         int
	p          phase
	deadline   time.Time
	stop       *atomic.Bool // the target had an error: its other jobs stop too
	ops, moved *atomic.Int64
}

func (w *worker) going() bool {
	return w.ctx.Err() == nil && !w.stop.Load() && time.Now().Before(w.deadline)
}

// failed records the worker's error, unless Ctrl+C cut the I/O short.
func (w *worker) failed(op string, off int64, file string, err error) {
	if w.ctx.Err() != nil {
		return // cut short by Ctrl+C: not an error of the disk's
	}
	w.res.err, w.res.errOp, w.res.errOffset, w.res.errFile = err, op, off, file
	w.stop.Store(true)
}

// phase runs one measured phase on every job of every target at once, for
// --duration or until Ctrl+C, and reports its result lines: one for each target,
// and with more than one target their total.
func (r *run) phase(ctx context.Context, p phase, ts []*target) bool {
	results := make([][]workerResult, len(ts))
	stops := make([]atomic.Bool, len(ts))
	var ops, moved atomic.Int64
	start := time.Now()
	deadline := start.Add(r.o.Duration)

	var wg sync.WaitGroup
	for ti, t := range ts {
		results[ti] = make([]workerResult, len(t.jobs))
		for i := range t.jobs {
			wg.Add(1)
			go func() {
				defer wg.Done()
				w := &worker{r: r, ctx: ctx, res: &results[ti][i], t: t, j: &t.jobs[i], id: i, p: p, deadline: deadline,
					stop: &stops[ti], ops: &ops, moved: &moved}
				if p.small {
					w.files()
				} else {
					w.io()
				}
				w.res.end = time.Now()
			}()
		}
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
					what, rate := "ops", "iops"
					if p.small {
						what, rate = "files", "files_per_s"
					}
					r.line(lib.LevelOK, "progress "+lib.Fields("phase", p.name, "targets", len(ts), what, n, rate, fmt.Sprintf("%.0f", float64(n)/el.Seconds()),
						"throughput", bytesText(int64(float64(b)/el.Seconds()))+"/s", "elapsed", el.Round(time.Second)))
				}
			}
		}()
	}
	wg.Wait()
	close(done)
	progressWG.Wait()
	elapsed := time.Since(start)
	interrupted := ctx.Err() != nil

	ok := true
	var allRead, allWrite histogram
	total := about{target: "total", kind: "total", targets: len(ts)}
	for ti, t := range ts {
		var read, write histogram
		var end time.Time
		reported := false
		for _, res := range results[ti] {
			read.merge(&res.read)
			write.merge(&res.write)
			if res.end.After(end) {
				end = res.end
			}
			if res.err != nil && !reported {
				reported, ok = true, false
				where := []any{"target", t.path, "phase", p.name}
				if res.errFile != "" {
					where = append(where, "file", res.errFile)
				} else {
					where = append(where, "offset", res.errOffset)
				}
				r.fail(res.errOp + " failed " + lib.Fields(append(where, "error", term.Reason(res.err))...))
			}
		}
		if p.name == "create" && t.full.Load() {
			r.warn(fmt.Sprintf("stopped creating files in %s before the end of the phase: %s more would leave less than %d%% of the filesystem free", t.path, bytesText(t.fileSize), minFreePercent))
		}
		a := t.about(r.o)
		r.results(a, p, &read, &write, end.Sub(start), interrupted)
		allRead.merge(&read)
		allWrite.merge(&write)
		total.jobs += a.jobs
		total.working += a.working
		switch {
		case ti == 0:
			total.io = a.io
		case total.io != a.io:
			total.io = "direct+buffered"
		}
	}
	if len(ts) > 1 {
		r.results(total, p, &allRead, &allWrite, elapsed, interrupted)
	}
	if interrupted {
		r.fail("interrupted " + lib.Fields("phase", p.name, "time", elapsed.Round(time.Millisecond)))
		return false
	}
	return ok
}

// pacer spaces a job's I/Os --rate a second apart. A job that falls behind
// carries on from where it is: it does not burst to catch up.
type pacer struct {
	every time.Duration
	next  time.Time
}

func newPacer(rate int) pacer {
	if rate <= 0 {
		return pacer{}
	}
	return pacer{every: time.Second / time.Duration(rate)}
}

// wait sleeps until the next I/O is due: false when Ctrl+C or the end of the
// phase comes first.
func (p *pacer) wait(ctx context.Context, deadline time.Time) bool {
	if p.every == 0 {
		return true
	}
	now := time.Now()
	if p.next.After(now) {
		if !p.next.Before(deadline) {
			return false
		}
		t := time.NewTimer(p.next.Sub(now))
		select {
		case <-ctx.Done():
			t.Stop()
			return false
		case <-t.C:
		}
		now = p.next
	}
	p.next = now.Add(p.every)
	return true
}

// io is one worker of a block phase: I/O after I/O on its share of the target
// until the deadline, Ctrl+C, or an error.
func (w *worker) io() {
	o, t, j := w.r.o, w.t, w.j
	maxBS := o.blockSize()
	buf := alignedBuffer(int(maxBS), Alignment)
	rng := rand.New(rand.NewPCG(uint64(time.Now().UnixNano()), uint64(w.id))) //nolint:gosec // G404, G115: where the next I/O goes, not a secret
	pace := newPacer(o.Rate)
	var cursor int64
	var counter uint64
	for w.going() {
		if !pace.wait(w.ctx, w.deadline) {
			return
		}
		bs := maxBS
		if o.MaxBlock > 0 {
			bs = o.MinBlock + rng.Int64N((o.MaxBlock-o.MinBlock)/t.align+1)*t.align
		}
		var off int64
		switch {
		case o.Sequential:
			if cursor+bs > j.length {
				cursor = 0
			}
			off = j.base + cursor
			cursor += bs
		case o.MaxBlock > 0:
			off = j.base + rng.Int64N((j.length-bs)/t.align+1)*t.align
		default:
			off = j.base + rng.Int64N(j.length/bs)*bs
		}
		b := buf[:bs]
		reading := w.p.readPercent >= 100 || (w.p.readPercent > 0 && rng.IntN(100) < w.p.readPercent)
		var n int
		var err error
		t0 := clock.Now()
		if reading {
			n, err = j.f.ReadAt(b, off)
		} else {
			counter++
			w.r.pool.fill(b, off, counter)
			n, err = j.f.WriteAt(b, off)
			if err == nil && !t.direct {
				err = j.f.Sync()
			}
		}
		took := clock.Since(t0)
		if err == nil && n != len(b) {
			err = fmt.Errorf("moved %d of %d bytes", n, len(b))
		}
		if err != nil {
			w.failed(map[bool]string{true: "read", false: "write"}[reading], off, "", err)
			return
		}
		if reading {
			w.res.read.add(took, n)
		} else {
			w.res.write.add(took, n)
		}
		w.ops.Add(1)
		w.moved.Add(int64(n))
	}
}

// about is what a result line says of where it was measured: a target, or the
// total of several.
type about struct {
	target, kind string
	fs           fsInfo
	io, note     string
	jobs         int
	working      int64
	targets      int
	fileSize     int64
}

func (t *target) about(o Options) about {
	io := "direct"
	if !t.direct {
		io = "buffered"
	}
	return about{target: t.path, kind: t.kind, fs: t.fs, io: io, note: t.note, jobs: len(t.jobs), working: t.working, fileSize: t.fileSize}
}

func micros(d time.Duration) float64 {
	return float64(d.Nanoseconds()/100) / 10 // µs, to one decimal
}

// results reports a phase's result on one target, or the total: a line and
// stats for each direction it made (a mixed phase two), or with --smallfiles
// one for the phase.
func (r *run) results(a about, p phase, read, write *histogram, elapsed time.Duration, interrupted bool) {
	if p.small {
		h, dir := write, "write"
		switch p.name {
		case "read":
			h, dir = read, "read"
		case "delete":
			dir = "delete"
		}
		r.result(a, p, dir, h, elapsed, interrupted)
		return
	}
	for _, d := range []struct {
		name string
		h    *histogram
	}{{"read", read}, {"write", write}} {
		only := (p.readPercent == 100 && d.name == "read") || (p.readPercent == 0 && d.name == "write")
		if d.h.n == 0 && !only {
			continue // a mixed phase that made none of this direction
		}
		r.result(a, p, d.name, d.h, elapsed, interrupted)
	}
}

// result is one direction of a phase: its stats, and its line in text mode.
func (r *run) result(a about, p phase, dir string, h *histogram, elapsed time.Duration, interrupted bool) {
	o := r.o
	secs := elapsed.Seconds()
	st := lib.DiskStats{
		Target: a.target, Kind: a.kind, Targets: a.targets, Filesystem: a.fs.name, NetworkFilesystem: a.fs.network, IO: a.io, IONote: a.note,
		Phase: p.name, Direction: dir, Pattern: o.pattern(), RatePerJob: o.Rate,
		Jobs: a.jobs, WorkingSetBytes: a.working, Ops: h.n, Bytes: h.bytes,
		Duration: elapsed.Microseconds(), Interrupted: interrupted,
		Latency: lib.DiskLatency{Min: micros(h.min), Avg: micros(h.avg()), P50: micros(h.percentile(0.50)), P90: micros(h.percentile(0.90)),
			P99: micros(h.percentile(0.99)), P999: micros(h.percentile(0.999)), Max: micros(h.max)},
	}
	switch {
	case p.small:
		st.FileSizeBytes = o.fileSize()
	case o.MaxBlock > 0:
		st.BlockSizeMinBytes, st.BlockSizeMaxBytes = o.MinBlock, o.MaxBlock
	default:
		st.BlockSizeBytes = o.blockSize()
	}
	if secs > 0 {
		st.IOPS = float64(int64(float64(h.n)/secs*10)) / 10
		st.BytesPerSecond = float64(int64(float64(h.bytes) / secs))
	}
	r.mu.Lock()
	r.stats = append(r.stats, st)
	r.mu.Unlock()

	what := dir
	switch {
	case p.small:
		what = p.name
	case p.name == "mixed":
		what = fmt.Sprintf("%s (mixed, %d%% reads)", dir, p.readPercent)
	}
	fields := []any{"target", a.target}
	if a.targets > 0 {
		fields = append(fields, "targets", a.targets)
	}
	fields = append(fields, "io", a.io)
	if p.small {
		fields = append(fields, "file_size", bytesText(o.fileSize()), "jobs", a.jobs, "files", h.n, "files_per_s", fmt.Sprintf("%.1f", st.IOPS))
	} else {
		fields = append(fields, "pattern", o.pattern(), "bs", o.bsText(), "jobs", a.jobs, "ops", h.n, "iops", fmt.Sprintf("%.1f", st.IOPS))
	}
	if dir != "delete" {
		fields = append(fields, "throughput", bytesText(int64(st.BytesPerSecond))+"/s")
	}
	fields = append(fields, "p50", durText(h.percentile(0.50)), "p90", durText(h.percentile(0.90)), "p99", durText(h.percentile(0.99)),
		"p99.9", durText(h.percentile(0.999)), "max", durText(h.max), "time", elapsed.Round(time.Millisecond))
	r.line(lib.LevelOK, what+" "+lib.Fields(fields...))
}
