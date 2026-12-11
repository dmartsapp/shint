package web

import (
	"fmt"
	"time"

	"github.com/dmartsapp/go-net/web"
	"github.com/dmartsapp/shint/v4/lib"
)

// hopTimings is where a request's time went, hop by hop (the request, then
// each redirect followed), as go-net measured it. A hop URL is shown with its
// password hidden unless --show-credentials (#99).
func hopTimings(r web.Result, showCredentials bool) []lib.WebHopTiming {
	out := make([]lib.WebHopTiming, 0, len(r.Hops))
	for _, h := range r.Hops {
		statusText := ""
		if h.Status != 0 { // 0: this hop got no response
			statusText = lib.HTTPStatusText(h.Status)
		}
		out = append(out, lib.WebHopTiming{
			URL:        shownLocation(h.URL, showCredentials),
			StatusCode: h.Status,
			StatusText: statusText,
			Reused:     h.Reused,
			DNSUs:      h.DNS.Microseconds(),
			ConnectUs:  h.Connect.Microseconds(),
			TLSUs:      h.TLS.Microseconds(),
			WaitUs:     h.Wait.Microseconds(),
			DownloadUs: h.Download.Microseconds(),
			TotalUs:    h.Total.Microseconds(),
		})
	}
	return out
}

// timingOf is the JSON form of a request's timing, or nothing without --timing.
func timingOf(r web.Result, timing, showCredentials bool) *lib.WebTiming {
	if !timing {
		return nil
	}
	return &lib.WebTiming{Hops: hopTimings(r, showCredentials)}
}

// timingLines is the text form: one "timing" log line per hop, none without
// --timing. Durations are printed like every other "time=" field.
func timingLines(r web.Result, timing, showCredentials bool, iterations int) []string {
	if !timing {
		return nil
	}
	hops := hopTimings(r, showCredentials)
	lines := make([]string, 0, len(hops))
	us := func(v int64) time.Duration { return time.Duration(v) * time.Microsecond }
	for i, h := range hops {
		connection := "new"
		if h.Reused {
			connection = "reused"
		}
		fields := []any{"url", h.URL, "hop", fmt.Sprintf("%d/%d", i+1, len(hops))}
		if h.StatusCode != 0 {
			fields = append(fields, "status", h.StatusCode, "status_text", h.StatusText)
		}
		fields = append(fields, "connection", connection, "dns", us(h.DNSUs), "connect", us(h.ConnectUs), "tls", us(h.TLSUs),
			"wait", us(h.WaitUs), "download", us(h.DownloadUs), "total", us(h.TotalUs), "attempt", fmt.Sprintf("%d/%d", r.Seq, iterations))
		lines = append(lines, lib.LogWithTimestamp(webModule, "timing "+lib.Fields(fields...), false))
	}
	return lines
}
