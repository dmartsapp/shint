"""speed and listen speed: a listener on this machine and the client against it over loopback,
in each direction, with several streams and over UDP; the listener's limits and refusals; and
the flags each one must refuse. Loopback says nothing about a real path's speed: these check
that the numbers are there and add up, not what they are."""
import json
import threading
import time

from cases_listen import finish, free_port, start_listener
from runner import add, add_func, spawn

GROUP = "V speed"
QUICK = ["--duration", "1"]


def case(cid, fn, **kw):
    add_func("V." + cid, fn, group=GROUP, **kw)


def usage(cid, args, says):
    add("V." + cid, args, rc=2, contains=[says], max=5, group=GROUP)


def listener(extra=(), count=1):
    """Start `listen speed` on a free port; retry when another case took the port first."""
    for _ in range(4):
        port = free_port()
        p, read = start_listener(["listen", "speed", str(port), "--bind", "127.0.0.1",
                                  "--count", str(count)] + list(extra))
        if p.poll() is not None and "address already in use" in read()[0]:
            continue
        return port, p, read
    raise RuntimeError("no free port for the listener")


def ended(p, read, problems, must_end=True):
    """The listener's output, after it ended by itself (its --count) or was stopped."""
    how, out, err = finish(p, read)
    if "panic" in out + err or "goroutine " in err:
        problems.append("panic in the listener")
    if must_end and how != 0:
        problems.append("listener did not end by itself after its --count (%s)" % how)
    return out


def client(port, args, timeout=30):
    return spawn(["speed", "127.0.0.1", str(port)] + list(args), timeout=timeout)


def need(problems, text, wants, what):
    for w in wants:
        if w not in text:
            problems.append("%s lacks %r" % (what, w))


def doc(out, problems):
    try:
        return json.loads(out)
    except ValueError as e:
        problems.append("--json output is not JSON: %s" % e)
        return None


def run_one(args, wants=(), listen_extra=(), listen_wants=(), check=None):
    """One test against a fresh listener (--count 1): the client exits 0, its output has
    wants, the listener's has listen_wants, and check(client_output) finds no problems."""
    def fn():
        problems = []
        port, p, read = listener(listen_extra)
        rc, out, err, _ = client(port, args)
        log = ended(p, read, problems)
        if rc != 0:
            problems.append("client exit %s: %s" % (rc, (out + err).strip()[-300:]))
        need(problems, out, wants, "client output")
        need(problems, log, listen_wants, "listener log")
        if check and rc == 0:
            problems.extend(check(out) or [])
        return problems
    return fn


def flows(*want):
    """--json: the stats are these directions, each with bytes, a rate and as many intervals as seconds."""
    def check(out):
        problems = []
        d = doc(out, problems)
        if d is None:
            return problems
        stats = d.get("stats") or []
        got = [s.get("direction") for s in stats]
        if got != list(want):
            return ["directions %s, want %s" % (got, list(want))]
        for s in stats:
            if not s.get("bytes") or not s.get("bits_per_s"):
                problems.append("%s: no bytes or rate: %s" % (s["direction"], s))
            if s.get("sent_bytes", 0) < s.get("bytes", 0):
                problems.append("%s: received %s bytes but sent only %s" % (s["direction"], s.get("bytes"), s.get("sent_bytes")))
            if not s.get("intervals"):
                problems.append("%s: no intervals" % s["direction"])
        return problems
    return check


case("tcp-upload", run_one(QUICK, wants=["start server=", "direction=upload", "interval ", "result ", "bitrate=", "sent="],
                           listen_wants=["listening ", "test client=", "direction=upload", "protocol=tcp"]))
case("tcp-reverse", run_one(QUICK + ["--reverse"], wants=["result direction=download"],
                            listen_wants=["direction=download"]))
case("tcp-bidir-json", run_one(QUICK + ["--bidir", "--json"], check=flows("upload", "download")))
case("tcp-upload-json", run_one(QUICK + ["--json"], check=flows("upload")))


def streams_check(out):
    problems = []
    d = doc(out, problems)
    if d is None:
        return problems
    st = d["stats"][0].get("streams") or []
    if [s.get("stream") for s in st] != [1, 2, 3, 4]:
        return ["streams %s, want 1-4" % [s.get("stream") for s in st]]
    total = sum(s.get("bytes", 0) for s in st)
    if total != d["stats"][0]["bytes"]:
        problems.append("the streams' bytes add to %d, the total says %d" % (total, d["stats"][0]["bytes"]))
    return problems


case("four-streams-json", run_one(QUICK + ["--streams", "4", "--json"], check=streams_check))
case("four-streams-text", run_one(QUICK + ["-P", "4"], wants=["stream direction=upload stream=1", "stream=4", "result "]))


