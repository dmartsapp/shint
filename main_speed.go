package main

import (
	"strconv"
	"time"

	gospeed "github.com/dmartsapp/go-net/speed"
	"github.com/spf13/cobra"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/listen"
	"github.com/dmartsapp/shint/v4/lib/handlers/speed"
)

// speed and listen speed (#118): the throughput between two machines, both
// running shint, measured by go-net's speed module.
var (
	speedReverse  bool
	speedBidir    bool
	speedUDP      bool
	speedStreams  int
	speedDuration int
	speedInterval float64
	speedOmit     int
	speedBitrate  string
	speedBS       string

	listenSpeedMaxDuration int
	listenSpeedMaxStreams  int
	listenSpeedMaxBitrate  string
)

// speedPort is the port argument, or speed.DefaultPort when there is none.
func speedPort(args []string, at int) (int, bool) {
	if len(args) <= at {
		return speed.DefaultPort, true
	}
	port, err := lib.ValidatePort(args[at])
	if err != nil {
		usage(err.Error())
		return 0, false
	}
	return port, true
}

var speedCmd = &cobra.Command{
	Use:   "speed <host> [port]",
	Short: "Measure the throughput to another machine running shint listen speed: TCP, or UDP with loss and jitter",
	Long: `This command measures the throughput between this machine and another one, both running shint, as iperf3 does: start "shint listen speed" there, and run "shint speed <host>" here. Port 5201 unless another is given.

By default this machine sends for 10 seconds over one TCP connection and the far one counts what arrived: the result is the bytes the receiving program actually got (goodput), each second and in total, in bits a second. --reverse makes the far machine send instead, --bidir both at once; --streams opens several connections (a single one often cannot fill a long, fast path).

--udp sends datagrams at --bitrate (required: without a rate it would flood the path) and reports what arrived: datagrams lost, out of order, and jitter (RFC 3550's estimate). --bitrate also paces a TCP test. --omit leaves the first seconds out of the totals while TCP's slow start ramps up. The data is random, so a link that compresses cannot make the path look faster.

It is not an internet speed test: there is no public server, only the path between two machines you run shint on. It measures application-to-application throughput through both machines' network stacks - firewalls and shapers on the path included - and is not iperf3-compatible: it talks to shint listen speed only.`,
	Args: cobra.RangeArgs(1, 2),
	Example: rootCmd.Name() + ` speed far-host` + "\n" +
		rootCmd.Name() + ` speed far-host 5201 --reverse --streams 4` + "\n" +
		rootCmd.Name() + ` speed far-host --udp --bitrate 100M --json`,
	Run: func(cmd *cobra.Command, args []string) {
		host := args[0]
		if !applyFamily(host) {
			return
		}
		port, ok := speedPort(args, 1)
		if !ok {
			return
		}
		o := speed.Options{Reverse: speedReverse, Bidir: speedBidir, UDP: speedUDP, Streams: speedStreams,
			Duration: time.Duration(speedDuration) * time.Second, Interval: time.Duration(speedInterval * float64(time.Second)),
			Omit: time.Duration(speedOmit) * time.Second}
		var err error
		if speedBitrate != "" {
			if o.Bitrate, err = speed.ParseBitrate("--bitrate", speedBitrate); err != nil {
				usage(err.Error())
				return
			}
		}
		if speedBS != "" {
			n, err := lib.ParseByteSize("--bs", speedBS)
			if err != nil {
				usage(err.Error())
				return
			}
			o.BlockSize = int(min(n, int64(gospeed.MaxTCPBlock)+1))
		}
		if err := o.Check(); err != nil {
			usage(err.Error())
			return
		}
		ctx, stop := interruptContext()
		defer stop()
		if !applyInterface(cmd, "speed") {
			return
		}
		finish(speed.Run(ctx, &jsonoutput, host, port, o))
	},
}

