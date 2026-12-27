package disk

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

func TestSeveralTargetsAreMeasuredTogether(t *testing.T) {
	a, b := t.TempDir(), t.TempDir()
	doc, stats, ok := runJSON(t, context.Background(), quick(a, b))
	if !ok || doc.Error != "" {
		t.Fatalf("ok %v error %q", ok, doc.Error)
	}
	want := []string{"write " + a, "write " + b, "write total", "read " + a, "read " + b, "read total"}
	if len(stats) != len(want) {
		t.Fatalf("stats %+v", stats)
	}
	for i, s := range stats {
		if got := s.Phase + " " + s.Target; got != want[i] {
			t.Errorf("stat %d is %q, want %q", i, got, want[i])
		}
	}
	for _, total := range []int{2, 5} {
		tot, one, two := stats[total], stats[total-2], stats[total-1]
		if tot.Kind != "total" || tot.Targets != 2 || tot.Jobs != 4 || tot.WorkingSetBytes != 2<<20 || tot.Ops != one.Ops+two.Ops || tot.Bytes != one.Bytes+two.Bytes {
			t.Errorf("total %+v of %+v and %+v", tot, one, two)
		}
		if one.Targets != 0 || one.Jobs != 2 || one.WorkingSetBytes != 1<<20 {
			t.Errorf("--jobs and --size are each target's: %+v", one)
		}
	}
	// at the same time: the two targets' phases overlap, so the run takes about
	// two phases, not four
	if took := time.Duration(doc.TotalTimeTaken) * time.Microsecond; took > 3*150*time.Millisecond+time.Second {
		t.Errorf("took %v: measured one after another?", took)
	}
	for _, d := range []string{a, b} {
		if left, _ := os.ReadDir(d); len(left) != 0 {
			t.Errorf("left behind in %s: %v", d, left)
		}
	}
}

func TestATargetThatCannotBeUsedLeavesTheOthersRunning(t *testing.T) {
	good := t.TempDir()
	doc, stats, ok := runJSON(t, context.Background(), quick(good, filepath.Join(t.TempDir(), "missing")))
	if ok || !strings.Contains(doc.Error, "cannot use") {
		t.Errorf("ok %v error %q", ok, doc.Error)
	}
	if len(stats) != 2 || stats[0].Target != good || stats[1].Target != good {
		t.Errorf("the good one is still measured, with no total: %+v", stats)
	}
}

func TestADeviceIsReadWithADirectorysReadPhase(t *testing.T) {
	ts := []*target{
		{path: "dir", phases: (Options{Mix: -1}).phases(false)},
		{path: "dev", phases: (Options{Mix: -1}).phases(true)},
	}
	if got := phaseNames(phaseOrder(ts)); got != "write,read" {
		t.Errorf("phase order %s", got)
	}
	ts[0], ts[1] = ts[1], ts[0]
	if got := phaseNames(phaseOrder(ts)); got != "write,read" {
		t.Errorf("a device first still reads with the directory's read: %s", got)
	}
}

func TestRateIsPaced(t *testing.T) {
	o := quick(t.TempDir())
	// A rate slow enough for a slow disk: a job that cannot keep up does not burst
	// to catch up, so --rate 100 (an I/O every 10ms) read 33 and 50 on GitHub's
	// Windows runner, whose writes take about 20ms. At 20 a second an I/O has 50ms.
	o.Write, o.Rate, o.Duration = true, 20, time.Second
	doc, stats, ok := runJSON(t, context.Background(), o)
	if !ok || len(stats) != 1 {
		t.Fatalf("ok %v error %q stats %+v", ok, doc.Error, stats)
	}
	// 2 jobs at 20 a second for a second: 40, give or take the ends
	// on a disk that keeps up. A CI runner's may not, and fewer is no fault of the pacing.
	if n := stats[0].Ops; n < 10 || n > 42 {
		t.Errorf("%d writes at --rate 20 for 2 jobs in 1s, want about 40 and never more", n)
	}
	if stats[0].RatePerJob != 20 || doc.InputParams.Disk.RatePerJob != 20 {
		t.Errorf("the rate is said: %+v %+v", stats[0], doc.InputParams.Disk)
	}
}

