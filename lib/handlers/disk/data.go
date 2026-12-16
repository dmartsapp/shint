package disk

import (
	crand "crypto/rand"
	"encoding/binary"
	"math/rand/v2"
	"unsafe"
)

// What shint writes: data a storage array can neither compress nor deduplicate.
// diskhugger wrote the string "maal" over and over, which an array that
// compresses or deduplicates barely has to store. shint copies from a pool of
// random bytes, starting somewhere different for every write, and stamps every
// 4 KiB of what it writes with that block's offset and a counter, so no two
// blocks of a run are the same.

const (
	poolSize  = 8 << 20 // random bytes to copy writes from
	stampSize = 4096    // every this many bytes carries its own offset and counter
)

type pool []byte

func newPool() pool {
	var seed [32]byte
	_, _ = crand.Read(seed[:]) // never fails (Go 1.24+); a zero seed would still be random-looking
	p := make(pool, poolSize)
	r := rand.NewChaCha8(seed)
	_, _ = r.Read(p)
	return p
}

// fill writes into buf what the I/O at offset off, the counter-th of its worker,
// puts on the disk.
func (p pool) fill(buf []byte, off int64, counter uint64) {
	start := int((counter * 7919 * stampSize) % uint64(len(p)-stampSize)) //nolint:gosec // G115: less than len(p), so an int
	for done := 0; done < len(buf); {
		n := copy(buf[done:], p[start:])
		done += n
		start = 0
	}
	for k := 0; k+16 <= len(buf); k += stampSize {
		binary.LittleEndian.PutUint64(buf[k:], uint64(off)+uint64(k)) //nolint:gosec // G115: an offset in the file, not negative
		binary.LittleEndian.PutUint64(buf[k+8:], counter)
	}
}

// alignedBuffer is size bytes whose first byte sits on a multiple of align in
// memory: direct I/O needs the buffer, not only the offset and the length, aligned.
func alignedBuffer(size, align int) []byte {
	raw := make([]byte, size+align)
	off := 0
	if r := int(uintptr(unsafe.Pointer(&raw[0])) % uintptr(align)); r != 0 { //nolint:gosec // G103: only the address, to align the buffer
		off = align - r
	}
	return raw[off : off+size : off+size]
}
