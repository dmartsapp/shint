package disk

import (
	"math"
	"time"
)

// A histogram of I/O times: constant memory however many I/Os a run makes, and
// mergeable, so each worker keeps its own and the phase adds them up at the end.
// Buckets grow by 1% from 100 ns, so a percentile is within about 1% of the true
// value; min, max and the sum are kept exactly. 2400 buckets reach past 30
// minutes - an I/O stuck longer than that lands in the last one.
const (
	histFloor   = 100 // ns: everything faster shares the first bucket
	histGrowth  = 1.01
	histBuckets = 2400
)

var logGrowth = math.Log(histGrowth)

type histogram struct {
	counts   [histBuckets]int64
	n        int64
	sum      time.Duration
	min, max time.Duration
	bytes    int64
}

func bucketOf(d time.Duration) int {
	if d < histFloor {
		return 0
	}
	i := int(math.Log(float64(d)/histFloor)/logGrowth) + 1
	if i >= histBuckets {
		return histBuckets - 1
	}
	return i
}

// valueOf is a bucket's representative time: the geometric middle of its range.
func valueOf(i int) time.Duration {
	if i == 0 {
		return histFloor
	}
	return time.Duration(histFloor * math.Pow(histGrowth, float64(i)-0.5))
}

func (h *histogram) add(d time.Duration, bytes int) {
	h.counts[bucketOf(d)]++
	if h.n == 0 || d < h.min {
		h.min = d
	}
	if d > h.max {
		h.max = d
	}
	h.n++
	h.sum += d
	h.bytes += int64(bytes)
}

func (h *histogram) merge(o *histogram) {
	if o.n == 0 {
		return
	}
	for i, c := range o.counts {
		h.counts[i] += c
	}
	if h.n == 0 || o.min < h.min {
		h.min = o.min
	}
	if o.max > h.max {
		h.max = o.max
	}
	h.n += o.n
	h.sum += o.sum
	h.bytes += o.bytes
}

// percentile is the time below which a fraction p of the I/Os finished, kept
// within [min, max] so a bucket's middle never reports a time no I/O took.
func (h *histogram) percentile(p float64) time.Duration {
	if h.n == 0 {
		return 0
	}
	rank := int64(math.Ceil(p * float64(h.n)))
	switch {
	case rank <= 1:
		return h.min // the fastest and the slowest I/O are known exactly
	case rank >= h.n:
		return h.max
	}
	var seen int64
	for i, c := range h.counts {
		seen += c
		if seen >= rank {
			v := valueOf(i)
			if v < h.min {
				return h.min
			}
			if v > h.max {
				return h.max
			}
			return v
		}
	}
	return h.max
}

func (h *histogram) avg() time.Duration {
	if h.n == 0 {
		return 0
	}
	return h.sum / time.Duration(h.n)
}
