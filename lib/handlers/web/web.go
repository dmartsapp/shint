package web

import (
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"sort"
	"strings"
	"time"

	"github.com/dmartsapp/go-net/web"
	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/dns"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/pace"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

const webModule string = "web"

// UserAgent is the User-Agent web sends unless -H "User-Agent: ..." gives
// one: shint's name, its release version and where to read about it, so
// whoever finds it in their logs can tell what it is (#106). main sets it from
// the version stamped into the binary; "shint" alone is for tests.
var UserAgent = "shint"

// ParseURL turns the argument of "web" into the URL to fetch. A URL without
// a scheme - example.com, 127.0.0.1:8080/status - is fetched over https://, the
// way a bare host name always was; write http:// for a plain-HTTP server. Only
// http and https are fetched, and a URL needs a host. Everything is checked
// before anything is sent, and each mistake says what is wrong.
func ParseURL(arg string) (*url.URL, error) {
	raw := strings.TrimSpace(arg)
	if raw == "" {
		return nil, errors.New("an empty URL: give a URL such as https://example.com/")
	}
	lower := strings.ToLower(raw)
	if !strings.Contains(raw, "://") {
		if strings.HasPrefix(lower, "http:") || strings.HasPrefix(lower, "https:") {
			return nil, fmt.Errorf("invalid URL %q: write the scheme as http:// or https://", arg)
		}
		raw = "https://" + strings.TrimPrefix(raw, "//")
	}
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("invalid URL %q: %s", arg, term.Reason(err))
	}
	if u.Scheme != "http" && u.Scheme != "https" {
		return nil, fmt.Errorf("unsupported scheme %q in %q: web fetches http:// and https:// URLs", u.Scheme, arg)
	}
	if u.Hostname() == "" {
		return nil, fmt.Errorf("invalid URL %q: it has no host", arg)
	}
	return u, nil
}

// Run makes the request iterations times and reports true only if every
// one of them got an HTTP response. The status code is data, not a verdict
// (as with curl without -f): a 404 or 500 is a response, and is reported as
// such; a refused connection, a timeout, a TLS failure or DNS failure is not.
// ctx is cancelled by Ctrl+C and nothing else - never a deadline; see
// interrupt.go for how a cancelled run ends.
//
// With timing, each request also reports where its time went - DNS, connect,
// TLS, waiting for the first byte, downloading - per hop when a redirect is
// followed (see webtiming.go).
// HeadersOnly is --headers-only: the output shows each response's status and
// headers and nothing else - no lookup lines, no statistics in text, no body,
// timing or byte counts in the JSON. The request and the check are the same
// either way. Set by main, like UserAgent.
var HeadersOnly bool

