package disk

import (
	"encoding/binary"
	"errors"
	"os"
	"path/filepath"
	"testing"

	"golang.org/x/sys/unix"
)

func TestTheSizeFromADisklabel(t *testing.T) {
	label := make([]byte, disklabelSize)
	le := binary.LittleEndian
	le.PutUint32(label[0:], diskMagic)
	le.PutUint32(label[dlMagic2:], diskMagic)
	le.PutUint32(label[dlSecSize:], 512)
	le.PutUint32(label[dlSecPerUnit:], 41943040) // 20 GiB of 512-byte sectors
	size, logical, err := labelSize(label)
	if err != nil || size != 20<<30 || logical != 512 {
		t.Errorf("size %d logical %d err %v", size, logical, err)
	}
	le.PutUint16(label[dlSecPerUnitHi:], 1) // past 2^32 sectors: 2 TiB more
	if size, _, _ = labelSize(label); size != 20<<30+(1<<32)*512 {
		t.Errorf("with the high sector bits: %d", size)
	}
	le.PutUint32(label[dlSecSize:], 1<<20) // no disk has megabyte sectors
	if _, _, err = labelSize(label); err == nil {
		t.Error("a 1 MiB sector was read")
	}
	le.PutUint32(label[dlSecSize:], 1<<16) // 2^48 - 1 sectors of 64 KiB: past an int64
	le.PutUint16(label[dlSecPerUnitHi:], 0xffff)
	le.PutUint32(label[dlSecPerUnit:], 0xffffffff)
	if size, _, err = labelSize(label); err == nil {
		t.Errorf("a size that wraps was read: %d", size)
	}
	le.PutUint32(label[dlSecSize:], 512)
	le.PutUint32(label[dlMagic2:], 0)
	if _, _, err = labelSize(label); err == nil {
		t.Error("a label without its second magic number was read")
	}
}

func TestTheIoctlReachesTheKernel(t *testing.T) {
	// A regular file has no disklabel: the kernel says ENOTTY. ENOSYS would mean the call
	// never got there (OpenBSD removed syscall(2) in 7.5).
	f, err := os.Create(filepath.Join(t.TempDir(), "plain"))
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = f.Close() }()
	var label [disklabelSize]byte
	if err := diskIoctl(f, diocGDInfo, &label); !errors.Is(err, unix.ENOTTY) {
		t.Errorf("DIOCGDINFO on a regular file: %v, want ENOTTY", err)
	}
}

func TestARawDeviceIsDirectAndAFileIsNot(t *testing.T) {
	f, direct, note, err := openFile("/dev/null", false) // a character device anyone may open
	if err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	if !direct || note != "" {
		t.Errorf("a character device: direct %v note %q", direct, note)
	}
	f, direct, note, err = openFile(filepath.Join(t.TempDir(), "file"), true)
	if err != nil {
		t.Fatal(err)
	}
	_ = f.Close()
	if direct || note == "" {
		t.Errorf("a file: direct %v note %q", direct, note)
	}
}
