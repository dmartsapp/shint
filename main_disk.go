package main

import (
	"strings"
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
	diskRate     int
	diskRandomBS string
	diskSmall    bool
)

var diskCmd = &cobra.Command{
	Use:   "disk <directory|device> [directory|device]...",
	Short: "Measure a disk's IOPS, throughput and latency, through a directory or from a raw device",
	Long: `This command measures how a disk performs: IOPS, throughput, and latency as percentiles, under random (the default) or sequential I/O (--seq).

A directory is measured through its filesystem, in shint's own files: it makes a directory of its own inside, fills --size of files (1G by default, split across --jobs), then writes into them for --duration and reads them back for --duration (--read, --write or --mix PCT for one phase), and removes them (--keep leaves them). It refuses a run that would leave less than 10% of the filesystem free.

Give several directories or devices and they are measured at the same time - each phase starts on all of them together - with --jobs and --size for each one: a result line for each, and a total.

A raw device (/dev/sdb, /dev/nvme0n1, /dev/rdisk2 on macOS, \\.\PhysicalDrive1 on Windows) is only read, below any filesystem: its own performance. It is opened as the user running shint - which usually takes root, or the disk group on Linux - and shint never asks for privileges. Writing to a device is not in this release.

I/O is direct (O_DIRECT, F_NOCACHE on macOS, unbuffered on Windows), so the disk is measured and not the cache; a filesystem that refuses it is reported in a WARN line, and the run falls back to buffered I/O with an fsync after every write. Writes are random data, stamped so that no two blocks are alike: an array that compresses or deduplicates still has to store them.

The numbers are shint's own - each read or write timed from the call to its return - not the operating system's disk counters, which count at another point and may differ. --jobs is how many I/Os are in flight at once in each directory or device (1 by default).

--rate paces each job to that many I/Os a second, as an application would, instead of as fast as the disk goes. --randombs MIN-MAX picks each I/O's size at random in that range. --smallfiles measures many small files instead of large ones: files created (written whole and fsync'ed), read and deleted a second, each file --size (4K by default, up to 1M).`,
	Args: cobra.MinimumNArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		if diskSeq && diskRand {
			usage("--seq and --rand cannot be used together")
			return
		}
		o := disk.Options{Targets: args, Sequential: diskSeq, Read: diskRead, Write: diskWrite, Mix: -1,
			Jobs: diskJobs, Rate: diskRate, SmallFiles: diskSmall, Duration: time.Duration(diskDuration) * time.Second, Keep: diskKeep,
			Ignored: ignoredFlags(cmd)}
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
		if cmd.Flags().Changed("randombs") {
			lo, hi, found := strings.Cut(diskRandomBS, "-")
			if !found {
				usage("--randombs is MIN-MAX, such as 4K-64K")
				return
			}
			if o.MinBlock, err = lib.ParseByteSize("randombs", lo); err == nil {
				o.MaxBlock, err = lib.ParseByteSize("randombs", hi)
			}
			if err != nil {
				usage(err.Error())
				return
			}
			if o.MaxBlock == 0 {
				usage("--randombs is MIN-MAX, such as 4K-64K: both multiples of 4K between 4K and 64M")
				return
			}
		}
		if cmd.Flags().Changed("size") {
			if o.Size, err = lib.ParseByteSize("size", diskSize); err != nil {
				usage(err.Error())
				return
			}
			if o.Size == 0 {
				usage("--size must be more than 0: the working set, such as 4M or 1G (a file's size with --smallfiles)")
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
	delivers(diskCmd, "json")
	availableWhen(diskCmd, disk.Available)
	// With only devices to measure, nothing is written and no files are made:
	// help leaves out the switches for that, as it leaves out the shared ones
	// disk does not deliver. Typed anyway, --write and --mix are refused and
	// --keep is named as ignored, as before.
	diskCmd.SetHelpFunc(func(cmd *cobra.Command, args []string) {
		if disk.AllDevices(cmd.Flags().Args()) {
			for _, name := range []string{"write", "mix", "smallfiles", "keep"} {
				cmd.Flags().Lookup(name).Hidden = true
			}
		}
		cmd.Parent().HelpFunc()(cmd, args)
	})
	diskCmd.Flags().BoolVar(&diskSeq, "seq", false, "Sequential I/O: each job works through its part from start to end, over and over (1M blocks by default)")
	diskCmd.Flags().BoolVar(&diskRand, "rand", false, "Random I/O, at block-aligned offsets anywhere in the working set (the default; 4K blocks by default)")
	diskCmd.Flags().BoolVar(&diskRead, "read", false, "Only read (a directory's files are filled first, unmeasured); a device is always only read")
	diskCmd.Flags().BoolVar(&diskWrite, "write", false, "Only write, into shint's own files in a directory (refused for a device)")
	diskCmd.Flags().IntVar(&diskMix, "mix", 0, "One mixed phase: this percentage of the I/Os are reads, the rest writes (a directory only)")
	diskCmd.Flags().StringVar(&diskBS, "bs", "", "Size of one I/O: a multiple of 4K up to 64M (default 4K random, 1M with --seq)")
	diskCmd.Flags().StringVar(&diskRandomBS, "randombs", "", "Each I/O's size picked at random between MIN and MAX, such as 4K-64K (multiples of 4K; instead of --bs)")
	diskCmd.Flags().IntVar(&diskJobs, "jobs", 1, "How many I/Os are in flight at once in each directory or device: one worker, and one file in a directory, each")
	diskCmd.Flags().IntVar(&diskRate, "rate", 0, "I/Os a second for each job, paced like an application (files a second with --smallfiles; 0: as fast as it goes)")
	diskCmd.Flags().BoolVar(&diskSmall, "smallfiles", false, "Many small files instead of large ones: create, read and delete files of --size (4K by default), measured in files a second")
	diskCmd.Flags().StringVar(&diskSize, "size", "", "Each directory's working set, the total of its files (default 1G); how much of a device is read (default all of it); a file's size with --smallfiles (default 4K)")
	diskCmd.Flags().IntVar(&diskDuration, "duration", int(disk.DefaultDuration/time.Second), "Seconds each phase runs")
	diskCmd.Flags().BoolVar(&diskKeep, "keep", false, "Leave the directory run's files in place instead of removing them")
}
