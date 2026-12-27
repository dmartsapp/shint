---
title: disk
lead: Measure a disk - IOPS, throughput and latency percentiles - through a directory on it, or by reading the raw device.
description: shint disk measures a disk's IOPS, throughput and latency percentiles with direct I/O, either through a directory (write, then read, in shint's own files) or by reading a raw device, on Linux, macOS, Windows, the BSDs, Solaris and AIX.
section: Commands
order: 15
nav: disk
---

## What it does

"Is the disk slow?" usually takes `fio`, which is not installed, or `dd`, which measures the cache. `shint disk` answers it in one command: how many I/Os a second the disk does, how many bytes a second it moves, and how long each I/O took - as percentiles, because the slow 1% is what an application feels.

It measures one of two things:

- **A directory**: the disk as your files see it, through its filesystem. shint makes a directory of its own inside, fills `--size` of files (1 GiB by default), writes into them for `--duration`, reads them back for `--duration`, and removes them. A directory on a network filesystem - an NFS export, an SMB share, a Windows network drive - measures that filesystem: see [Network filesystems](#network-filesystems-nfs-smb).
- **A raw device** (`/dev/sdb`, `/dev/nvme0n1`, `/dev/rdisk2`, `\\.\PhysicalDrive1`): the disk itself, below any filesystem. A device is **only read**: shint never writes to one. Writing to a device is planned for a later release ([#133](https://github.com/dmartsapp/shint/issues/133)).

Give several directories or devices and they are **measured at the same time**, the way an application spread across disks or shares uses them: see [Several at once](#several-directories-or-devices-at-once). `--smallfiles` measures many small files instead of large ones: see [Small files](#small-files).

I/O is **direct**: it goes to the disk, not the operating system's cache. Otherwise a read of a file that was just written is answered from memory, and the "disk" reads at memory speed.

## Syntax

```bash
shint disk <directory|device> [directory|device]... [--seq|--rand] [--read|--write|--mix PCT] [--bs SIZE|--randombs MIN-MAX] [--jobs N] [--rate N] [--size SIZE] [--duration S] [--keep] [--json]
shint disk <directory> [directory]... --smallfiles [--size SIZE] [--seq|--rand] [--jobs N] [--rate N] [--duration S] [--keep] [--json]
```

| Flag | Default | Meaning |
|---|---|---|
| `--rand` | on | Random I/O: each I/O goes to a random block-aligned offset anywhere in the working set. What a database does. |
| `--seq` | off | Sequential I/O: each job works through its part from start to end, over and over. What a backup or a log does. |
| `--read` | | Only read. A directory's files are still filled first, unmeasured, so there is something to read. A device is always only read. |
| `--write` | | Only write, into shint's own files. Refused for a device. |
| `--mix PCT` | | One mixed phase instead of two: `PCT`% of the I/Os are reads, the rest writes. A directory only. |
| `--bs SIZE` | `4K` random, `1M` sequential | The size of one I/O: a multiple of 4K up to 64M (direct I/O needs whole blocks). `4K`, `64K`, `1M` and plain bytes all work. |
| `--randombs MIN-MAX` | | Each I/O's size picked at random between `MIN` and `MAX`, in 4K steps - `4K-64K`, `8K-1M`. Real applications mix sizes. Instead of `--bs`. |
| `--jobs N` | `1` | How many I/Os are in flight at once **in each directory or device**: each job is one worker doing one I/O at a time, with its own file in a directory. Up to 256. |
| `--rate N` | none | Each job makes at most `N` I/Os a second (files a second with `--smallfiles`), as an application with a steady load does, instead of as many as the disk allows. See [Pacing](#pacing-with-rate). |
| `--smallfiles` | off | Many small files instead of large ones: files created, read and deleted a second. See [Small files](#small-files). |
| `--size SIZE` | `1G` directory, all of a device, `4K` with `--smallfiles` | The working set **of each directory or device**. For a directory, the total of shint's files, split evenly across the jobs. For a device, how much of it, from the start, is read. With `--smallfiles`, one file's size, up to `1M`. |
| `--duration S` | `10` | Seconds each phase runs, from 1 to 3600. |
| `--keep` | off | Leave the directory run's files in place instead of removing them. |

With no direction flag, a directory is written and then read (two phases); `--read --write` does the same. A device is read.

Of the [shared flags](usage.md#flags-shared-by-every-command), only `--json` applies: `disk` does not resolve names, repeat, or wait on a network. `shint disk --help` lists only it; with only devices as targets (`shint disk /dev/sdb --help`), it leaves out `--write`, `--mix`, `--smallfiles` and `--keep` too, since a device is only read.

From v4.7.0, a shared flag you give anyway is named instead of ignored without a word ([#151](https://github.com/dmartsapp/shint/issues/151)): the first `start` line ends with `ignored=` and the flags, in their long form, and `--json` has them as `"params_ignored"`. `--keep` with only devices is named the same way, since a device has no files to keep. Only flags set on the command line count, even at their default value; the exit status does not change.

```text
$ shint disk /data --read --delay 100 -4
... [disk] OK start target=/data kind=directory ... phases=read duration=10s ignored=--delay,--ipv4
$ shint disk /data --read --delay 100 --json | jq -c .params_ignored
["--delay"]
```

`params_ignored` is left out when nothing was ignored.

## What it reports

One result line for each phase and direction (a mixed phase has two: its reads and its writes), for each directory or device; with more than one, a `total` line adds them up (`target=total targets=2`):

| Field | Meaning |
|---|---|
| `ops` | How many I/Os finished in the phase. |
| `iops` | I/Os a second: `ops` divided by the phase's time. |
| `throughput` | Bytes a second: `iops` times `bs`. |
| `p50` `p90` `p99` `p99.9` | The time below which that share of the I/Os finished. `p99=468µs` means 99 in 100 I/Os took at most 468 µs. |
| `max` | The slowest single I/O. |
| `io` | `direct`, or `buffered` when the filesystem refused direct I/O (see below). |
| `filesystem` | On the `start` line and in `--json`, for a directory: its filesystem as the system names it - `ext4`, `xfs`, `apfs`, `zfs`, `ufs`, `NTFS`, `nfs4`, `cifs`, `fuse.sshfs` ... `--json` adds `"network_filesystem": true` for one whose files are on another machine. |

In `--json`, the times are in microseconds under `latency_µs`, with `min` and `avg` too; `throughput_bytes_per_s`, `working_set_bytes` and `block_size_bytes` are in bytes. A total has `"target": "total"`, `"kind": "total"` and `"targets"`, how many it adds up. With `--randombs`, `block_size_bytes` is `0` and `block_size_min_bytes` and `block_size_max_bytes` give the range; with `--rate`, `rate_per_job` says it. With `--smallfiles`, `ops` counts files, `iops` is files a second, and `file_size_bytes` is a file's size.

### How it measures

- **Each I/O is timed by shint**, from the read or write call to its return, with the finest clock the system has - on Windows the performance counter, since Go's own clock there moves only every 0.5 to 15.6 ms. These are not the operating system's disk counters (`iostat`, Performance Monitor), which count at another point - in the driver, and including other programs - and may differ.
- **One job is one I/O at a time.** `--jobs 1` measures latency: what one thread waiting on the disk sees. More jobs keep more I/Os in flight, which is how an SSD or an array reaches its full IOPS. Try `--jobs 8` or `--jobs 32` to find where IOPS stop rising and latency starts to.
- **The data is random and every 4 KiB is different.** Each block is stamped with its offset and a counter, so a disk or array that compresses or deduplicates still has to store every byte. Zeros would make such a disk look much faster than it is.
- **The files are filled before they are measured.** A write into a file that has no blocks yet measures the filesystem allocating them, and a read of one returns zeros without touching the disk. The `filled` line says how long filling took; it is not part of any result.
- **Several targets run together.** Each phase starts on every directory and device at the same moment and ends at the same moment. A device only reads, so it runs with the directories' read phase.
- **Percentiles are within 1%.** Each I/O's time goes into a bucket 1% wide, so a run of any length uses the same small amount of memory. `min` and `max` are exact.
- **It refuses to fill a disk.** A directory run that would leave less than 10% of the filesystem free is refused before anything is written.

### Direct I/O, per system

| System | Direct I/O |
|---|---|
| Linux, FreeBSD, NetBSD, Solaris, illumos, AIX | `O_DIRECT` |
| macOS | `F_NOCACHE` |
| Windows | `FILE_FLAG_NO_BUFFERING` and `FILE_FLAG_WRITE_THROUGH` |
| OpenBSD | None for files: OpenBSD has no direct I/O, so directory runs are buffered. A raw device (`/dev/rsd0c`) has no cache in front of it, so reading one is direct |

A filesystem that refuses direct I/O (some network and FUSE filesystems, and `tmpfs` on Linux before 6.6) is run **buffered**, and a `WARN` line says so. Every write is then followed by an `fsync`, so writes still reach the disk, but reads may be answered from memory: compare them with care.

A directory on a **filesystem in memory** - `tmpfs`, Linux's `ramfs`, OpenBSD's `mfs` - is measured too, but a `WARN` line says the numbers are memory's, not a disk's. A directory on **ZFS** gets a `WARN` too: it may answer reads from its own cache whatever shint asks (see [Good to know](#good-to-know)). Watch for it with `/tmp`: Debian 13, Fedora, Arch, Solaris and illumos keep it on `tmpfs`. Linux 6.6 and later accept direct I/O there and ignore it, so the line says `io=direct` while no disk is involved.

## Examples

### A directory: random 4K writes, then reads

```bash
shint disk /var/lib/postgresql --size 256M --duration 3
```

```text
Sun Dec 13 00:06:35 CST 2026: [disk] OK start target=/var/lib/postgresql kind=directory io=direct working_set=256MiB pattern=random bs=4KiB jobs=1 phases=write,read duration=3s
Sun Dec 13 00:06:35 CST 2026: [disk] OK filled target=/var/lib/postgresql files=1 size=256MiB time=85ms
Sun Dec 13 00:06:38 CST 2026: [disk] OK write target=/var/lib/postgresql io=direct pattern=random bs=4KiB jobs=1 ops=26531 iops=8843.3 throughput=34.5MiB/s p50=100.3µs p90=110.8µs p99=468.8µs p99.9=595.3µs max=960.1µs time=3s
Sun Dec 13 00:06:41 CST 2026: [disk] OK read target=/var/lib/postgresql io=direct pattern=random bs=4KiB jobs=1 ops=39955 iops=13317.6 throughput=52.0MiB/s p50=76.7µs p90=81.4µs p99=91.7µs p99.9=178.6µs max=389.8µs time=3s
Sun Dec 13 00:06:41 CST 2026: [disk] OK removed files=/var/lib/postgresql/shint-disk-1706669311
Sun Dec 13 00:06:41 CST 2026: [disk] OK done targets=1 total_time=6.099s
```

A laptop SSD, one I/O at a time: about 8,800 writes and 13,300 reads a second, with half of all reads done in 77 µs. The writes have a longer tail - 1 in 100 took more than 468 µs - which is the SSD stopping to manage its flash.

### Sequential reads: how fast can it stream?

```bash
shint disk /data --seq --read
```

```text
Sun Dec 13 00:06:44 CST 2026: [disk] OK read target=/data io=direct pattern=sequential bs=1MiB jobs=1 ops=9411 iops=3136.7 throughput=3.1GiB/s p50=308.7µs p90=351.3µs p99=403.8µs p99.9=834.9µs max=4.84ms time=3s
```

With `--seq` the block size is 1 MiB, so the number to read is `throughput`.

### A database-like mix, four I/Os in flight

```bash
shint disk /data --mix 70 --jobs 4
```

```text
Sun Dec 13 00:06:47 CST 2026: [disk] OK read (mixed, 70% reads) target=/data io=direct pattern=random bs=4KiB jobs=4 ops=74343 iops=24780.1 throughput=96.8MiB/s p50=70.8µs p90=102.3µs p99=497.7µs p99.9=3.53ms max=30.6ms time=3s
Sun Dec 13 00:06:47 CST 2026: [disk] OK write (mixed, 70% reads) target=/data io=direct pattern=random bs=4KiB jobs=4 ops=32018 iops=10672.2 throughput=41.7MiB/s p50=95.4µs p90=131.2µs p99=528.3µs p99.9=3.23ms max=30.66ms time=3s
```

Reads and writes run together and are reported apart: reads slow down when writes compete with them, which a read-only run would not show.

### A raw device

```bash
sudo shint disk /dev/nvme1n1 --duration 30
```

A device is read from the start, across all of it unless `--size` says less. It is opened as the user running shint, which usually takes root. shint never asks for privileges itself; without them the run stops with:

```text
Sun Dec 13 00:06:47 CST 2026: [disk] ERROR cannot read target=/dev/nvme1n1 error="open /dev/nvme1n1: permission denied - reading a raw device needs root, or the disk group; shint never asks for privileges"
```

| System | Device names | Who may read one |
|---|---|---|
| Linux | `/dev/sdb`, `/dev/nvme0n1`, `/dev/vdb` | root, or the `disk` group |
| macOS | `/dev/rdisk2` (the `r` is the raw device; `/dev/disk2` goes through the cache) | root |
| FreeBSD | `/dev/ada0`, `/dev/da0`, `/dev/nvd0` | root, or the `operator` group |
| NetBSD, OpenBSD | `/dev/rwd0d`, `/dev/rsd0c` | root, or the `operator` group |
| Solaris, illumos | `/dev/rdsk/c0t0d0p0` | root |
| Windows | `\\.\PhysicalDrive1` | an elevated (Administrator) prompt |

### Network filesystems: NFS, SMB

A directory is measured through whatever is mounted there. When that is a network filesystem, the run measures **that filesystem's performance as this machine sees it**: the server's storage, the server's cache and the network between, together - which is usually the question ("is the NAS slow, or is it us?"). shint reads the filesystem's type and says so. For an NFS export mounted at `/mnt/nas`, the first lines read:

```bash
shint disk /mnt/nas/scratch --size 1G
```

```text
Sun Dec 13 01:20:04 CST 2026: [disk] OK network filesystem target=/mnt/nas/scratch filesystem=nfs4 note="this run measures the network filesystem as this machine sees it - the server's storage, its cache and the network between - not a local disk"
Sun Dec 13 01:20:04 CST 2026: [disk] OK start target=/mnt/nas/scratch kind=directory filesystem=nfs4 io=direct working_set=1GiB pattern=random bs=4KiB jobs=1 phases=write,read duration=10s
```

It is recognised by name: NFS (`nfs`, `nfs4`), SMB (`cifs`, `smb3`, `smbfs`), AFP, WebDAV, 9p, Ceph, GlusterFS, Lustre, AFS, and FUSE filesystems that reach another machine (`fuse.sshfs`, `rclone`, `s3fs`, `gcsfuse`); on Windows, any network drive or `\\server\share`. With `--json` every result has `"filesystem"` and `"network_filesystem": true`, so runs against a share can be told apart from local ones later.

Reading the numbers:

- **The latency includes the round trip.** Each I/O is at least one request to the server and its answer, so `p50` is never below the network's round-trip time. On a LAN that is a few hundred microseconds; across sites, milliseconds.
- **The client may cache.** Linux's NFS client honours `O_DIRECT`: each I/O goes to the server. Other clients decide for themselves what to do with shint's direct-I/O request, and a share mounted with client-side caching (`cache=loose` for CIFS, `fsc` for NFS) can answer reads locally. A `p50` below the network's round trip means the client answered.
- **The server caches too.** A working set that fits in the server's memory measures its cache, not its disks: make `--size` larger than the server's RAM to measure the disks behind it.
- **`--jobs` matters more than on a local disk.** One job waits a round trip for every I/O; NFS and SMB servers are built to work on many requests at once. `--jobs 8` or `--jobs 32` shows what the share can really do.
- **The 10% free-space rule** is checked against what the server reports for the share.

### Several directories or devices at once

```bash
shint disk /data /logs --jobs 4 --size 512M --write
```

Each one gets its own files, its own 4 jobs and its own 512 MiB, and both are measured at once: 8 I/Os in flight in all. Each has its own result line, and a `total` line adds them up. Here both are on one laptop SSD:

```text
Sun Dec 13 01:54:57 CST 2026: [disk] OK write target=/data io=direct pattern=random bs=4KiB jobs=4 ops=49076 iops=16356.5 throughput=63.9MiB/s p50=126.1µs p90=533.6µs p99=638.2µs p99.9=786.5µs max=1.48ms time=3s
Sun Dec 13 01:54:57 CST 2026: [disk] OK write target=/logs io=direct pattern=random bs=4KiB jobs=4 ops=49425 iops=16472.7 throughput=64.3MiB/s p50=124.8µs p90=533.6µs p99=638.2µs p99.9=802.3µs max=1.5ms time=3s
Sun Dec 13 01:54:57 CST 2026: [disk] OK write target=total targets=2 io=direct pattern=random bs=4KiB jobs=8 ops=98501 iops=32829.1 throughput=128.2MiB/s p50=124.8µs p90=533.6µs p99=638.2µs p99.9=794.4µs max=1.5ms time=3s
```

Two directories on the **same** disk share it: each gets about half, and the total is what the disk does with both. Directories on different disks show whether the machine can drive them all at once - the controller, the bus or the network to a share is often the limit before the disks are. The 10% free-space rule is checked for each one. A directory or device that cannot be used is reported, and the others still run (the exit status is then 1).

### Pacing with --rate

Without `--rate`, each job makes I/Os as fast as the disk answers: the disk's limit. An application rarely does - a database under a steady load makes a few hundred I/Os a second, and what matters is their latency at that load.

```bash
shint disk /data --rate 500 --jobs 4 --duration 60
```

Each of the 4 jobs makes at most 500 I/Os a second: 2,000 a second in all. If the `iops` reached is lower, the disk could not keep up. A job that falls behind carries on from where it is; it does not burst to catch up. Latency is still each I/O's own time, not the time it waited for its turn.

### Mixed I/O sizes with --randombs

```bash
shint disk /data --mix 70 --randombs 4K-128K --jobs 8
```

Each I/O's size is picked at random between 4K and 128K, in 4K steps, and the offset is random within the job's file. `throughput` then reflects the average size, about the middle of the range. With `--seq`, each job still works through its file from start to end, each I/O picking its own size.

### Small files

```bash
shint disk /var/spool/mail --smallfiles --jobs 4
```

A mail spool, a build tree or a package cache is many small files, each made, written whole and closed. Its limit is usually the filesystem's own work for each file - its metadata and its journal - not how fast the disk moves bytes. `--smallfiles` measures that, in three phases of `--duration` each, every job in a directory of its own:

| Phase | Each file | Reported |
|---|---|---|
| `create` | open a new file, write it whole, `fsync`, close | files a second, and the time for the whole of it |
| `read` | open, read it whole, close: the files `create` made, in random order (`--seq`: in the order they were made) | files a second |
| `delete` | remove it | files a second; ends early when the files are gone |

```text
Sun Dec 13 01:51:43 CST 2026: [disk] OK create target=/var/spool/mail io=direct file_size=4KiB jobs=4 files=206 files_per_s=203.8 throughput=815.3KiB/s p50=18.99ms p90=28ms p99=35.18ms p99.9=35.18ms max=35.18ms time=1.011s
Sun Dec 13 01:51:44 CST 2026: [disk] OK read target=/var/spool/mail io=direct file_size=4KiB jobs=4 files=16412 files_per_s=16407.1 throughput=64.1MiB/s p50=201.2µs p90=478.2µs p99=698µs p99.9=834.9µs max=1.27ms time=1s
Sun Dec 13 01:51:44 CST 2026: [disk] OK delete target=/var/spool/mail io=direct file_size=4KiB jobs=4 files=206 files_per_s=11097.6 p50=318µs p90=555.2µs p99=826.7µs p99.9=885.6µs max=885.6µs time=19ms
```

A file is 4K by default; `--size` sets another, up to `1M`. A size that is not a whole number of 4K blocks (`--size 1500`) cannot be direct, so its files are written buffered, as most programs write small files, and a `WARN` says reads may come from memory. Creating stops, with a `WARN`, before the files would leave less than 10% of the filesystem free. `--keep` leaves the files and skips `delete`. `--smallfiles` takes directories only, and not `--read`, `--write`, `--mix`, `--bs` or `--randombs`.

On macOS, `fsync` is a full flush to the disk's own storage (`F_FULLFSYNC`), so `create` there is much slower than on other systems: that is the real cost of a durable file on a Mac.

### In a script

```bash
shint disk /data --read --json | jq '.stats[0].latency_µs.p99'
```

## Exit status

- `0` when every phase of every target ran.
- `1` when a target could not be used (it does not exist, it cannot be opened, it is a regular file), was refused (too little free space, a write to a device, `--size` smaller than one block per job), an I/O failed, or the run was stopped with `Ctrl+C` - which prints what the phase had done so far and removes shint's files.
- `2` for using it wrongly: `--seq` with `--rand`, `--mix` with `--read` or `--write`, a `--bs` that is not a multiple of 4K up to 64M, `--bs` with `--randombs`, a `--randombs` that is not `MIN-MAX` in 4K multiples, `--jobs` outside 1-256, `--rate` outside 0-1000000, `--duration` outside 1-3600, `--smallfiles` with `--read`, `--write`, `--mix`, `--bs` or `--randombs`, or with a `--size` over 1M.

## Good to know

- **Measure the disk, not the cache in front of it.** A working set that fits in a drive's or a RAID controller's own cache measures that cache. Direct I/O skips the operating system's cache, but no program can skip the disk's. Make `--size` several times larger than any cache you know of.
- **ZFS caches anyway, and a `WARN` says so.** Before OpenZFS 2.3 (FreeBSD 14, most Linux distributions until 2025) ZFS takes `O_DIRECT` without complaint and still reads through its own cache, the ARC, so the run says `io=direct` while reads come from memory: on a FreeBSD 14 VM, 4K random reads took 2.4 µs. From 2.3 on it honours direct I/O only for whole records, so a 4K I/O on the default 128K `recordsize` is still cached. Use a `--size` larger than the machine's memory, or a `--bs` of the dataset's `recordsize` on OpenZFS 2.3 and later.
- **macOS's `F_NOCACHE` is a request, not a rule.** A few I/Os may still be served from memory, which shows as a `min` of a few microseconds. The percentiles are not affected by a few of them.
- **SSDs slow down as they fill.** A new or freshly trimmed SSD writes far faster than one that has been full for a while. A 10-second run measures the first; for the second, run long (`--duration 600`) on a large working set and watch the `progress` lines.
- **Other programs share the disk.** shint counts only its own I/Os, but a busy disk is slower for everyone. Measure when it is quiet, or measure exactly because it is not.
- **A network filesystem is measured end to end**: the server's disk, its cache and the network between. The run says so; see [Network filesystems](#network-filesystems-nfs-smb).