func Run(ctx context.Context, jsonoutput *bool, iterations int, delay int, throttle *bool, timeout int, URL *url.URL, method string, data string, headers []string, includeresponsebody bool, tlsConfig *tls.Config, timing bool, showCredentials bool, maxBody int64) (ok bool) {
	output := lib.JSONOutput{}
	istart := time.Now()
	cstart := clock.Now()
	if tlsConfig == nil {
		tlsConfig = &tls.Config{MinVersion: tls.VersionTLS12}
	}

	if !*jsonoutput && HeadersOnly {
		if tlsConfig.InsecureSkipVerify { // a WARN still shows: the answer may not be trustworthy
			fmt.Println(lib.LogWithLevel(webModule, lib.LevelWarn, "tls verification disabled "+lib.Fields("warning", "certificate checks are skipped, response may not be trustworthy")))
		}
	} else if !*jsonoutput {
		if tlsConfig.InsecureSkipVerify {
			// Advisory, not a failure (#37): the run can still pass, and ERROR means it did not.
			fmt.Println(lib.LogWithLevel(webModule, lib.LevelWarn, "tls verification disabled "+lib.Fields("warning", "certificate checks are skipped, response may not be trustworthy")))
		}
		if len(tlsConfig.Certificates) > 0 {
			fmt.Println(lib.LogWithTimestamp(webModule, "using client certificate for mutual TLS", false))
		}
		if tlsConfig.RootCAs != nil {
			fmt.Println(lib.LogWithTimestamp(webModule, "using custom CA bundle to verify server certificate", false))
		}

		ipaddresses, err := lib.ResolveName(ctx, URL.Hostname())
		if err != nil {
			fmt.Println(lib.LogWithTimestamp(webModule, "dns resolution failed "+lib.Fields("host", URL.Hostname(), "error", err.Error()), true))
		} else {
			fmt.Println(lib.LogWithTimestamp(webModule, "dns resolved "+lib.Fields("host", URL.Hostname(), "addresses", len(ipaddresses), "ips", "["+strings.Join(ipaddresses, ",")+"]", "time", clock.Since(cstart)), false))
			dns.PrintAuthoritative(webModule, dns.FindAuthoritative(ctx, URL.Hostname(), dns.AuthoritativeTimeout(timeout)))
		}
	}

	if *jsonoutput {
		output.InputParams = lib.InputParams{
			Mode:        webModule,
			Interface:   lib.SourceLabel(),
			Host:        URL.Host,
			Protocol:    "tcp",
			Timeout:     timeout,
			Count:       iterations,
			Delay:       delay,
			Payload:     len(data),
			Throttle:    *throttle,
			Method:      method,
			Data:        data,
			Headers:     shownHeaderLines(headers, showCredentials),
			HeadersOnly: HeadersOnly,
			TLS: &lib.TLSSettings{
				VerifyCertificates: !tlsConfig.InsecureSkipVerify,
				ClientCertificate:  len(tlsConfig.Certificates) > 0,
				CustomCA:           tlsConfig.RootCAs != nil,
			},
		}
		if tlsConfig.InsecureSkipVerify {
			// The text mode's WARN line, for a program reading the JSON (#100).
			output.Warnings = append(output.Warnings, "tls verification disabled: certificate checks are skipped, response may not be trustworthy")
		}
		output.ModuleName = webModule
		resolvedIPs, err := lib.ResolveNameToIPs(ctx, URL.Hostname())
		if err != nil {
			output.DNSLookup = lib.DNSLookup{Hostname: URL.Hostname()}
			output.Error = err.Error()
			output.DNSLookup.Error = err.Error()
			output.DNSLookup.Success = false
			output.DNSLookup.TimeTaken = clock.Since(cstart).Microseconds()
		} else {
			output.DNSLookup = lib.DNSLookup{Hostname: URL.Hostname()}
			output.DNSLookup.Success = true
			output.DNSLookup.ResolvedAddresses = lib.ConvertIPToStringSlice(resolvedIPs)
			output.DNSLookup.TimeTaken = clock.Since(cstart).Microseconds()
			output.DNSLookup.Authoritative = dns.FindAuthoritative(ctx, URL.Hostname(), dns.AuthoritativeTimeout(timeout))
		}

		if port, err := parsePort(URL.Port()); err == nil && port != 0 {
			output.InputParams.FromPort = port
		} else if URL.Scheme == "https" {
			output.InputParams.FromPort = 443
		} else {
			output.InputParams.FromPort = 80
		}
		output.InputParams.ToPort = output.InputParams.FromPort
		output.StartTime = istart.UnixMicro()
		output.Stats = make([]lib.WebStats, 0)
		if HeadersOnly {
			output.Stats = make([]lib.WebHeadersStats, 0)
		}
	}

	// Each request goes through go-net's web.Checker: HTTP/1.1, bytes counted
	// on the wire, --timeout bounding it end to end. Redirects are followed,
	// up to 10 - but not to another origin when the request carries
	// credentials (#98, webredirect.go).
	credentials := credentialsOf(tlsConfig, headers)
	header := http.Header{}
	header.Set("User-Agent", UserAgent)
	var headerErrors []string
	// -H values are "Name: value"; a malformed one is skipped and reported
	// in the JSON "errors" field.
	for _, h := range headers {
		parts := strings.SplitN(h, ":", 2)
		if len(parts) == 2 {
			header.Set(strings.TrimSpace(parts[0]), strings.TrimSpace(parts[1]))
		} else {
			headerErrors = append(headerErrors, "invalid header format: "+fmt.Sprint(h))
		}
	}
	p := pace.Of(delay, *throttle)
	checker := &web.Checker{
		Method:       method,
		Header:       header,
		Body:         []byte(data),
		TLS:          tlsConfig,
		Timeout:      time.Duration(timeout) * time.Second,
		StayAtOrigin: credentials != "",
		// Only --json -W shows the body, so only then is it kept: the whole
		// body is read either way, for the byte counts and the timing.
		KeepBody:    *jsonoutput && includeresponsebody,
		MaxBody:     maxBody,
		Network:     lib.NetworkType,
		Source:      lib.SourcePicker(),
		Count:       iterations,
		FromEnd:     p.FromEnd,
		Interval:    p.Interval,
		Jitter:      p.Jitter,
		MaxInFlight: pace.MaxInFlight(),
	}
	if checker.Network == "ip" {
		checker.Network = ""
	}

	var stats []time.Duration
	var failed int
	shown := shownURL(URL, showCredentials)
	report := func(r web.Result) {
		attempt := fmt.Sprintf("%d/%d", r.Seq, iterations)
		if r.Err != nil {
			failed++
			// A response that began but whose body did not arrive in full (the
			// server closed the connection short of its Content-Length, reset
			// it, or stalled until --timeout) is a failed attempt, not a
			// success with fewer bytes.
			stage := "request failed"
			if r.Status != 0 {
				stage = "response incomplete"
			}
			if !*jsonoutput {
				fmt.Println(lib.LogWithTimestamp(webModule, stage+" "+lib.Fields("url", shown, "attempt", attempt, "time", r.Took, "error", lib.ExplainError(r.Err)), true))
				for _, line := range timingLines(r, timing, showCredentials, iterations) {
					fmt.Println(line)
				}
				return
			}
			if HeadersOnly {
				output.Stats = append(output.Stats.([]lib.WebHeadersStats), lib.WebHeadersStats{URL: shown, Error: lib.ExplainError(r.Err)})
				return
			}
			output.Stats = append(output.Stats.([]lib.WebStats), lib.WebStats{
				URL:           shown,
				Errors:        append(append([]string{}, headerErrors...), lib.ExplainError(r.Err)),
				Request:       map[string]any{"method": method, "body": data, "headers": shownHeader(requestHeader(r), showCredentials)},
				Response:      map[string]any{},
				Success:       false,
				Result:        lib.LevelError,
				SentTime:      r.Start.UnixMicro(),
				RecvTime:      r.Start.Add(r.Took).UnixMicro(),
				TimeTaken:     r.Took.Microseconds(),
				BytesSent:     r.BytesSent,
				BytesReceived: r.BytesReceived,
				Timing:        timingOf(r, timing, showCredentials),
			})
			return
		}
		stats = append(stats, r.Took)
		bandwidthKBs := float64(r.BytesReceived) / r.Took.Seconds() / 1024
		var notFollowed *lib.RedirectNotFollowed
		if r.RedirectNotFollowed != "" {
			notFollowed = &lib.RedirectNotFollowed{Location: shownLocation(r.RedirectNotFollowed, showCredentials), Reason: notFollowedReason(credentials)}
		}
		switch {
		case *jsonoutput && HeadersOnly:
			output.Stats = append(output.Stats.([]lib.WebHeadersStats), lib.WebHeadersStats{URL: shown, Success: true,
				StatusCode: r.Status, StatusText: lib.HTTPStatusText(r.Status), Headers: r.Header})
		case *jsonoutput:
			stat := lib.WebStats{URL: shown}
			errs := append([]string{}, headerErrors...)
			switch {
			case includeresponsebody && r.BodyTruncated:
				// The first --max-body bytes, as text: a document cut short does not parse.
				stat.Response = map[string]any{"body": string(r.Body), "header": r.Header}
				stat.BodyTruncated = true
			case includeresponsebody:
				var jsondata any
				if jsonErr := json.Unmarshal(r.Body, &jsondata); jsonErr != nil {
					errs = append(errs, "JSON parse error: "+jsonErr.Error())
					stat.Response = map[string]any{"body": string(r.Body), "header": r.Header}
				} else {
					stat.Response = map[string]any{"body": jsondata, "header": r.Header}
				}
			default:
				stat.Response = map[string]any{"header": r.Header}
			}
			stat.Request = map[string]any{"method": method, "body": data, "headers": shownHeader(requestHeader(r), showCredentials)}
			stat.Success = true
			stat.Result = lib.LevelResponseReceived
			stat.StatusCode = r.Status
			stat.StatusText = lib.HTTPStatusText(r.Status)
			stat.BytesSent = r.BytesSent
			stat.BytesReceived = r.BytesReceived
			stat.BandwidthKBs = bandwidthKBs
			stat.SentTime = r.Start.UnixMicro()
			stat.RecvTime = r.Start.Add(r.Took).UnixMicro()
			stat.TimeTaken = r.Took.Microseconds()
			stat.Errors = errs
			stat.Timing = timingOf(r, timing, showCredentials)
			stat.RedirectNotFollowed = notFollowed
			output.Stats = append(output.Stats.([]lib.WebStats), stat)
		default:
			if notFollowed != nil {
				// Advisory, like -k's line: a response arrived, the run can pass.
				fmt.Println(lib.LogWithLevel(webModule, lib.LevelWarn, "redirect not followed "+lib.Fields("url", shown, "location", notFollowed.Location, "reason", notFollowed.Reason)))
			}
			if HeadersOnly {
				printHeaders(shown, r.Status, r.Proto, r.Header)
				return
			}
			// Response Received, not OK: a response arrived, and what it said - a
			// 403 Forbidden is as much a response as a 200 OK - is in the fields.
			fmt.Println(lib.LogWithLevel(webModule, lib.LevelResponseReceived, lib.Fields("url", shown, "status", r.Status, "status_text", lib.HTTPStatusText(r.Status), "bytes_sent", r.BytesSent, "bytes_received", r.BytesReceived, "speed", fmt.Sprintf("%.2fKB/s", bandwidthKBs), "attempt", attempt, "time", r.Took)))
			for _, line := range timingLines(r, timing, showCredentials, iterations) {
				fmt.Println(line)
			}
		}
	}
	checker.OnResult = report
	results, runErr := checker.Run(ctx, URL)
	if runErr != nil && ctx.Err() == nil {
		// nothing was requested: go-net refused the settings
		failed++
		if *jsonoutput {
			output.Error = runErr.Error()
		} else {
			fmt.Println(lib.LogWithTimestamp(webModule, "request failed "+lib.Fields("url", shown, "error", runErr.Error()), true))
		}
	}
	done := len(results)
	interrupted := ctx.Err() != nil && done < iterations
	if *jsonoutput {
		output.InputParams.Headers = shownHeaderLines(headers, showCredentials)
		output.EndTime = time.Now().UnixMicro()
		output.TotalTimeTaken = output.EndTime - output.StartTime
		if interrupted {
			output.Error = pace.InterruptedNote(done, iterations)
		}
		JS, jsonErr := json.MarshalIndent(output, "", "  ")
		if jsonErr != nil {
			fmt.Println(lib.LogWithTimestamp(webModule, jsonErr.Error(), true))
			os.Exit(1)
		}
		fmt.Println(string(JS))
	} else if HeadersOnly {
		if interrupted {
			fmt.Println(pace.InterruptedLine(webModule, done, iterations, istart))
		}
	} else {
		if interrupted {
			fmt.Println(pace.InterruptedLine(webModule, done, iterations, istart))
			fmt.Println(lib.LogStats(webModule, stats, done))
		} else {
			fmt.Println(lib.LogStats(webModule, stats, iterations))
		}
		fmt.Println(lib.LogWithTimestamp(webModule, "done "+lib.Fields("total_time", time.Since(istart)), false))
	}
	return failed == 0 && !interrupted
}

// requestHeader is what a request sent with its first hop, or nothing when
// it was never sent.
func requestHeader(r web.Result) http.Header {
	if r.RequestHeader == nil {
		return http.Header{}
	}
	return r.RequestHeader
}

// printHeaders is a response with --headers-only, in text: its status line,
// then a line per header value, sorted by name. The values are the server's,
// so they are printed escaped.
func printHeaders(url string, status int, proto string, header http.Header) {
	fmt.Println(lib.LogWithLevel(webModule, lib.LevelResponseReceived, lib.Fields("url", url, "status", status, "status_text", lib.HTTPStatusText(status), "proto", proto)))
	names := make([]string, 0, len(header))
	for name := range header {
		names = append(names, name)
	}
	sort.Strings(names)
	for _, name := range names {
		for _, value := range header[name] {
			fmt.Println(lib.LogWithTimestamp(webModule, "header "+lib.Fields("name", term.Escape([]byte(name)), "value", term.Escape([]byte(value))), false))
		}
	}
}

func parsePort(raw string) (int, error) {
	if raw == "" {
		return 0, nil
	}
	return lib.ValidatePort(raw)
}