func TestAPacerDoesNotBurstToCatchUp(t *testing.T) {
	p := newPacer(1000)
	deadline := time.Now().Add(time.Minute)
	if !p.wait(context.Background(), deadline) {
		t.Fatal("the first I/O waits for nothing")
	}
	time.Sleep(20 * time.Millisecond) // 20 I/Os late
	start := time.Now()
	p.wait(context.Background(), deadline)
	if !p.wait(context.Background(), deadline) || time.Since(start) < 500*time.Microsecond {
		t.Error("after falling behind, the next I/O still waits its turn")
	}
	if (&pacer{}).wait(context.Background(), deadline) != true {
		t.Error("no --rate: never waits")
	}
	q := newPacer(1)
	q.wait(context.Background(), deadline)
	if q.wait(context.Background(), time.Now().Add(10*time.Millisecond)) {
		t.Error("an I/O due after the end of the phase is not made")
	}
}

func TestRandomBlockSizes(t *testing.T) {
	o := quick(t.TempDir())
	o.MinBlock, o.MaxBlock, o.Size = 4<<10, 64<<10, 4<<20
	doc, stats, ok := runJSON(t, context.Background(), o)
	if !ok || len(stats) != 2 {
		t.Fatalf("ok %v error %q", ok, doc.Error)
	}
	for _, s := range stats {
		avg := s.Bytes / s.Ops
		if s.Bytes%4096 != 0 || avg <= 4096 || avg >= 64<<10 {
			t.Errorf("%s: %d ops of %d bytes: average %d, want between 4K and 64K", s.Phase, s.Ops, s.Bytes, avg)
		}
		if s.BlockSizeBytes != 0 || s.BlockSizeMinBytes != 4<<10 || s.BlockSizeMaxBytes != 64<<10 {
			t.Errorf("sizes said: %+v", s)
		}
	}
	if d := doc.InputParams.Disk; d.BlockSizeBytes != 0 || d.BlockSizeMinBytes != 4<<10 || d.BlockSizeMaxBytes != 64<<10 {
		t.Errorf("settings %+v", d)
	}
	o.Sequential = true
	if _, stats, ok = runJSON(t, context.Background(), o); !ok || stats[0].Ops == 0 {
		t.Errorf("sequential with random sizes: %+v", stats)
	}
}

func TestSmallFiles(t *testing.T) {
	dir := t.TempDir()
	o := quick(dir)
	o.SmallFiles, o.Size = true, 0
	// Room for ten files and a phase long enough to delete them all: delete ends with the
	// phase, and on a slow disk quick's 150 ms left 16 of 254 to the cleanup (#195's run).
	spaceOf = func(string) (uint64, uint64, error) { return 10<<20 + 10*4096, 100 << 20, nil }
	defer func() { spaceOf = space }()
	o.Duration = 2 * time.Second
	doc, stats, ok := runJSON(t, context.Background(), o)
	if !ok || len(stats) != 3 {
		t.Fatalf("ok %v error %q stats %+v", ok, doc.Error, stats)
	}
	create, read, del := stats[0], stats[1], stats[2]
	if create.Phase != "create" || create.Direction != "write" || read.Phase != "read" || del.Phase != "delete" || del.Direction != "delete" {
		t.Fatalf("phases %+v", stats)
	}
	if create.Ops == 0 || create.Bytes != create.Ops*DefaultSmallFile || read.Ops == 0 || read.Bytes != read.Ops*DefaultSmallFile {
		t.Errorf("whole 4K files: %+v %+v", create, read)
	}
	if del.Ops != create.Ops || del.Bytes != 0 {
		t.Errorf("every file made is deleted: %d made, %d deleted", create.Ops, del.Ops)
	}
	if create.FileSizeBytes != DefaultSmallFile || create.BlockSizeBytes != 0 || doc.InputParams.Disk.FileSizeBytes != DefaultSmallFile || !doc.InputParams.Disk.SmallFiles {
		t.Errorf("the file size is said: %+v %+v", create, doc.InputParams.Disk)
	}
	if left, _ := os.ReadDir(dir); len(left) != 0 {
		t.Errorf("left behind: %v", left)
	}

	// any size is allowed; one that is not whole 4K blocks is written buffered
	spaceOf = space
	o.Size, o.Keep, o.Duration = 1500, true, 500*time.Millisecond
	doc, stats, ok = runJSON(t, context.Background(), o)
	if !ok || len(stats) != 2 || stats[0].IO != "buffered" || !strings.Contains(stats[0].IONote, "not a multiple of 4K") || stats[1].Bytes != stats[1].Ops*1500 {
		t.Fatalf("ok %v error %q stats %+v", ok, doc.Error, stats)
	}
	files, _ := filepath.Glob(filepath.Join(dir, "shint-disk-*", "job*", "*"))
	if int64(len(files)) != stats[0].Ops {
		t.Errorf("--keep leaves the %d files made, found %d", stats[0].Ops, len(files))
	}
}