def udp_check(rate):
    def check(out):
        problems = []
        d = doc(out, problems)
        if d is None:
            return problems
        s = d["stats"][0]
        for k in ("datagrams", "lost", "loss_percent", "out_of_order", "jitter_µs", "sent_datagrams"):
            if k not in s:
                problems.append("UDP stats lack %s" % k)
        if problems:
            return problems
        if s["sent_datagrams"] < 1 or s["datagrams"] > s["sent_datagrams"]:
            problems.append("received %d of %d datagrams" % (s["datagrams"], s["sent_datagrams"]))
        if s["lost"] != s["sent_datagrams"] - s["datagrams"]:
            problems.append("lost %d, but sent %d and received %d" % (s["lost"], s["sent_datagrams"], s["datagrams"]))
        # paced: the sender's rate is the one asked for, give or take
        sent_bps = s["sent_bytes"] * 8 / (s["duration_µs"] / 1e6)
        if not rate * 0.8 <= sent_bps <= rate * 1.2:
            problems.append("sent at %.0f bit/s, asked for %d" % (sent_bps, rate))
        if d["input_params"]["speed"]["protocol"] != "udp":
            problems.append("settings say protocol %s" % d["input_params"]["speed"]["protocol"])
        return problems
    return check


case("udp-upload-json", run_one(QUICK + ["--udp", "--bitrate", "20M", "--json"], check=udp_check(20e6),
                                listen_wants=["protocol=udp", "upload_loss="]))
case("udp-reverse-json", run_one(QUICK + ["-u", "-R", "-b", "20M", "--json"], check=udp_check(20e6)))
case("udp-text", run_one(QUICK + ["-u", "-b", "5M"], wants=["lost=", "jitter=", "datagrams="]))
case("udp-small-datagrams", run_one(QUICK + ["-u", "-b", "2M", "--bs", "100", "--json"], check=udp_check(2e6)))


def intervals_check(out):
    problems = []
    d = doc(out, problems)
    if d is None:
        return problems
    iv = d["stats"][0]["intervals"]
    if len(iv) != 4:
        return ["%d intervals for 2s at 0.5s, want 4" % len(iv)]
    omitted = [i.get("omitted", False) for i in iv]
    if omitted != [True, True, False, False]:
        problems.append("omitted flags %s, want the first second's two" % omitted)
    kept = sum(i["bytes"] for i in iv if not i.get("omitted"))
    if kept != d["stats"][0]["bytes"]:
        problems.append("the kept intervals add to %d, the total says %d" % (kept, d["stats"][0]["bytes"]))
    return problems


case("intervals-and-omit", run_one(["--duration", "2", "--interval", "0.5", "--omit", "1", "--json"],
                                   check=intervals_check))
case("paced-tcp", run_one(QUICK + ["--bitrate", "50M", "--json"],
                          check=lambda out: (lambda s: [] if 30e6 <= s["bits_per_s"] <= 60e6 else
                                             ["paced at 50M, got %.0f bit/s" % s["bits_per_s"]])(json.loads(out)["stats"][0])))


def listener_json():
    problems = []
    port, p, read = listener(["--json"], count=2)
    client(port, QUICK)
    client(port, QUICK + ["-u", "-b", "5M"])
    log = ended(p, read, problems)
    events = []
    for line in log.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            problems.append("a line that is not JSON: %r" % line[:120])
    if len(events) != 2:
        return problems + ["%d test lines, want 2" % len(events)]
    for e, proto in zip(events, ("tcp", "udp")):
        if not e.get("client", "").startswith("127.0.0.1:"):
            problems.append("client %r" % e.get("client"))
        if (e.get("settings") or {}).get("protocol") != proto:
            problems.append("settings %s, want protocol %s" % (e.get("settings"), proto))
        if not e.get("stats"):
            problems.append("no stats in %s" % e)
    return problems


case("listener-json", listener_json)


def refused(cid, limit, args, says):
    """A test over the listener's limit is refused, on both sides, with the reason; the
    refusal does not count towards --count, so one good test still ends the listener."""
    def fn():
        problems = []
        port, p, read = listener(limit)
        rc, out, err, secs = client(port, args)
        if rc != 1:
            problems.append("refused client exit %s, want 1" % rc)
        need(problems, out, ["refused server=", says], "client output")
        if "the server refused the test" in out:
            problems.append("the reason repeats 'the server refused the test'")
        if secs > 5:
            problems.append("the refusal took %.1fs" % secs)
        rc2, out2, _, _ = client(port, QUICK)
        if rc2 != 0:
            problems.append("a good test after the refusal: exit %s %s" % (rc2, out2.strip()[-200:]))
        log = ended(p, read, problems)
        need(problems, log, ["WARN refused client=", says, "done tests=1 failed=0 refused=1"], "listener log")
        return problems
    case(cid, fn)


