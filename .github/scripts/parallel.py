#!/usr/bin/env python3
"""Run shell commands side by side, and print their output as if they had run one after another.

    python3 .github/scripts/parallel.py [--jobs N] -- "command one" "command two" ...

Each command runs in `bash -c`, with its output (stdout and stderr together) kept until it
is its turn: the first command's output is printed as soon as it ends, the second's once the
first's is out, and so on - so the log reads exactly like a run in sequence, which is what
`make attest` builds its signed report from (each `==> stage` block stays whole), while the
waiting is spent in parallel. A failed command's output is printed like any other, and at
the end every failed command is named; the exit status is 1 if any failed, else 0.

--jobs: how many at once (default: PARALLEL_JOBS, else the number of CPUs). PARALLEL_JOBS=1
runs them one at a time - the way make check ran until v4.6.0.

Standard library only, like the other scripts here.
"""
import argparse
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor


def run(cmd):
    t = time.time()
    p = subprocess.run(["bash", "-c", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout, time.time() - t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=int(os.environ.get("PARALLEL_JOBS") or os.cpu_count() or 1))
    ap.add_argument("commands", nargs="+")
    a = ap.parse_args(argv)
    if a.jobs < 1:
        ap.error("--jobs must be at least 1")

    out = sys.stdout.buffer
    lock = threading.Lock()
    failed = []
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        futures = [ex.submit(run, c) for c in a.commands]
        for cmd, f in zip(a.commands, futures):      # in order: each waits for the one before
            rc, data, secs = f.result()
            with lock:
                out.write(data)
                out.flush()
            if rc != 0:
                failed.append((cmd, rc, secs))
    if failed:
        for cmd, rc, secs in failed:
            print("parallel: FAILED (exit %d, %.0fs): %s" % (rc, secs, cmd), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