func TestSmallFilesStopAtTheTenPercentRule(t *testing.T) {
	spaceOf = func(string) (uint64, uint64, error) { return 10<<20 + 5*4096, 100 << 20, nil }
	defer func() { spaceOf = space }()
	o := quick(t.TempDir())
	// Long enough that the 10% rule ends create, not the clock: on a CI runner a file
	// created with direct I/O took up to 135 ms, and quick's 150 ms made two (#140's run).
	o.SmallFiles, o.Size, o.Jobs, o.Duration = true, 0, 1, 2*time.Second
	doc, stats, ok := runJSON(t, context.Background(), o)
	if !ok || len(stats) != 3 || stats[0].Ops != 5 || stats[2].Ops != 5 {
		t.Fatalf("ok %v error %q stats %+v", ok, doc.Error, stats)
	}
	if !strings.Contains(strings.Join(doc.Warnings, "\n"), "stopped creating files") {
		t.Errorf("warnings %q", doc.Warnings)
	}
	o.Jobs = 6 // not even one file each
	if doc, _, ok = runJSON(t, context.Background(), o); ok || !strings.Contains(doc.Error, "would leave less than 10%") {
		t.Errorf("ok %v error %q", ok, doc.Error)
	}
}

func TestSmallFilesRefuseADevice(t *testing.T) {
	dev := filepath.Join(t.TempDir(), "disk.img")
	if err := os.WriteFile(dev, make([]byte, 1<<20), 0o600); err != nil {
		t.Fatal(err)
	}
	o := quick(dev)
	o.SmallFiles = true
	r := &run{o: o, json: true, pool: newPool()}
	if r.device(context.Background(), dev) || !strings.Contains(r.err, "--smallfiles makes files") {
		t.Errorf("error %q", r.err)
	}
}

func TestSeveralTargetsInText(t *testing.T) {
	no := false
	o := quick(t.TempDir(), t.TempDir())
	o.SmallFiles, o.Size, o.Rate = true, 0, 200
	var ok bool
	out := testutil.CaptureStdout(t, func() { ok = Run(context.Background(), o, &no) })
	if !ok {
		t.Fatal(out)
	}
	for _, want := range []string{"file_size=4KiB", `rate="200/s per job"`, "phases=create,read,delete", "[disk] OK create target=",
		"[disk] OK create target=total targets=2", "files_per_s=", "[disk] OK delete target=total targets=2", "[disk] OK done targets=2"} {
		if !strings.Contains(out, want) {
			t.Errorf("missing %q in\n%s", want, out)
		}
	}
	if strings.Contains(out, "OK delete target=total targets=2 io=direct file_size=4KiB jobs=4 files=0") {
		t.Errorf("nothing deleted:\n%s", out)
	}
}
