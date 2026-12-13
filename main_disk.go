package main

import (
	"time"

	"github.com/dmartsapp/shint/v4/lib"
	"github.com/dmartsapp/shint/v4/lib/handlers/disk"
	"github.com/spf13/cobra"
)

var (
	diskSeq      bool
	diskRand     bool
	diskRead     bool
	diskWrite    bool
	diskMix      int
	diskBS       string
	diskJobs     int
	diskSize     string
	diskDuration int
	diskKeep     bool
)

var diskCmd = &cobra.Command{
	Use:   "disk <directory|device>...",
	Short: "Measure a disk's IOPS, throughput and latency, through a directory or from a raw device",
	Long: `This command measures how a disk performs: IOPS, throughput, and latency as percentiles, under random (the default) or sequential I/O (--seq).

A directory is measured through its filesystem, in shint's own files: it makes a directory of its own inside, fills --size of files (1G by default, split across --jobs), then writes into them for --duration and reads them back for --duration (--read, --write or --mix PCT for one phase), and removes them (--keep leaves them). It refuses a run that would leave less than 10% of the filesystem free.

A raw device (/dev/sdb, /dev/nvme0n1, /dev/rdisk2 on macOS, \\.\PhysicalDrive1 on Windows) is only read, below any filesystem: its own performance. It is opened as the user running shint - which usually takes root, or the disk group on Linux - and shint never asks for privileges. Writing to a device is not in this release.

I/O is direct (O_DIRECT, F_NOCACHE on macOS, unbuffered on Windows), so the disk is measured and not the cache; a filesystem that refuses it is reported in a WARN line, and the run falls back to buffered I/O with an fsync after every write. Writes are random data, stamped so that no two blocks are alike: an array that compresses or deduplicates still has to store them.

The numbers are shint's own - each read or write timed from the call to its return - not the operating system's disk counters, which count at another point and may differ. --jobs is how many I/Os are in flight at once (1 by default).`,
	Args: cobra.MinimumNArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		if diskSeq && diskRand {
			usage("--seq and --rand cannot be used together")
			return
		}
		o := disk.Options{Targets: args, Sequential: diskSeq, Read: diskRead, Write: diskWrite, Mix: -1,
			Jobs: diskJobs, Duration: time.Duration(diskDuration) * time.Second, Keep: diskKeep}
		if cmd.Flags().Changed("mix") {
			o.Mix = diskMix
			if diskMix < 0 {
				usage("--mix is the percentage of reads, 0 to 100")
				return
			}
		}
		var err error
		if cmd.Flags().Changed("bs") {
			if o.BlockSize, err = lib.ParseByteSize("bs", diskBS); err != nil {
				usage(err.Error())
				return
			}
			if o.BlockSize == 0 {
				usage("--bs must be a multiple of 4K between 4K and 64M (direct I/O needs whole blocks), got 0")
				return
			}
		}
		if cmd.Flags().Changed("size") {
			if o.Size, err = lib.ParseByteSize("size", diskSize); err != nil {
				usage(err.Error())
				return
			}
			if o.Size == 0 {
				usage("--size must be more than 0: the working set, such as 4M or 1G")
				return
			}
		}
		if err := o.Check(); err != nil {
			usage(err.Error())
			return
		}
		ctx, stop := interruptContext()
		defer stop()
		finish(disk.Run(ctx, o, &jsonoutput))
	},
}

func init() {
	diskCmd.Flags().BoolVar(&diskSeq, "seq", false, "Sequential I/O: each job works through its part from start to end, over and over (1M blocks by default)")
	diskCmd.Flags().BoolVar(&diskRand, "rand", false, "Random I/O, at block-aligned offsets anywhere in the working set (the default; 4K blocks by default)")
	diskCmd.Flags().BoolVar(&diskRead, "read", false, "Only read (a directory's files are filled first, unmeasured); a device is always only read")
	diskCmd.Flags().BoolVar(&diskWrite, "write", false, "Only write, into shint's own files in a directory (refused for a device)")
	diskCmd.Flags().IntVar(&diskMix, "mix", 0, "One mixed phase: this percentage of the I/Os are reads, the rest writes (a directory only)")
	diskCmd.Flags().StringVar(&diskBS, "bs", "", "Size of one I/O: a multiple of 4K up to 64M (default 4K random, 1M with --seq)")
	diskCmd.Flags().IntVar(&diskJobs, "jobs", 1, "How many I/Os are in flight at once: one worker, and one file in a directory, each")
	diskCmd.Flags().StringVar(&diskSize, "size", "", "The working set: the total of a directory's files (default 1G), or how much of a device is read (default all of it)")
	diskCmd.Flags().IntVar(&diskDuration, "duration", int(disk.DefaultDuration/time.Second), "Seconds each phase runs")
	diskCmd.Flags().BoolVar(&diskKeep, "keep", false, "Leave the directory run's files in place instead of removing them")
}
