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
	"syscall"
	"time"

	gospeed "github.com/dmartsapp/go-net/speed"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/internal/term"
	"github.com/dmartsapp/shint/v4/lib/handlers/speed"
)

const listenSpeedModule = "listen-speed"

// SpeedLimits are what a speed listener allows one test, after defaults.
type SpeedLimits struct {
	MaxDuration time.Duration
	MaxStreams  int
	MaxBitrate  int64 // bits a second in each direction, for UDP and paced TCP
}

// Speed answers "shint speed" tests on port (#118), one at a time, until
// maxTests have run (0: until Ctrl+C): a line for each test, run or refused,
// and with --json one JSON line each. It needs no privileges and only ever
// sends to the client of the test it is running.
func Speed(bind string, port int, maxTests int, limits SpeedLimits, jsonoutput *bool) bool {
	addr := net.JoinHostPort(bind, strconv.Itoa(port))
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		fmt.Println(lib.LogWithTimestamp(listenSpeedModule, "listen failed "+lib.Fields("address", addr, "error", err.Error()), true))
		return false
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	if !*jsonoutput {
		limit := "unlimited"
		if maxTests > 0 {
			limit = strconv.Itoa(maxTests)
		}
		fmt.Println(lib.LogWithTimestamp(listenSpeedModule, "listening "+lib.Fields("address", addr, "max_tests", limit,
			"max_duration", limits.MaxDuration, "max_streams", limits.MaxStreams, "max_bitrate", speed.BitsText(float64(limits.MaxBitrate))), false))
		exposureNotice(listenSpeedModule, bind, addr)
	}

	istart := time.Now()
	var tests, refused, failed int
	s := &gospeed.Server{MaxDuration: limits.MaxDuration, MaxStreams: limits.MaxStreams, MaxBitrate: limits.MaxBitrate, Count: maxTests,
		OnTest: func(r gospeed.Report) {
			ev := lib.SpeedTestEvent{Client: r.Client.String(), UnixTimeUs: r.Start.UnixMicro()}
			if r.Result != nil {
				ev.Settings, ev.Stats = speed.Settings(r.Result), speed.Stats(r.Result)
			}
			switch {
			case errors.Is(r.Err, gospeed.ErrRefused):
				refused++
				ev.Refused, ev.Error = true, speed.Reason(r.Err)
			case r.Err != nil:
				tests++
				failed++
				ev.Error = r.Err.Error()
			default:
				tests++
			}
			if *jsonoutput {
				js, _ := json.Marshal(ev)
				fmt.Println(string(js))
				return
			}
			switch {
			case ev.Refused:
				fmt.Println(lib.LogWithLevel(listenSpeedModule, lib.LevelWarn, "refused "+lib.Fields("client", r.Client, "reason", term.Escape([]byte(ev.Error)))))
			case r.Err != nil:
				fmt.Println(lib.LogWithTimestamp(listenSpeedModule, "test failed "+lib.Fields("client", r.Client, "error", term.Escape([]byte(lib.ExplainError(r.Err)))), true))
			default:
				res := r.Result
				f := []any{"client", r.Client, "direction", res.Direction, "protocol", ev.Settings.Protocol, "streams", res.Streams, "duration", res.Duration}
				for _, fl := range []*gospeed.Flow{res.Upload, res.Download} {
					if fl != nil {
						f = append(f, fl.Direction.String(), speed.BitsText(fl.Sum.BitsPerSecond()))
						if res.UDP {
							f = append(f, fl.Direction.String()+"_loss", fmt.Sprintf("%.2f%%", fl.Sum.LossPercent()))
						}
					}
				}
				fmt.Println(lib.LogWithTimestamp(listenSpeedModule, "test "+lib.Fields(f...), false))
			}
		}}
	err = s.Serve(ctx, ln)
	if !*jsonoutput {
		fmt.Println(lib.LogWithTimestamp(listenSpeedModule, "done "+lib.Fields("tests", tests, "failed", failed, "refused", refused, "total_time", time.Since(istart)), false))
	}
	if err != nil {
		fmt.Println(lib.LogWithTimestamp(listenSpeedModule, "stopped "+lib.Fields("error", err.Error()), true))
		return false
	}
	return true
}