refused("refuse-too-long", ["--max-duration", "1"], ["--duration", "2"], "at most 1s")
refused("refuse-too-many-streams", ["--max-streams", "2"], QUICK + ["-P", "3"], "streams")
refused("refuse-too-fast", ["--max-bitrate", "10M"], QUICK + ["-u", "-b", "20M"], "at most 10000000 bits per second")


def busy():
    """One test at a time: a second client while one runs is told to try later."""
    problems = []
    port, p, read = listener()
    first = {}
    t = threading.Thread(target=lambda: first.update(r=client(port, ["--duration", "3"])))
    t.start()
    time.sleep(1)
    rc, out, _, _ = client(port, QUICK)
    t.join()
    log = ended(p, read, problems)
    if rc != 1 or "another test" not in out:
        problems.append("second client: exit %s %r, want refused with 'another test'" % (rc, out.strip()[-200:]))
    if first.get("r", (None,))[0] != 0:
        problems.append("the first test did not finish: %s" % (first.get("r"),))
    need(problems, log, ["refused=1", "tests=1"], "listener log")
    return problems


case("busy-refuses-a-second-test", busy)


def no_listener():
    rc, out, err, secs = spawn(["speed", "127.0.0.1", str(free_port())] + QUICK, timeout=20)
    problems = []
    if rc != 1:
        problems.append("exit %s, want 1" % rc)
    if "failed server=" not in out or "refused" not in out.lower():
        problems.append("output %r" % out.strip()[-200:])
    if secs > 5:
        problems.append("took %.1fs" % secs)
    return problems


case("nothing-listening", no_listener)


def interrupted():
    """Ctrl+C during a test: the client says so and exits 1, the listener carries on."""
    import signal
    import subprocess
    import env
    problems = []
    port, p, read = listener(count=2)
    c = subprocess.Popen([env.BIN, "speed", "127.0.0.1", str(port), "--duration", "10"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(1.5)
    c.send_signal(signal.SIGINT)
    try:
        out, _ = c.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        c.kill()
        return ["the client did not stop on Ctrl+C"]
    if c.returncode != 1 or "interrupted" not in out:
        problems.append("client exit %s %r" % (c.returncode, out.strip()[-200:]))
    rc, out2, _, _ = client(port, QUICK)
    if rc != 0:
        problems.append("the listener did not take the next test: %s" % out2.strip()[-200:])
    log = ended(p, read, problems)
    need(problems, log, ["test failed client=", "done tests=2 failed=1"], "listener log")
    return problems


case("interrupt-client", interrupted, needs=("unix",))

# usage errors: no listener needed, each says what is wrong
usage("udp-needs-bitrate", ["speed", "127.0.0.1", "--udp"], "--udp needs --bitrate")
usage("reverse-and-bidir", ["speed", "127.0.0.1", "-R", "--bidir"], "cannot be used together")
usage("streams-zero", ["speed", "127.0.0.1", "-P", "0"], "--streams must be 1 to 128")
usage("streams-too-many", ["speed", "127.0.0.1", "-P", "129"], "--streams must be 1 to 128")
usage("duration-zero", ["speed", "127.0.0.1", "--duration", "0"], "--duration must be at least")
usage("interval-too-short", ["speed", "127.0.0.1", "--interval", "0.01"], "--interval must be at least")
usage("omit-whole-test", ["speed", "127.0.0.1", "--duration", "2", "--omit", "2"], "--omit must be")
usage("bitrate-bogus", ["speed", "127.0.0.1", "-b", "fast"], "--bitrate must be a rate")
usage("udp-datagram-too-big", ["speed", "127.0.0.1", "-u", "-b", "1M", "--bs", "70000"], "--bs for UDP")
usage("tcp-block-too-big", ["speed", "127.0.0.1", "--bs", "1G"], "--bs for TCP")
usage("bad-port", ["speed", "127.0.0.1", "70000"], "port")
usage("no-host", ["speed"], "accepts between 1 and 2 arg")
usage("listen-max-streams-zero", ["listen", "speed", "--max-streams", "0"], "--max-streams must be 1 to 128")
usage("listen-max-duration-zero", ["listen", "speed", "--max-duration", "0"], "--max-duration must be at least")
usage("listen-max-bitrate-zero", ["listen", "speed", "--max-bitrate", "0"], "--max-bitrate must be more than 0")
usage("listen-bad-port", ["listen", "speed", "0"], "port")