var listenSpeedCmd = &cobra.Command{
	Use:   "speed [port]",
	Short: "Answer shint speed tests on the given port (5201 by default)",
	Long: `Starts a listener that answers "shint speed" from another machine, on the port given (5201 by default): TCP, and UDP on the same port number while a UDP test runs. It runs one test at a time, prints a line for each (with --json, one JSON line each), and stops after --count tests (0, the default: until Ctrl+C).

Anyone who can reach the port can run a test, so it has limits, and refuses a test over them, telling the client why: --max-duration (seconds, 60 by default), --max-streams (16 in each direction) and --max-bitrate (1G: bits a second in each direction for UDP and paced TCP; a TCP test with no rate is not limited). It only ever sends to the machine whose test it is running - over the connections that machine opened, or for UDP to the ports it sent from - so it cannot be pointed at anyone else. It needs no privileges: any port above 1024 works as a normal user.`,
	Args: cobra.MaximumNArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		port, ok := speedPort(args, 0)
		if !ok || !checkListenFlags() {
			return
		}
		limits := listen.SpeedLimits{MaxDuration: time.Duration(listenSpeedMaxDuration) * time.Second, MaxStreams: listenSpeedMaxStreams}
		var err error
		if limits.MaxBitrate, err = speed.ParseBitrate("--max-bitrate", listenSpeedMaxBitrate); err != nil {
			usage(err.Error())
			return
		}
		switch {
		case listenSpeedMaxDuration < 1:
			usage("--max-duration must be at least 1 second")
			return
		case listenSpeedMaxStreams < 1 || listenSpeedMaxStreams > gospeed.MaxStreams:
			usage("--max-streams must be 1 to " + strconv.Itoa(gospeed.MaxStreams))
			return
		case limits.MaxBitrate < 1:
			usage("--max-bitrate must be more than 0")
			return
		}
		finish(listen.Speed(listenBind, port, listenMaxCount, limits, &jsonoutput))
	},
}

func init() {
	// speed runs for --duration, its own; listen speed has no idle timeout and
	// sends test data, not an echo.
	delivers(speedCmd, "json", "ipv4", "ipv6", "verbose")
	delivers(listenSpeedCmd, "json", "count", "bind")
	speedCmd.Flags().BoolVarP(&speedReverse, "reverse", "R", false, "The far machine sends and this one receives")
	speedCmd.Flags().BoolVar(&speedBidir, "bidir", false, "Both directions at once, each on its own connections")
	speedCmd.Flags().BoolVarP(&speedUDP, "udp", "u", false, "UDP datagrams at --bitrate instead of TCP: what arrived, loss, order and jitter")
	speedCmd.Flags().IntVarP(&speedStreams, "streams", "P", 1, "Connections (UDP flows) at once in each direction")
	speedCmd.Flags().IntVar(&speedDuration, "duration", int(gospeed.DefaultDuration/time.Second), "Seconds to send for (the listener's --max-duration is the most it allows)")
	speedCmd.Flags().Float64Var(&speedInterval, "interval", gospeed.DefaultInterval.Seconds(), "Seconds between interval lines (at least 0.1)")
	speedCmd.Flags().IntVar(&speedOmit, "omit", 0, "Seconds at the start left out of the totals (their intervals are still shown), while TCP ramps up")
	speedCmd.Flags().StringVarP(&speedBitrate, "bitrate", "b", "", "Bits a second in each direction, such as 100M or 1.5G: required with --udp; paces TCP too")
	speedCmd.Flags().StringVar(&speedBS, "bs", "", "Size of each TCP write (default 128K, up to 1M) or UDP datagram's payload (default 1400, 32 to 65507 bytes)")

	listenSpeedCmd.Flags().IntVar(&listenSpeedMaxDuration, "max-duration", int(gospeed.DefaultMaxDuration/time.Second), "Longest test allowed, in seconds")
	listenSpeedCmd.Flags().IntVar(&listenSpeedMaxStreams, "max-streams", gospeed.DefaultMaxStreams, "Most streams allowed in each direction")
	listenSpeedCmd.Flags().StringVar(&listenSpeedMaxBitrate, "max-bitrate", "1G", "Highest rate allowed for UDP and paced TCP, in bits a second in each direction (100M, 1G ...)")

	listenCmd.AddCommand(listenSpeedCmd)
	rootCmd.AddCommand(speedCmd)
}
