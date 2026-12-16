package disk

import (
	"encoding/binary"
	"errors"
	"math"
	"os"
	"unsafe"

	"golang.org/x/sys/unix"
)

// OpenBSD has no direct I/O: files are buffered, with an fsync after every write. A raw
// disk (/dev/rsd0c, a character device) is the exception: nothing caches between it and
// the disk, so reading it is direct. The block device (/dev/sd0c) goes through the cache.
func openFile(path string, create bool) (*os.File, bool, string, error) {
	f, direct, note, err := openWith(path, create, 0, "this system has no direct I/O")
	if err == nil && !create {
		if fi, e := f.Stat(); e == nil && fi.Mode()&os.ModeCharDevice != 0 {
			return f, true, "", nil
		}
	}
	return f, direct, note, err
}

// OpenBSD's disklabel, which x/sys/unix does not define: the ioctls and the offsets of
// the fields used, from <sys/disklabel.h> and <sys/dkio.h> on OpenBSD 8.0 (struct
// disklabel is 1172 bytes there; the ioctl number encodes that size).
const (
	diocGDInfo      = 0x44946465 // DIOCGDINFO: the disk's label
	diocGPDInfo     = 0x44946472 // DIOCGPDINFO: the label made from the device itself
	disklabelSize   = 1172
	diskMagic       = 0x82564557
	dlSecSize       = 40  // u_int32_t d_secsize
	dlSecPerUnit    = 60  // u_int32_t d_secperunit, the low 32 bits of the sector count
	dlSecPerUnitHi  = 112 // u_int16_t d_secperunith, the high 16 bits
	dlMagic2        = 132 // u_int32_t d_magic2
	errNoDisklabel  = "the device has no disklabel"
	errBadDisklabel = "the device's disklabel is not one this build reads"
)

// deviceInfo: a disk's size and sector size from its disklabel. OpenBSD's raw disks
// (/dev/rsd0c) are character devices, which do not answer a seek to the end.
func deviceInfo(f *os.File) (size int64, logical int, err error) {
	var label [disklabelSize]byte
	if e := diskIoctl(f, diocGDInfo, &label); e != nil {
		if e = diskIoctl(f, diocGPDInfo, &label); e != nil {
			if s := seekSize(f); s > 0 {
				return s, 0, nil
			}
			return 0, 0, errors.New(errNoDisklabel + ": " + e.Error())
		}
	}
	return labelSize(label[:])
}

// labelSize reads the size and sector size out of a disklabel.
func labelSize(label []byte) (size int64, logical int, err error) {
	le := binary.LittleEndian
	if len(label) < disklabelSize || le.Uint32(label[0:]) != diskMagic || le.Uint32(label[dlMagic2:]) != diskMagic {
		return 0, 0, errors.New(errBadDisklabel)
	}
	secsize := le.Uint32(label[dlSecSize:])
	sectors := uint64(le.Uint16(label[dlSecPerUnitHi:]))<<32 | uint64(le.Uint32(label[dlSecPerUnit:]))
	// A size past what an int64 holds, or a sector over 64 KiB, is not a real
	// disk's: it would wrap.
	if secsize == 0 || sectors == 0 || secsize > 1<<16 || sectors > math.MaxInt64/uint64(secsize) {
		return 0, 0, errors.New(errBadDisklabel)
	}
	return int64(sectors * uint64(secsize)), int(secsize), nil //nolint:gosec // G115: checked above to fit
}

// diskIoctl makes an ioctl that fills label. OpenBSD has no syscall(2) since 7.5, so it
// goes through x/sys/unix's libc ioctl; IoctlSetWinsize is the exported call that hands the
// kernel a pointer as it is, and the kernel writes the label into the buffer behind it.
func diskIoctl(f *os.File, req uint, label *[disklabelSize]byte) error {
	return unix.IoctlSetWinsize(int(f.Fd()), req, (*unix.Winsize)(unsafe.Pointer(label))) //nolint:gosec // G103: the label's buffer, for the kernel to fill
}
