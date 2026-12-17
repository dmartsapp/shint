package listen

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"os"
	"os/signal"
	"strconv"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/clock"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
)

const listenTCPModule = "listen-tcp"

// TCP starts a plain TCP listener so other shint commands
// (telnet, nmap) or third-party tools can be exercised against a local
// endpoint when no real server is available. It accepts up to maxConnections
// connections (0 = unlimited, run until Ctrl+C), logging each byte chunk
// received and optionally echoing it back to the client. It starts by saying,
// on stderr, that v4.8.0 is the last release with it (#48).
func TCP(bind string, port int, echo bool, maxConnections int, idleTimeout int, jsonoutput *bool) {
	tcpEndsNotice(port)
	addr := net.JoinHostPort(bind, strconv.Itoa(port))
	listener, err := net.Listen("tcp", addr)
	if err != nil {
		fmt.Println(lib.LogWithTimestamp(listenTCPModule, "listen failed "+lib.Fields("address", addr, "error", err.Error()), true))
		os.Exit(1)
	}
	defer func() { _ = listener.Close() }()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	go func() {
		<-ctx.Done()
		_ = listener.Close()
	}()

	if !*jsonoutput {
		limit := "unlimited"
		if maxConnections > 0 {
			limit = strconv.Itoa(maxConnections)
		}
		fmt.Println(lib.LogWithTimestamp(listenTCPModule, "listening "+lib.Fields("address", addr, "max_connections", limit, "echo", echo), false))
		exposureNotice(listenTCPModule, bind, addr)
	}

	var wg sync.WaitGroup
	var connCount, totalBytesReceived, totalBytesSent int64
	istart := time.Now()
	var backoff time.Duration // while accepting fails; 0 once it works again
	for maxConnections <= 0 || connCount < int64(maxConnections) {
		conn, err := listener.Accept()
		if err != nil {
			if ctx.Err() != nil || errors.Is(err, net.ErrClosed) {
				break // Ctrl+C or SIGTERM closed the listener
			}
			// Anything else - out of file descriptors above all, with a burst of
			// connections and a low ulimit - passes once connections close: wait and
			// accept again, as net/http's server does, instead of ending the listener
			// while clients are still connecting. One line per run of failures.
			if backoff == 0 {
				backoff = acceptBackoffMin
				if !*jsonoutput {
					fmt.Println(lib.LogWithLevel(listenTCPModule, lib.LevelWarn, "accept failed, retrying "+lib.Fields("error", err.Error())))
				}
			} else if backoff *= 2; backoff > acceptBackoffMax {
				backoff = acceptBackoffMax
			}
			select {
			case <-ctx.Done():
			case <-time.After(backoff):
			}
			continue
		}
		backoff = 0
		connCount++
		wg.Add(1)
		go func(conn net.Conn) {
			defer wg.Done()
			received, sent := handleTCPConnection(conn, echo, idleTimeout, jsonoutput)
			atomic.AddInt64(&totalBytesReceived, int64(received))
			atomic.AddInt64(&totalBytesSent, int64(sent))
		}(conn)
	}
	wg.Wait()

	if !*jsonoutput {
		fmt.Println(lib.LogWithTimestamp(listenTCPModule, "done "+lib.Fields("connections", connCount, "bytes_received", totalBytesReceived, "bytes_sent", totalBytesSent, "total_time", time.Since(istart)), false))
	}
}

// How long the TCP listener waits before accepting again after a failed accept:
// from acceptBackoffMin, doubling each time it fails again, up to acceptBackoffMax.
const (
	acceptBackoffMin = 5 * time.Millisecond
	acceptBackoffMax = time.Second
)

const (
	// burstGap is how long the reads of a connection must stay quiet for what
	// arrived so far to be logged as one line; burstMax caps a burst so a
	// transfer that never pauses still logs as it goes.
	burstGap = 100 * time.Millisecond
	burstMax = 1 << 20
)

