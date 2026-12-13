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

I/O is **direct**: it goes to the disk, not the operating system's cache. Otherwise a read of a file that was just written is answered from memory, and the "disk" reads at memory speed.

## Syntax

```bash
shint disk <directory|device>... [--seq|--rand] [--read|--write|--mix PCT] [--bs SIZE] [--jobs N] [--size SIZE] [--duration S] [--keep] [--json]
```

| Flag | Default | Meaning |
|---|---|---|
| `--rand` | on | Random I/O: each I/O goes to a random block-aligned offset anywhere in the working set. What a database does. |
| `--seq` | off | Sequential I/O: each job works through its part from start to end, over and over. What a backup or a log does. |
| `--read` | | Only read. A directory's files are still filled first, unmeasured, so there is something to read. A device is always only read. |
| `--write` | | Only write, into shint's own files. Refused for a device. |
| `--mix PCT` | | One mixed phase instead of two: `PCT`% of the I/Os are reads, the rest writes. A directory only. |
| `--bs SIZE` | `4K` random, `1M` sequential | The size of one I/O: a multiple of 4K up to 64M (direct I/O needs whole blocks). `4K`, `64K`, `1M` and plain bytes all work. |
| `--jobs N` | `1` | How many I/Os are in flight at once: each job is one worker doing one I/O at a time, with its own file in a directory. Up to 256. |
| `--size SIZE` | `1G` directory, all of a device | The working set. For a directory, the total of shint's files, split evenly across the jobs. For a device, how much of it, from the start, is read. |
| `--duration S` | `10` | Seconds each phase runs, from 1 to 3600. |
| `--keep` | off | Leave the directory run's files in place instead of removing them. |

With no direction flag, a directory is written and then read (two phases); `--read --write` does the same. A device is read.

Of the [shared flags](usage.md#flags-shared-by-every-command), only `--json` applies: `disk` does not resolve names, repeat, or wait on a network.

## What it reports

One result line for each phase and direction (a mixed phase has two: its reads and its writes):

| Field | Meaning |
|---|---|
| `ops` | How many I/Os finished in the phase. |
| `iops` | I/Os a second: `ops` divided by the phase's time. |
| `throughput` | Bytes a second: `iops` times `bs`. |
| `p50` `p90` `p99` `p99.9` | The time below which that share of the I/Os finished. `p99=468µs` means 99 in 100 I/Os took at most 468 µs. |
| `max` | The slowest single I/O. |
| `io` | `direct`, or `buffered` when the filesystem refused direct I/O (see below). |
| `filesystem` | On the `start` line and in `--json`, for a directory: its filesystem as the system names it - `ext4`, `xfs`, `apfs`, `zfs`, `ufs`, `NTFS`, `nfs4`, `cifs`, `fuse.sshfs` ... `--json` adds `"network_filesystem": true` for one whose files are on another machine. |

In `--json`, the times are in microseconds under `latency_µs`, with `min` and `avg` too; `throughput_bytes_per_s`, `working_set_bytes` and `block_size_bytes` are in bytes.

### How it measures

- **Each I/O is timed by shint**, from the read or write call to its return. These are not the operating system's disk counters (`iostat`, Performance Monitor), which count at another point - in the driver, and including other programs - and may differ.
- **One job is one I/O at a time.** `--jobs 1` measures latency: what one thread waiting on the disk sees. More jobs keep more I/Os in flight, which is how an SSD or an array reaches its full IOPS. Try `--jobs 8` or `--jobs 32` to find where IOPS stop rising and latency starts to.
- **The data is random and every 4 KiB is different.** Each block is stamped with its offset and a counter, so a disk or array that compresses or deduplicates still has to store every byte. Zeros would make such a disk look much faster than it is.
- **The files are filled before they are measured.** A write into a file that has no blocks yet measures the filesystem allocating them, and a read of one returns zeros without touching the disk. The `filled` line says how long filling took; it is not part of any result.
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
Sun Dec 13 00:06:35 CST 2026: [disk] OK filled files=1 size=256MiB time=85ms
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

### In a script

```bash
shint disk /data --read --json | jq '.stats[0].latency_µs.p99'
```

## Exit status

- `0` when every phase of every target ran.
- `1` when a target could not be used (it does not exist, it cannot be opened, it is a regular file), was refused (too little free space, a write to a device, `--size` smaller than one block per job), an I/O failed, or the run was stopped with `Ctrl+C` - which prints what the phase had done so far and removes shint's files.
- `2` for using it wrongly: `--seq` with `--rand`, `--mix` with `--read` or `--write`, a `--bs` that is not a multiple of 4K up to 64M, `--jobs` outside 1-256, `--duration` outside 1-3600.

## Good to know

- **Measure the disk, not the cache in front of it.** A working set that fits in a drive's or a RAID controller's own cache measures that cache. Direct I/O skips the operating system's cache, but no program can skip the disk's. Make `--size` several times larger than any cache you know of.
- **ZFS caches anyway, and a `WARN` says so.** Before OpenZFS 2.3 (FreeBSD 14, most Linux distributions until 2025) ZFS takes `O_DIRECT` without complaint and still reads through its own cache, the ARC, so the run says `io=direct` while reads come from memory: on a FreeBSD 14 VM, 4K random reads took 2.4 µs. From 2.3 on it honours direct I/O only for whole records, so a 4K I/O on the default 128K `recordsize` is still cached. Use a `--size` larger than the machine's memory, or a `--bs` of the dataset's `recordsize` on OpenZFS 2.3 and later.
- **macOS's `F_NOCACHE` is a request, not a rule.** A few I/Os may still be served from memory, which shows as a `min` of a few microseconds. The percentiles are not affected by a few of them.
- **SSDs slow down as they fill.** A new or freshly trimmed SSD writes far faster than one that has been full for a while. A 10-second run measures the first; for the second, run long (`--duration 600`) on a large working set and watch the `progress` lines.
- **Other programs share the disk.** shint counts only its own I/Os, but a busy disk is slower for everyone. Measure when it is quiet, or measure exactly because it is not.
- **A network filesystem is measured end to end**: the server's disk, its cache and the network between. The run says so; see [Network filesystems](#network-filesystems-nfs-smb).
