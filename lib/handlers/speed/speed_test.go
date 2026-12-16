package speed

import (
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"testing"
	"time"

	gospeed "github.com/dmartsapp/go-net/speed"
)

func TestParseBitrate(t *testing.T) {
	good := map[string]int64{"100M": 100e6, "1.5G": 1.5e9, "800k": 800e3, "2T": 2e12, "1000": 1000, " 10M ": 10e6, "0": 0}
	for in, want := range good {
		if got, err := ParseBitrate("--bitrate", in); err != nil || got != want {
			t.Errorf("ParseBitrate(%q) = %d, %v; want %d", in, got, err, want)
		}
	}
	for _, in := range []string{"", "fast", "M", "-1M", "10X", "inf", "2000T", "NaN", "nanM", "-NaN"} {
		if _, err := ParseBitrate("--bitrate", in); err == nil || !strings.Contains(err.Error(), "--bitrate must be a rate") {
			t.Errorf("ParseBitrate(%q) = %v, want an error naming --bitrate", in, err)
		}
	}
}

func TestBitsAndBytesText(t *testing.T) {
	bits := map[float64]string{0: "0bit/s", 999: "999bit/s", 1500: "1.50Kbit/s", 941.2e6: "941.2Mbit/s", 1.25e9: "1.25Gbit/s", 3e12: "3.00Tbit/s"}
	for in, want := range bits {
		if got := BitsText(in); got != want {
			t.Errorf("BitsText(%v) = %q, want %q", in, got, want)
		}
	}
	bytes := map[int64]string{0: "0B", 1023: "1023B", 1024: "1.0KiB", 1536: "1.5KiB", 117 << 20: "117.0MiB", 3 << 40: "3.0TiB"}
	for in, want := range bytes {
		if got := BytesText(in); got != want {
			t.Errorf("BytesText(%d) = %q, want %q", in, got, want)
		}
	}
}

func TestOptionsCheck(t *testing.T) {
	ok := Options{Streams: 1, Duration: 10 * time.Second, Interval: time.Second}
	if err := ok.Check(); err != nil {
		t.Fatalf("the defaults: %v", err)
	}
	cases := []struct {
		change func(*Options)
		says   string
	}{
		{func(o *Options) { o.Reverse, o.Bidir = true, true }, "cannot be used together"},
		{func(o *Options) { o.Streams = 0 }, "--streams"},
		{func(o *Options) { o.Streams = gospeed.MaxStreams + 1 }, "--streams"},
		{func(o *Options) { o.Duration = 0 }, "--duration"},
		{func(o *Options) { o.Interval = gospeed.MinInterval - 1 }, "--interval"},
		{func(o *Options) { o.Omit = o.Duration }, "--omit"},
		{func(o *Options) { o.Omit = -1 }, "--omit"},
		{func(o *Options) { o.Bitrate = -1 }, "--bitrate"},
		{func(o *Options) { o.UDP = true }, "--udp needs --bitrate"},
		{func(o *Options) { o.UDP, o.Bitrate, o.BlockSize = true, 1e6, gospeed.MinUDPSize-1 }, "--bs for UDP"},
		{func(o *Options) { o.UDP, o.Bitrate, o.BlockSize = true, 1e6, gospeed.MaxUDPSize+1 }, "--bs for UDP"},
		{func(o *Options) { o.BlockSize = gospeed.MaxTCPBlock + 1 }, "--bs for TCP"},
	}
	for i, c := range cases {
		o := ok
		c.change(&o)
		if err := o.Check(); err == nil || !strings.Contains(err.Error(), c.says) {
			t.Errorf("case %d: %v, want an error saying %q", i, err, c.says)
		}
	}
	for _, o := range []Options{
		{Streams: gospeed.MaxStreams, Duration: time.Second, Interval: gospeed.MinInterval, Bidir: true},
		{Streams: 1, Duration: 2 * time.Second, Interval: time.Second, Omit: time.Second, UDP: true, Bitrate: 1, BlockSize: gospeed.MaxUDPSize},
		{Streams: 1, Duration: time.Second, Interval: time.Second, BlockSize: gospeed.MaxTCPBlock},
	} {
		if err := o.Check(); err != nil {
			t.Errorf("%+v: %v", o, err)
		}
	}
}

func TestReason(t *testing.T) {
	err := fmt.Errorf("%w: another test is running", gospeed.ErrRefused)
	if got := Reason(err); got != "another test is running" {
		t.Errorf("Reason = %q", got)
	}
	if got := Reason(errors.New("other")); got != "other" {
		t.Errorf("Reason of a plain error = %q", got)
	}
}

func TestStats(t *testing.T) {
	c := func(stream int, bytes, pk, lost int64) gospeed.Count {
		return gospeed.Count{Stream: stream, Duration: time.Second, Bytes: bytes, Packets: pk, Lost: lost, Jitter: 1500 * time.Nanosecond}
	}
	r := &gospeed.Result{Direction: gospeed.Both, UDP: true, Streams: 2, Duration: time.Second, Interval: time.Second, Bitrate: 1e6, BlockSize: 100,
		Upload: &gospeed.Flow{Direction: gospeed.Upload, Sum: c(0, 2000, 20, 2), Streams: []gospeed.Count{c(1, 1000, 10, 1), c(2, 1000, 10, 1)},
			Intervals: []gospeed.Interval{{Index: 0, End: time.Second, Sum: c(0, 2000, 20, 2), Streams: []gospeed.Count{c(1, 1000, 10, 1), c(2, 1000, 10, 1)}}},
			SentBytes: 2200, SentPackets: 22},
		Download: &gospeed.Flow{Direction: gospeed.Download, Sum: c(0, 500, 5, 0)},
	}
	st := Stats(r)
	if len(st) != 2 || st[0].Direction != "upload" || st[1].Direction != "download" {
		t.Fatalf("directions: %+v", st)
	}
	up := st[0]
	if up.Bytes != 2000 || up.BitsPerSecond != 16000 || up.SentBytes != 2200 || *up.SentDatagrams != 22 {
		t.Errorf("upload sum: %+v", up)
	}
	if *up.Lost != 2 || *up.LossPercent != 9.091 || *up.Jitter != 1.5 {
		t.Errorf("upload loss %d, %v%%, jitter %v", *up.Lost, *up.LossPercent, *up.Jitter)
	}
	if len(up.Streams) != 2 || len(up.Intervals) != 1 || len(up.Intervals[0].Streams) != 2 || up.Intervals[0].End != 1e6 {
		t.Errorf("streams %d, intervals %+v", len(up.Streams), up.Intervals)
	}
	if st[1].Streams != nil {
		t.Errorf("one stream is not listed by stream: %+v", st[1].Streams)
	}
	// TCP has no datagram fields at all in the JSON
	r.UDP = false
	js, _ := json.Marshal(Stats(r))
	for _, k := range []string{"datagrams", "lost", "jitter"} {
		if strings.Contains(string(js), k) {
			t.Errorf("TCP JSON has %s: %s", k, js)
		}
	}
	s := Settings(r)
	if s.Direction != "both" || s.Protocol != "tcp" || s.DurationMs != 1000 || s.BitsPerSecond != 1e6 {
		t.Errorf("settings: %+v", s)
	}
}