// readBurst gathers the reads of one connection that follow each other closely
// into a single log line. A transfer arrives in as many reads as the network
// hands over - a 20 MB upload is thousands of them - and a line for each buried
// the one that matters. Interactive use is unchanged: data typed or sent in
// separate moments is still one line each, and a single read is logged exactly
// as before, only up to burstGap later. Echoing, and the --json events, stay per
// read.
type readBurst struct {
	mu         sync.Mutex
	remote     string
	bytes      int
	sent       int
	reads      int
	processing time.Duration
	preview    string // of the first read, which is what the sender opened with
	timer      *time.Timer
}

func (b *readBurst) add(n, written int, processing time.Duration, preview string) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.reads == 0 {
		b.preview = preview
	}
	b.bytes += n
	b.sent += written
	b.processing += processing
	b.reads++
	if b.bytes >= burstMax {
		b.flushLocked()
		return
	}
	if b.timer == nil {
		b.timer = time.AfterFunc(burstGap, b.flush)
	} else {
		b.timer.Reset(burstGap)
	}
}

func (b *readBurst) flush() {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.flushLocked()
}

func (b *readBurst) flushLocked() {
	if b.reads == 0 {
		return
	}
	if b.timer != nil {
		b.timer.Stop()
	}
	fields := []any{"remote", b.remote, "bytes_received", b.bytes, "bytes_sent", b.sent}
	if b.reads > 1 {
		fields = append(fields, "reads", b.reads)
	}
	fields = append(fields, "time_taken", b.processing, "preview", b.preview)
	fmt.Println(lib.LogWithTimestamp(listenTCPModule, "data received "+lib.Fields(fields...), false))
	b.bytes, b.sent, b.reads, b.processing, b.preview = 0, 0, 0, 0, ""
}

// handleTCPConnection services one connection and returns the total bytes
// read from and written to it. Each read (and its optional echo write) is
// treated as one "request" for measurement purposes: the time between the
// read returning and the echo write completing is reported as that
// request's processing time. In text mode the reads that arrive together are
// logged as one line (see readBurst); with --json every read is an event.
func handleTCPConnection(conn net.Conn, echo bool, idleTimeout int, jsonoutput *bool) (received int, sent int) {
	defer func() { _ = conn.Close() }()
	remote := conn.RemoteAddr().String()
	local := conn.LocalAddr().String()
	if !*jsonoutput {
		fmt.Println(lib.LogWithTimestamp(listenTCPModule, "connection accepted "+lib.Fields("remote", remote, "local", local), false))
	}
	burst := &readBurst{remote: remote}
	buf := make([]byte, 4096)
	for {
		if idleTimeout > 0 {
			_ = conn.SetReadDeadline(time.Now().Add(time.Duration(idleTimeout) * time.Second))
		}
		reqStart := clock.Now()
		n, err := conn.Read(buf)
		if n > 0 {
			received += n
			preview := term.Preview(buf[:n])
			written := 0
			if echo {
				if wn, werr := conn.Write(buf[:n]); werr != nil {
					if !*jsonoutput {
						fmt.Println(lib.LogWithTimestamp(listenTCPModule, "echo failed "+lib.Fields("remote", remote, "error", werr.Error()), true))
					}
				} else {
					written = wn
					sent += wn
				}
			}
			processingTime := clock.Since(reqStart)
			if *jsonoutput {
				event := lib.ListenEvent{
					Protocol:         "tcp",
					RemoteAddr:       remote,
					LocalAddr:        local,
					BytesRead:        n,
					BytesSent:        written,
					ProcessingTimeUs: processingTime.Microseconds(),
					Preview:          preview,
					UnixTimeUs:       time.Now().UnixMicro(),
				}
				js, _ := json.Marshal(event)
				fmt.Println(string(js))
			} else {
				burst.add(n, written, processingTime, preview)
			}
		}
		if err != nil {
			break
		}
	}
	burst.flush() // what is still waiting to be logged comes before "connection closed"
	if !*jsonoutput {
		fmt.Println(lib.LogWithTimestamp(listenTCPModule, "connection closed "+lib.Fields("remote", remote, "bytes_received", received, "bytes_sent", sent), false))
	}
	return received, sent
}
