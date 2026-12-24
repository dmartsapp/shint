package disk

import (
	"context"
	"encoding/json"
	"os"
	"reflect"
	"runtime"
	"strings"
	"testing"

	"github.com/dmartsapp/shint/v4/lib/internal/testutil"
)

// #151: a switch that does nothing in a run is said - on the first start line
// and as "params_ignored" in the JSON.

func TestKeepIsIgnoredOnlyWhenEveryTargetIsADevice(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("no /dev/null device node on Windows")
	}
	dir := t.TempDir()
	for _, c := range []struct {
		name string
		o    Options
		want []string
	}{
		{"a device alone", Options{Targets: []string{os.DevNull}, Keep: true}, []string{"--keep"}},
		{"two devices", Options{Targets: []string{os.DevNull, os.DevNull}, Keep: true}, []string{"--keep"}},
		{"a device and a directory: the directory keeps its files", Options{Targets: []string{os.DevNull, dir}, Keep: true}, nil},
		{"a directory", Options{Targets: []string{dir}, Keep: true}, nil},
		{"no --keep", Options{Targets: []string{os.DevNull}}, nil},
		{"after the shared switches", Options{Targets: []string{os.DevNull}, Keep: true, Ignored: []string{"--delay"}}, []string{"--delay", "--keep"}},
		{"a missing target is not a device", Options{Targets: []string{dir + "/missing"}, Keep: true}, nil},
	} {
		got := ignored(c.o)
		if len(got) == 0 {
			got = nil // none, however it is spelled
		}
		if !reflect.DeepEqual(got, c.want) {
			t.Errorf("%s: ignored %v, want %v", c.name, got, c.want)
		}
	}
}

func TestOnlyTheFirstStartLineNamesWhatIsIgnored(t *testing.T) {
	o := quick(t.TempDir(), t.TempDir())
	o.Ignored = []string{"--count", "--delay"}
	no := false
	var ok bool
	out := testutil.CaptureStdout(t, func() { ok = Run(context.Background(), o, &no) })
	if !ok {
		t.Fatal(out)
	}
	var starts, named int
	for _, l := range strings.Split(out, "\n") {
		if strings.Contains(l, "[disk] OK start ") {
			starts++
		}
		if strings.Contains(l, "ignored=") {
			named++
			if !strings.Contains(l, "[disk] OK start ") || !strings.HasSuffix(l, " ignored=--count,--delay") {
				t.Errorf("ignored= is not the end of a start line: %s", l)
			}
		}
	}
	if starts != 2 || named != 1 {
		t.Errorf("%d start lines, %d naming what is ignored; want 2 and 1:\n%s", starts, named, out)
	}
}

func TestTheDoneLineNamesItWhenNoTargetStarted(t *testing.T) {
	o := quick(t.TempDir() + "/missing")
	o.Ignored = []string{"--delay"}
	no := false
	out := testutil.CaptureStdout(t, func() { Run(context.Background(), o, &no) })
	if !strings.Contains(out, "[disk] OK done targets=1 ") || !strings.Contains(out, " ignored=--delay") {
		t.Errorf("the done line does not name --delay:\n%s", out)
	}
}

func TestJSONHasParamsIgnoredOnlyWhenSomethingWas(t *testing.T) {
	for _, c := range []struct {
		ignored []string
		has     bool
	}{{[]string{"--delay", "--ipv4"}, true}, {nil, false}} {
		o := quick(t.TempDir())
		o.Read = true
		o.Ignored = c.ignored
		yes := true
		out := testutil.CaptureStdout(t, func() { Run(context.Background(), o, &yes) })
		var doc map[string]any
		if err := json.Unmarshal([]byte(out), &doc); err != nil {
			t.Fatalf("not one JSON document: %v\n%s", err, out)
		}
		got, has := doc["params_ignored"]
		if has != c.has {
			t.Errorf("ignored %v: params_ignored present %v, want %v", c.ignored, has, c.has)
			continue
		}
		if has {
			b, _ := json.Marshal(got)
			if string(b) != `["--delay","--ipv4"]` {
				t.Errorf("params_ignored %s, want [\"--delay\",\"--ipv4\"]", b)
			}
		}
	}
}
