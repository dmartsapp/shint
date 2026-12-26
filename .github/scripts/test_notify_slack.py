#!/usr/bin/env python3
"""Tests for notify-slack.py: the result of every part, the message, the failure issue,
the posting, that its lists match release.yaml (the rc run) and final.yaml (the final
run), and that the webhook URL can never end up
in the repository. No network beyond a local server.

    python3 .github/scripts/test_notify_slack.py
"""
import contextlib
import glob
import importlib.util
import io
import json
import os
import re
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
spec = importlib.util.spec_from_file_location("notify_slack", os.path.join(HERE, "notify-slack.py"))
ns = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ns)

TAG, REPO, SHA = "v4.5.0", "dmartsapp/shint", "6607f211d296a90bb0a40ff92d278ef8aaf8e8ae"
SERVER = "https://github.com"
RELEASE_URL = "https://github.com/dmartsapp/shint/releases/tag/v4.5.0"
RC_URL = "https://github.com/dmartsapp/shint/releases/tag/v4.5.0-rc.2"


def build(kind, results):
    """NEEDS as the run sends it: every part passed, unless a result is given (keyword
    names use _ for -). In the run's order: a part not given is skipped when a part it
    needs did not pass, as GitHub does - except where release.yaml's `if:` lets it run
    (release-files, gate-outputs and rc-gate go on without a Docker Hub image that was
    skipped)."""
    ns.use(kind)
    out = {}
    for part, _, _ in ns.PARTS:
        key = part.replace("-", "_")
        if key in results:
            r = results[key]
        else:
            def ok(dep):
                d = out[dep]["result"]
                return d == "success" or (dep == "docker-hub" and d == "skipped" and part in ("release-files", "gate-outputs", "rc-gate"))
            r = "success" if all(ok(d) for d in ns.NEEDS_OF[part]) else "skipped"
        out[part] = {"result": r, "outputs": {}}
    out["verify-tag"]["outputs"] = {"tag": "v4.5.0", "version": "4.5.0", "minor": "4.5", "major": "4"}
    return out


def needs(**results):
    """The final run's NEEDS (final.yaml)."""
    out = build("final", results)
    if out["publish"]["result"] == "success":
        out["publish"]["outputs"] = {"url": RELEASE_URL}
    return out


def rc_needs(**results):
    """The rc run's NEEDS (release.yaml)."""
    out = build("rc", results)
    if out["github-release"]["result"] == "success":
        out["github-release"]["outputs"] = {"url": "https://github.com/dmartsapp/shint/releases/tag/untagged-1", "assets": "73"}
    if out["rc-gate"]["result"] == "success":
        out["rc-gate"]["outputs"] = {"url": RC_URL}
    out["vulncheck"]["outputs"] = {"vulnerabilities": "0"}
    out["docker-hub"]["outputs"] = {"digest": "sha256:" + "ab" * 32}   # only the digest: the name holds a secret (#162)
    return out


def with_rc(n, rc="v4.5.0-rc.2"):
    n["verify-tag"]["outputs"]["rc"] = rc
    return n


def job(name, conclusion="success", failed_step=None, start="2026-11-30T10:00:00Z", end="2026-11-30T10:01:30Z", jid=1):
    steps = [{"name": "Set up job", "conclusion": "success"}]
    if failed_step:
        steps.append({"name": failed_step, "conclusion": "failure"})
    return {"name": name, "conclusion": conclusion, "steps": steps, "started_at": start, "completed_at": end,
            "html_url": "%s/%s/actions/runs/9/job/%d" % (SERVER, REPO, jid)}


# The rc run's jobs, and the final run's.
JOBS = [job("Verify v4.5.0-rc.2 (stamped, attested, on its line, tag free)", end="2026-11-30T10:00:05Z", jid=1),
        job("golangci-lint", start="2026-11-30T10:00:10Z", end="2026-11-30T10:00:50Z", jid=2),
        job("Build linux/amd64", start="2026-11-30T10:01:00Z", end="2026-11-30T10:02:00Z", jid=3),
        job("Build linux/arm64", start="2026-11-30T10:01:00Z", end="2026-11-30T10:02:30Z", jid=4),
        job("Docker Hub image", start="2026-11-30T10:01:00Z", end="2026-11-30T10:08:00Z", jid=5)]
FINAL_JOBS = [job("Verify v4.5.0 (on its published rc)", end="2026-11-30T10:00:05Z", jid=1),
              job("Gate 2 (final): release v4.5.0 from v4.5.0-rc.2", start="2026-11-30T10:00:10Z", end="2026-11-30T10:00:40Z", jid=2),
              job("Publish v4.5.0", start="2026-11-30T10:00:50Z", end="2026-11-30T10:01:50Z", jid=3),
              job("Homebrew tap", start="2026-11-30T10:02:00Z", end="2026-11-30T10:08:00Z", jid=4)]


def payload(n, jobs=None, release_url=RELEASE_URL, issue=None):
    ns.use(ns.kind_of(n))
    if jobs is None:
        jobs = JOBS if ns.KIND == "rc" else FINAL_JOBS
    return ns.build_payload(TAG, REPO, SHA, "release: things (v4.5.0)", "farhansabbir", SERVER, "9", n, jobs, release_url, issue)


def body_of(p):
    return p["attachments"][0]["blocks"][2]["text"]["text"]


class ResultTests(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(ns.classify(needs()), ("published", len(ns.FINAL_PARTS)))
        self.assertEqual(ns.classify(needs(publish="failure"))[0], "failed")
        self.assertEqual(ns.classify(needs(verify_tag="failure"))[0], "refused")
        self.assertEqual(ns.classify({})[0], "refused")                              # nothing known: nothing claimed
        # the rc run: its success is the rc out as a pre-release
        self.assertEqual(ns.classify(rc_needs()), ("rc-out", len(ns.RC_PARTS)))
        self.assertEqual(ns.classify(rc_needs(lint="failure"))[0], "failed")
        self.assertEqual(ns.classify(rc_needs(ghcr="cancelled"))[0], "failed")
        self.assertEqual(ns.classify(rc_needs(rc_gate="failure"))[0], "unapproved")
        self.assertEqual(ns.classify(rc_needs(assure_rc="failure"))[0], "rc-out")  # a report after it went out
        self.assertEqual(ns.classify(rc_needs(verify_tag="failure"))[0], "refused")

    def test_the_run_is_told_by_its_jobs(self):
        self.assertEqual(ns.kind_of(needs()), "final")
        self.assertEqual(ns.kind_of(rc_needs()), "rc")
        self.assertEqual(ns.kind_of({}), "rc")

    def test_parse_needs(self):
        self.assertEqual(ns.parse_needs('{"lint": {"result": "failure", "outputs": {}}}'), {"lint": {"result": "failure", "outputs": {}}})
        self.assertEqual(ns.parse_needs("not json"), {})
        self.assertEqual(ns.parse_needs(""), {})

    def test_a_skipped_part_says_which_part_it_needed(self):
        n = needs(publish="failure")
        self.assertEqual(ns.why_skipped("homebrew", n), "GitHub release published did not pass (failure)")
        n = rc_needs(binaries="failure")
        self.assertEqual(ns.why_skipped("github-release", n), "Binaries did not pass (failure)")
        self.assertEqual(ns.why_skipped("rc-gate", n), "The rc's draft was skipped")
        # a skipped job's start and end are the same moment: no "0s" next to it (seen in the rehearsal)
        jobs = [job("Attestations, SBOMs and reports", "skipped", start="2026-11-30T10:05:00Z", end="2026-11-30T10:05:00Z")]
        line = [l for l in ns.part_lines(n, jobs, slack=False) if l.startswith("| [Attestations")][0]
        self.assertNotIn("0s", line)

    def test_failed_steps_name_each_failed_leg(self):
        ns.use("rc")
        jobs = [job("Build linux/arm64", "failure", "Build the binary"), job("Build linux/amd64"),
                job("Build aix/ppc64", "failure")]
        self.assertEqual(ns.failed_steps("binaries", jobs), ["Build linux/arm64 › Build the binary", "Build aix/ppc64"])
        many = [job("Build x/%d" % i, "failure") for i in range(6)]
        self.assertEqual(ns.failed_steps("binaries", many)[-1], "+2 more")

    def test_durations(self):
        ns.use("rc")
        self.assertEqual(ns.human(372), "6m 12s")
        self.assertEqual(ns.human(45), "45s")
        self.assertIsNone(ns.human(None))
        self.assertEqual(ns.part_duration("binaries", JOBS), 90)                     # first leg's start to last leg's end
        self.assertIsNone(ns.part_duration("ghcr", JOBS))

    def test_published(self):
        self.assertEqual(ns.published(needs()), ["GitHub release published", "Docker Hub tags", "GHCR tags", "Homebrew tap", "apt and dnf repository"])
        # Only the publish phase publishes: no approval publishes nothing more.
        self.assertEqual(ns.published(needs(approve="failure")), [])
        # the rc run publishes the pre-release, at Gate 1, and nothing else
        self.assertEqual(ns.published(rc_needs()), ["the rc pre-release"])
        self.assertEqual(ns.published(rc_needs(binaries="failure")), [])
        self.assertEqual(ns.published(rc_needs(rc_gate="failure")), [])
        # A failure after the release went out: the rest is still out.
        ns.use("final")
        self.assertEqual(ns.published(needs(homebrew="failure")), ["GitHub release published", "Docker Hub tags", "GHCR tags", "apt and dnf repository"])

    def test_the_homebrew_line_names_the_formula(self):
        self.assertEqual(ns.extra_for("homebrew", {"formula": "shint 4.5.0"}), "shint 4.5.0")
        self.assertIsNone(ns.extra_for("homebrew", {}))

    def test_the_packages_line_names_the_repository(self):
        self.assertEqual(ns.extra_for("package-repo", {"repo": "shint 4.5.0"}), "shint 4.5.0 in pkg.dmarts.app")
        self.assertIsNone(ns.extra_for("package-repo", {}))

    def test_the_winget_line_says_what_happened(self):
        pr = "https://github.com/microsoft/winget-pkgs/pull/1"
        self.assertEqual(ns.extra_for("winget", {"state": "submitted", "pr": pr}), "submitted, waiting for Microsoft's review: " + pr)
        self.assertEqual(ns.extra_for("winget", {"state": "not-yet", "pr": ""}), "not in winget yet (the first version is submitted by hand)")
        self.assertIsNone(ns.extra_for("winget", {}))


class MessageTests(unittest.TestCase):
    def test_published(self):
        p = payload(needs())
        att = p["attachments"][0]
        self.assertEqual(att["color"], ns.GREEN)
        head = att["blocks"][0]["text"]["text"]
        self.assertIn("shint v4.5.0 is released", head)
        self.assertIn("All %d parts passed" % len(ns.FINAL_PARTS), head)
        self.assertIn("finished in 8m 00s", head)
        body = body_of(p)
        order = [body.index(label) for _, _, label in ns.FINAL_PARTS]
        self.assertEqual(order, sorted(order), "parts are listed in the workflow's order")
        self.assertEqual(body.count(":white_check_mark:"), len(ns.FINAL_PARTS))
        self.assertIn("version 4.5.0", body)
        self.assertIn("<%s/%s/actions/runs/9/job/3|GitHub release published>" % (SERVER, REPO), body)   # a single job links to itself
        buttons = att["blocks"][-1]["elements"]
        self.assertEqual([b["text"]["text"] for b in buttons], ["Release notes", "The run"])
        self.assertTrue(buttons[1]["url"].endswith("/actions/runs/9"))
        self.assertIn("/commit/" + SHA, json.dumps(p))

    def test_an_rc_out_as_a_pre_release(self):
        p = payload(with_rc(rc_needs()), release_url=None)
        att = p["attachments"][0]
        self.assertEqual(att["color"], ns.GREEN)
        head = att["blocks"][0]["text"]["text"]
        self.assertIn("*shint v4.5.0-rc.2 is out as a pre-release* - a candidate for v4.5.0", head)
        self.assertIn("All %d parts passed" % len(ns.RC_PARTS), head)
        self.assertIn("v4.5.0 waits for its tag and Gate 2", head)
        body = body_of(p)
        order = [body.index(label) for _, _, label in ns.RC_PARTS]
        self.assertEqual(order, sorted(order), "parts are listed in the workflow's order")
        self.assertIn("73 files", body)
        self.assertIn("`" + "ab" * 6 + "`", body)                                   # the image digest, short
        self.assertIn("1m 30s", body)                                                # the binaries' span
        self.assertIn("<%s/%s/actions/runs/9/job/2|golangci-lint>" % (SERVER, REPO), body)
        buttons = att["blocks"][-1]["elements"]
        self.assertEqual([(b["text"]["text"], b["url"]) for b in buttons][0], ("The pre-release", RC_URL))
        self.assertEqual([b["text"]["text"] for b in buttons], ["The pre-release", "The run"])
        self.assertIn("Tag *v4.5.0-rc.2*", json.dumps(p))

    def test_a_failure_names_what_failed_what_was_skipped_and_what_went_out(self):
        n = rc_needs(binaries="failure")
        jobs = JOBS + [job("Build aix/ppc64", "failure", "Build the binary", jid=8)]
        p = payload(n, jobs=jobs, release_url=None, issue="120")
        att = p["attachments"][0]
        self.assertEqual(att["color"], ns.RED)
        head = att["blocks"][0]["text"]["text"]
        self.assertIn("the release failed", head)
        self.assertIn("published: nothing", head)                                   # a failed build publishes nothing
        body = body_of(p)
        self.assertIn(":x:  *Binaries*", body)
        self.assertIn("`Build aix/ppc64 › Build the binary`", body)
        self.assertIn("skipped: Binaries did not pass (failure)", body)
        names = [b["text"]["text"] for b in att["blocks"][-1]["elements"]]
        self.assertEqual(names, ["The run", "Failure issue #120"])                  # no release, so no release button

    def test_a_refused_tag(self):
        # GitHub reports every job after a failed one as skipped
        n = {part: {"result": "skipped", "outputs": {}} for part, _, _ in ns.RC_PARTS}
        n["verify-tag"]["result"] = "failure"
        p = payload(n, jobs=[], release_url=None)
        head = p["attachments"][0]["blocks"][0]["text"]["text"]
        self.assertIn("the release was refused", head)
        self.assertIn("An rc run is started by a tag vX.Y.Z-rc.N", head)
        self.assertIn(":fast_forward:  *golangci-lint*  ·  skipped: Release checks did not pass (failure)", body_of(p))
        n = {part: {"result": "skipped", "outputs": {}} for part, _, _ in ns.FINAL_PARTS}
        n["verify-tag"]["result"] = "failure"
        p = payload(n, jobs=[], release_url=None)
        head = p["attachments"][0]["blocks"][0]["text"]["text"]
        self.assertIn("A final run is started by the tag vX.Y.Z on the commit of its newest rc", head)
        self.assertIn(":fast_forward:  *Gate 2: the final approval*  ·  skipped: Release checks did not pass (failure)", body_of(p))
        self.assertEqual(ns.classify({})[0], "refused")   # and with nothing known, nothing is claimed

    def test_built_but_not_approved(self):
        # Gate 1 rejected (or the run cancelled there): everything built, nothing published.
        p = payload(rc_needs(rc_gate="failure"), release_url=None)
        att = p["attachments"][0]
        self.assertEqual(att["color"], ns.AMBER)
        head = att["blocks"][0]["text"]["text"]
        self.assertIn("was built but not published", head)
        self.assertIn("Gate 1 (rc) did not pass", head)
        self.assertIn("published: nothing", head)
        self.assertIn("skipped: Gate 1: the rc pre-release did not pass (failure)", body_of(p))
        self.assertEqual(ns.classify(rc_needs(rc_gate="cancelled"))[0], "unapproved")

    def test_rc_published_but_not_released(self):
        # Gate 2 rejected: the rc is a pre-release, the release is not out.
        p = payload(needs(approve="failure"), release_url=None)
        head = p["attachments"][0]["blocks"][0]["text"]["text"]
        self.assertEqual(p["attachments"][0]["color"], ns.AMBER)
        self.assertIn("was not released", head)
        self.assertIn("Gate 2 (final) did not pass", head)
        self.assertIn("published: nothing more - the rc stays a pre-release", head)
        self.assertEqual(ns.classify(needs(approve="cancelled"))[0], "unapproved")

    def test_the_message_names_the_rc(self):
        # Two rcs of one version can be in flight: each message says which one it is.
        head = lambda p: p["attachments"][0]["blocks"][0]["text"]["text"]
        self.assertIn("*shint v4.5.0-rc.2 was built but not published*", head(payload(with_rc(rc_needs(rc_gate="failure")), release_url=None)))
        self.assertIn("*shint v4.5.0-rc.2 is out as a pre-release*", head(payload(with_rc(rc_needs()), release_url=None)))
        self.assertIn("*shint v4.5.0 (v4.5.0-rc.2) - the release failed*", head(payload(with_rc(rc_needs(lint="failure")), release_url=None)))
        self.assertIn("v4.5.0-rc.2 is a pre-release", head(payload(with_rc(needs(approve="failure")), release_url=None)))
        self.assertIn("*shint v4.5.0 (v4.5.0-rc.2) - the release failed*", head(payload(with_rc(needs(publish="failure")), release_url=None)))
        self.assertIn("*shint v4.5.0 is released* from v4.5.0-rc.2 - not everything went out: winget pull request", head(payload(with_rc(needs(winget="failure")))))
        self.assertIn("*shint v4.5.0 is released* from v4.5.0-rc.2", head(payload(with_rc(needs()))))

    def test_a_part_after_the_release_that_failed_leaves_it_released(self):
        # #162: v4.6.0 was out - release, binaries, apt, Homebrew - while its Docker Hub
        # tags failed; the run said "the release failed" and nothing was announced.
        for part in ("docker_hub_tags", "ghcr_tags", "homebrew", "package_repo", "winget"):
            n = needs(**{part: "failure"})
            self.assertEqual(ns.classify(n)[0], "partial", part)
            p = payload(n)
            head = p["attachments"][0]["blocks"][0]["text"]["text"]
            self.assertEqual(p["attachments"][0]["color"], ns.AMBER)
            self.assertIn("*shint v4.5.0 is released* - not everything went out: %s" % ns.LABEL[part.replace("_", "-")], head)
            self.assertIn("re-run the failed jobs once fixed", head)
            self.assertIn("Release notes", json.dumps(p))
            self.assertEqual(ns.not_out(n), [ns.NOT_OUT[part.replace("_", "-")]])
        self.assertEqual(ns.not_out(needs()), [])
        self.assertEqual(ns.not_out(needs(docker_hub_tags="skipped")), [])    # no Docker Hub there: not a gap
        # Before publish, a failure is still a failed release; the assurance report after
        # it is not a part people get shint through.
        self.assertEqual(ns.classify(needs(publish="failure"))[0], "failed")
        self.assertEqual(ns.classify(needs(assure="failure"))[0], "published")

    def test_a_skipped_docker_hub_is_not_a_gap(self):
        # A rehearsal repository or a fork has no Docker Hub: the release is still whole there.
        n = rc_needs(docker_hub="skipped")
        self.assertEqual(n["rc-gate"]["result"], "success")
        self.assertEqual(ns.classify(n)[0], "rc-out")
        self.assertEqual(ns.classify(needs(docker_hub_tags="skipped"))[0], "published")
        # ...but a Docker Hub image that failed is.
        self.assertEqual(ns.classify(rc_needs(docker_hub="failure"))[0], "failed")

    def test_an_older_line_skips_homebrew_and_winget(self):
        # Only the newest line goes to Homebrew and winget (#171): skipped on an older
        # line, they are not a gap - on the newest, they are.
        n = needs(homebrew="skipped", winget="skipped")
        self.assertEqual(ns.classify(n)[0], "partial")
        n["verify-tag"]["outputs"]["newest"] = "false"
        self.assertEqual(ns.classify(n)[0], "published")
        self.assertEqual(ns.not_out(n), [])
        n["verify-tag"]["outputs"]["newest"] = "true"
        self.assertEqual(ns.not_out(n), [ns.NOT_OUT["homebrew"], ns.NOT_OUT["winget"]])

    def test_slack_limits(self):
        many = [job("Build x/%d %s" % (i, "y" * 80), "failure", "Build the binary " * 5) for i in range(30)]
        p = payload(rc_needs(binaries="failure", github_release="skipped"), jobs=many, release_url=None)
        blocks = p["attachments"][0]["blocks"]
        self.assertLessEqual(len(blocks), 50)
        for b in blocks:
            if b["type"] == "section":
                self.assertLessEqual(len(b["text"]["text"]), 3000)
        self.assertEqual(json.loads(json.dumps(p)), p)

    def test_long_subject_is_cut(self):
        p = ns.build_payload(TAG, REPO, SHA, "x" * 500, "a", SERVER, "9", needs(), FINAL_JOBS, None, None)
        self.assertLess(len(p["attachments"][0]["blocks"][3]["elements"][0]["text"]), 300)


class IssueTests(unittest.TestCase):
    def test_the_issue_lists_every_part_and_the_failed_step(self):
        n = rc_needs(binaries="failure")
        jobs = JOBS + [job("Build aix/ppc64", "failure", "Build the binary", jid=8)]
        body = ns.issue_body(TAG, SHA, SERVER, REPO, "9", n, jobs)
        self.assertTrue(body.startswith("### CI failure: Release v4.5.0\n"))
        self.assertIn("%s/%s/actions/runs/9" % (SERVER, REPO), body)
        self.assertIn("The rc run (release.yaml) failed on `v4.5.0`", body)
        self.assertIn("**Published:** nothing.", body)
        self.assertIn("| Binaries | ❌ failure · 2m 30s - failed in `Build aix/ppc64 › Build the binary` |", body)
        self.assertIn("| The rc's draft | ⏭️ skipped: Binaries did not pass (failure) |", body)
        self.assertEqual(body.count("\n| "), len(ns.PARTS) + 1)                      # the header and a row per part

    def test_main_writes_the_issue_body_and_posts_nothing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "issue.md")
        n = rc_needs(lint="failure")
        env = {"REPO": REPO, "TAG": TAG, "SHA": SHA, "RUN_ID": "9", "NEEDS": json.dumps(n), "ISSUE_BODY": path,
               "SLACK_WEBHOOK_URL": "http://127.0.0.1:9/services/TSECRET/BSECRET/XSECRET"}
        calls = []

        def gh(args):
            calls.append(args)
            return {"jobs": [job("golangci-lint", "failure", "golangci-lint", jid=2)]}
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ns.main(env, gh=gh), 0)
        with open(path, encoding="utf-8") as f:
            body = f.read()
        self.assertIn("failed in `golangci-lint › golangci-lint`", body)
        self.assertIn("**Published:** nothing.", body)
        self.assertEqual(calls, [["api", "repos/%s/actions/runs/9/jobs?per_page=100" % REPO]])


class FakeSlack(BaseHTTPRequestHandler):
    replies = []   # (status, body) served in turn; the last one repeats
    seen = []

    def do_POST(self):
        FakeSlack.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        status, body = FakeSlack.replies[min(len(FakeSlack.seen) - 1, len(FakeSlack.replies) - 1)]
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


class PostTests(unittest.TestCase):
    def serve(self, replies):
        FakeSlack.replies, FakeSlack.seen = replies, []
        server = HTTPServer(("127.0.0.1", 0), FakeSlack)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        # a URL that looks like a real webhook, so a leak into the output is visible
        return "http://127.0.0.1:%d/services/TSECRET/BSECRET/XSECRETXSECRET" % server.server_address[1]

    def call(self, fn):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            result = fn()
        return result, out.getvalue()

    def test_ok(self):
        url = self.serve([(200, "ok")])
        result, out = self.call(lambda: ns.post(url, {"text": "hi"}, sleep=lambda s: None))
        self.assertTrue(result)
        self.assertEqual(FakeSlack.seen, [{"text": "hi"}])
        self.assertNotIn("SECRET", out)

    def test_a_message_slack_refuses_is_not_retried(self):
        url = self.serve([(400, "invalid_payload")])
        result, out = self.call(lambda: ns.post(url, {"text": "hi"}, sleep=lambda s: None))
        self.assertFalse(result)
        self.assertEqual(len(FakeSlack.seen), 1)
        self.assertIn("400", out)
        self.assertNotIn("SECRET", out)

    def test_a_server_error_is_retried(self):
        url = self.serve([(500, "oops"), (500, "oops"), (200, "ok")])
        result, out = self.call(lambda: ns.post(url, {"text": "hi"}, sleep=lambda s: None))
        self.assertTrue(result)
        self.assertEqual(len(FakeSlack.seen), 3)

    def test_unreachable(self):
        url = "http://127.0.0.1:9/services/TSECRET/BSECRET/XSECRET"
        result, out = self.call(lambda: ns.post(url, {"text": "hi"}, attempts=2, sleep=lambda s: None))
        self.assertFalse(result)
        self.assertNotIn("SECRET", out)

    def test_main_without_a_webhook_posts_nothing_and_succeeds(self):
        calls = []
        result, out = self.call(lambda: ns.main({"REPO": REPO, "TAG": TAG, "SHA": SHA}, gh=lambda a: calls.append(a)))
        self.assertEqual(result, 0)
        self.assertEqual(calls, [])
        self.assertIn("not set", out)

    def gh_for(self, created, jobs=JOBS):
        def gh(args):
            if args[0] == "api" and "/actions/runs/" in args[1]:
                return {"jobs": jobs}
            if args[0] == "api" and "/commits/" in args[1]:
                return {"message": "release: a thing (v4.5.0)\n\nbody"}
            if args[:2] == ["api", "graphql"]:
                query = next(a for a in args if a.startswith("query="))
                if "createDiscussion" in query:
                    created.append(next(a for a in args if a.startswith("body=")))
                    return {"data": {"createDiscussion": {"discussion": {"url": "https://github.com/dmartsapp/shint/discussions/99"}}}}
                return {"data": {"repository": {"id": "R_1", "discussionCategories": {"nodes": [{"id": "C_1", "name": "Announcements"}]},
                                                "discussions": {"nodes": []}}}}
            raise RuntimeError("not needed")
        return gh

    def announce_env(self, n, url=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = tmp.name
        with open(os.path.join(d, "CHANGELOG.md"), "w") as f:
            f.write(CHANGELOG.replace("## v4.0.6 ", "## v4.5.0 "))
        os.mkdir(os.path.join(d, "releases"))
        with open(os.path.join(d, "releases", TAG + ".md"), "w") as f:
            f.write("# shint v4.5.0 - released\n\nSummary: Two wrong answers fixed\n")
        env = {"REPO": REPO, "TAG": TAG, "SHA": SHA, "RUN_ID": "9", "ACTOR": "farhansabbir", "NEEDS": json.dumps(n),
               "ANNOUNCE_DISCUSSIONS": "1", "CHANGELOG": os.path.join(d, "CHANGELOG.md"), "RELEASES_DIR": os.path.join(d, "releases")}
        if url:
            env["SLACK_WEBHOOK_URL"] = url
        return env

    def test_main_end_to_end_announces_a_published_release(self):
        url = self.serve([(200, "ok")])
        created = []
        result, out = self.call(lambda: ns.main(self.announce_env(needs(), url), gh=self.gh_for(created), sleep=lambda s: None))
        self.assertEqual(result, 0, out)
        self.assertEqual(len(FakeSlack.seen), 2)                     # the result, then the announcement
        self.assertIn("released", FakeSlack.seen[0]["text"])
        self.assertIn("release: a thing (v4.5.0)", json.dumps(FakeSlack.seen[0]))
        self.assertIn(RELEASE_URL, json.dumps(FakeSlack.seen[0]))   # the release's URL came from publish's output
        self.assertEqual(FakeSlack.seen[1]["text"], "shint v4.5.0 is out: Two wrong answers fixed")
        self.assertEqual(len(created), 1)
        self.assertIn("Announced in Discussions", out)
        self.assertNotIn("SECRET", out)

    def test_main_never_announces_a_failed_release(self):
        url = self.serve([(200, "ok")])
        created = []
        n = needs(publish="failure")
        n["report-failure"] = {"result": "success", "outputs": {"issue": "121"}}
        result, out = self.call(lambda: ns.main(self.announce_env(n, url), gh=self.gh_for(created), sleep=lambda s: None))
        self.assertEqual(result, 0, out)
        self.assertEqual(len(FakeSlack.seen), 1)
        self.assertIn("failed", FakeSlack.seen[0]["text"])
        self.assertIn("issues/121", json.dumps(FakeSlack.seen[0]))  # the failure issue, from report-failure's output
        self.assertEqual(created, [])

    def test_main_posts_only_the_result_of_an_rc_run(self):
        # The rc run announces nothing: its rc becomes the release, or - Gate 2 rejected
        # in the final run - is announced on its own there.
        url = self.serve([(200, "ok")])
        created = []
        result, out = self.call(lambda: ns.main(self.announce_env(with_rc(rc_needs()), url), gh=self.gh_for(created), sleep=lambda s: None))
        self.assertEqual(result, 0, out)
        self.assertEqual(len(FakeSlack.seen), 1)
        self.assertIn("is out as a pre-release", FakeSlack.seen[0]["text"])
        self.assertEqual(created, [])

    def test_main_announces_in_discussions_without_a_webhook(self):
        created = []
        result, out = self.call(lambda: ns.main(self.announce_env(needs()), gh=self.gh_for(created), sleep=lambda s: None))
        self.assertEqual(result, 0, out)
        self.assertEqual(len(created), 1)
        self.assertIn("nothing to post to Slack", out)

    def test_main_reports_delivery_failure(self):
        url = self.serve([(404, "no_service")])
        env = {"REPO": REPO, "TAG": TAG, "SHA": SHA, "SLACK_WEBHOOK_URL": url, "NEEDS": json.dumps(needs())}

        def gh(args):
            raise RuntimeError("no jobs, no commit")   # both are optional in the message
        result, _ = self.call(lambda: ns.main(env, gh=gh, sleep=lambda s: None))
        self.assertEqual(result, 1)


CHANGELOG = """# Changelog

## v4.0.7 - unreleased

- **Not this one.**

## v4.0.6 - 2026-09-21

- **`web` no longer reports a cut-short response as a success ([#40](https://github.com/dmartsapp/shint/issues/40)).** The details
  carry on here.
- **`ping` no longer reports a dead host as reachable.** More text & <things>.
- Built with Go 1.27.4 (was 1.27.3). Then more.
- Release process: **the battery runs on every release.**

## v4.0.5 - 2026-09-20

- **Older.**
"""


class AnnouncementTests(unittest.TestCase):
    def test_changelog_entries_are_the_versions_items(self):
        entries = ns.changelog_entries(CHANGELOG, "v4.0.6")
        self.assertEqual(len(entries), 4)
        self.assertTrue(entries[0].endswith("The details carry on here."))   # a wrapped entry is joined
        self.assertEqual(ns.changelog_entries(CHANGELOG, "v4.0.9"), [])
        self.assertEqual(ns.changelog_entries(CHANGELOG, "v4.0.5"), ["**Older.**"])

    def test_headline(self):
        e = ns.changelog_entries(CHANGELOG, "v4.0.6")
        self.assertEqual(ns.headline(e[0]), "**`web` no longer reports a cut-short response as a success ([#40](https://github.com/dmartsapp/shint/issues/40)).**")
        self.assertEqual(ns.headline(e[2]), "Built with Go 1.27.4 (was 1.27.3).")
        self.assertEqual(ns.headline(e[3]), "Release process: **the battery runs on every release.**")

    def test_mrkdwn(self):
        self.assertEqual(ns.mrkdwn("**a [b](https://x.example/?q=1&r=2) `c` <d> & e**"),
                         "*a <https://x.example/?q=1&amp;r=2|b> `c` &lt;d&gt; &amp; e*")

    def test_announcement(self):
        a = ns.build_announcement("v4.0.6", "Two wrong answers fixed", ns.changelog_entries(CHANGELOG, "v4.0.6"),
                                  "https://github.com/dmartsapp/shint/releases/tag/v4.0.6")
        t = json.dumps(a)
        self.assertIn("shint v4.0.6 is out", t)
        self.assertIn("Two wrong answers fixed", t)
        self.assertIn("<https://github.com/dmartsapp/shint/issues/40|#40>", t)
        self.assertIn("docker pull farhansabbir/shint:4.0.6", t)
        self.assertIn("go install github.com/dmartsapp/shint/v4@v4.0.6", t)
        self.assertNotIn("battery runs", t)            # release-process entries are for builders, not users
        self.assertNotIn("Not this one", t)
        self.assertEqual([b["text"]["text"] for b in [b for b in a["attachments"][0]["blocks"] if b["type"] == "actions"][0]["elements"]], ["Release notes", "Changelog", "Documentation"])
        self.assertIsNone(ns.build_announcement("v4.0.9", None, [], None))
        self.assertNotIn("Not out yet", t)

    def test_announcement_names_what_is_not_out_yet(self):
        a = json.dumps(ns.build_announcement("v4.0.6", None, ns.changelog_entries(CHANGELOG, "v4.0.6"), None,
                                             [ns.NOT_OUT["docker-hub-tags"], ns.NOT_OUT["winget"]]))
        self.assertIn("*Not out yet:* the Docker Hub image's version tags (`docker pull farhansabbir/shint:&lt;version&gt;`); winget. It follows as soon as it is fixed.", a)
        self.assertIn("docker pull farhansabbir/shint:4.0.6", a)   # the ways to get it stay: they work once it is out

    def test_announcement_counts_what_it_leaves_out(self):
        entries = ["**Item %d %s.**" % (i, "x" * 400) for i in range(12)]
        a = ns.build_announcement("v4.0.6", None, entries, None)
        text = a["attachments"][0]["blocks"][1]["text"]["text"]
        self.assertIn("...and 4 more in the release notes", text)
        self.assertLess(len(text), 3000)               # Slack's limit for a section
        self.assertNotIn("Release notes", json.dumps([b for b in a["attachments"][0]["blocks"] if b["type"] == "actions"]))   # no release URL, no button

    def test_a_patch_points_to_its_minor_version(self):
        self.assertEqual(ns.patch_of("v4.5.2"), ("v4.5", "v4.5.0"))
        self.assertIsNone(ns.patch_of("v4.6.0"))
        self.assertIsNone(ns.patch_of("v4.6"))
        entries = ["**Fills the repository.**"]
        a = json.dumps(ns.build_announcement("v4.5.2", None, entries, None))
        self.assertIn("A patch of v4.5, so it also has everything new in v4.5: <https://github.com/dmartsapp/shint/releases/tag/v4.5.0|v4.5.0 release notes>", a)
        body = ns.build_discussion("v4.5.2", None, entries, None)
        self.assertIn("This is a patch of v4.5, so it also has everything new in v4.5: see the [v4.5.0 release notes](https://github.com/dmartsapp/shint/releases/tag/v4.5.0)", body)
        self.assertNotIn("patch of", json.dumps(ns.build_announcement("v4.6.0", None, entries, None)))
        self.assertNotIn("patch of", ns.build_discussion("v4.6.0", None, entries, None))

    def test_discussion(self):
        body = ns.build_discussion("v4.0.6", "Two wrong answers fixed", ns.changelog_entries(CHANGELOG, "v4.0.6"), None)
        self.assertTrue(body.startswith("**shint v4.0.6 is out.** Two wrong answers fixed"))
        self.assertIn("- **`ping` no longer reports a dead host as reachable.**", body)
        self.assertIn("(https://github.com/dmartsapp/shint/releases/tag/v4.0.6)", body)
        self.assertNotIn("battery runs", body)
        self.assertEqual(ns.discussion_title("v4.0.6"), "v4.0.6 released")

    def fake_discussions(self, existing=(), categories=("Announcements", "General")):
        calls = []

        def gh(args):
            calls.append(args)
            query = next(a for a in args if a.startswith("query="))
            if "createDiscussion" in query:
                return {"data": {"createDiscussion": {"discussion": {"url": "https://github.com/dmartsapp/shint/discussions/99"}}}}
            return {"data": {"repository": {"id": "R_1",
                    "discussionCategories": {"nodes": [{"id": "C_" + c, "name": c} for c in categories]},
                    "discussions": {"nodes": [{"title": t, "url": "https://github.com/dmartsapp/shint/discussions/1"} for t in existing]}}}}
        return gh, calls

    def test_a_discussion_is_made_once(self):
        gh, calls = self.fake_discussions()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ns.announce_in_discussions(gh, REPO, "v4.0.6", "@/etc/passwd body"), "https://github.com/dmartsapp/shint/discussions/99")
        create = calls[1]
        self.assertIn("body=@/etc/passwd body", create)              # a raw field: never read as a file
        self.assertEqual(create[create.index("body=@/etc/passwd body") - 1], "-f")
        self.assertIn("category=C_Announcements", create)
        self.assertIn("title=v4.0.6 released", create)

        gh, calls = self.fake_discussions(existing=("v4.0.6 released",))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ns.announce_in_discussions(gh, REPO, "v4.0.6", "body"), "https://github.com/dmartsapp/shint/discussions/1")
        self.assertEqual(len(calls), 1)                               # found it: nothing created

        gh, calls = self.fake_discussions(categories=("General",))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(ns.announce_in_discussions(gh, REPO, "v4.0.6", "body"))


class AssuranceTests(unittest.TestCase):
    """The rc's own announcement, and the assurance report under each announcement."""

    REPORT = "# shint {tag} - release assurance report\n\n**Result: PASS** - every check below passed.\n\n## Summary\n\n| Check | Result |\n|---|---|\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        with open(os.path.join(self.dir, "CHANGELOG.md"), "w") as f:
            f.write(CHANGELOG.replace("## v4.0.6 ", "## v4.5.0 "))
        os.mkdir(os.path.join(self.dir, "releases"))
        with open(os.path.join(self.dir, "releases", TAG + ".md"), "w") as f:
            f.write("# shint v4.5.0 - released\n\nSummary: Two wrong answers fixed\n")
        os.mkdir(os.path.join(self.dir, "assurance"))

    def report(self, tag):
        with open(os.path.join(self.dir, "assurance", "shint-%s-assurance.md" % tag), "w") as f:
            f.write(self.REPORT.format(tag=tag))

    def env(self, n):
        with_rc(n)
        return {"REPO": REPO, "TAG": TAG, "SHA": SHA, "RUN_ID": "9", "NEEDS": json.dumps(n), "ANNOUNCE_DISCUSSIONS": "1",
                "CHANGELOG": os.path.join(self.dir, "CHANGELOG.md"), "RELEASES_DIR": os.path.join(self.dir, "releases"),
                "ASSURANCE_DIR": os.path.join(self.dir, "assurance")}

    def fake(self, existing=(), comments=()):
        """A gh that keeps the discussions made and the comments added or updated."""
        seen = {"created": [], "added": [], "updated": []}

        def field(args, name):
            return next(a for a in args if a.startswith(name + "="))[len(name) + 1:]

        def gh(args):
            if args[:2] != ["api", "graphql"]:
                raise RuntimeError("not needed")
            query = field(args, "query")
            if "createDiscussion" in query:
                seen["created"].append((field(args, "title"), field(args, "body")))
                return {"data": {"createDiscussion": {"discussion": {"id": "D_new", "url": "https://github.com/dmartsapp/shint/discussions/99"}}}}
            if "addDiscussionComment" in query:
                seen["added"].append((field(args, "discussion"), field(args, "body")))
                return {"data": {"addDiscussionComment": {"comment": {"url": "https://github.com/dmartsapp/shint/discussions/99#c1"}}}}
            if "updateDiscussionComment" in query:
                seen["updated"].append((field(args, "comment"), field(args, "body")))
                return {"data": {"updateDiscussionComment": {"comment": {"url": "https://github.com/dmartsapp/shint/discussions/1#c7"}}}}
            if "comments(" in query:
                return {"data": {"node": {"comments": {"nodes": [{"id": "DC_7", "body": b, "url": "u"} for b in comments]}}}}
            return {"data": {"repository": {"id": "R_1", "discussionCategories": {"nodes": [{"id": "C_1", "name": "Announcements"}]},
                                            "discussions": {"nodes": [{"id": "D_old", "title": t, "url": "https://github.com/dmartsapp/shint/discussions/1"} for t in existing]}}}}
        return gh, seen

    def run_main(self, env, gh):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            result = ns.main(env, gh=gh, sleep=lambda s: None)
        return result, out.getvalue()

    def test_a_release_is_announced_with_its_report_under_it_and_its_rc_is_not(self):
        self.report("v4.5.0")
        self.report("v4.5.0-rc.2")   # the rc's report: never posted, the rc became the release
        gh, seen = self.fake()
        result, out = self.run_main(self.env(needs()), gh)
        self.assertEqual(result, 0, out)
        self.assertEqual([t for t, _ in seen["created"]], ["v4.5.0 released"])
        self.assertEqual(len(seen["added"]), 1)
        where, body = seen["added"][0]
        self.assertEqual(where, "D_new")
        self.assertTrue(body.startswith("<!-- shint-assurance-report v4.5.0 -->"))
        self.assertIn("# shint v4.5.0 - release assurance report", body)
        self.assertIn("(https://github.com/dmartsapp/shint/releases/download/v4.5.0/shint-v4.5.0-assurance.md)", body)
        self.assertIn("`make assurance VERSION=4.5.0`", body)
        self.assertIn("It is also on the release, as", body)
        self.assertNotIn("rc.2", body)
        self.assertIn("The assurance report is under it", out)

    def test_an_rc_that_was_not_released_is_announced_with_its_report(self):
        self.report("v4.5.0-rc.2")
        gh, seen = self.fake()
        result, out = self.run_main(self.env(needs(approve="failure")), gh)
        self.assertEqual(result, 0, out)
        self.assertEqual(len(seen["created"]), 1)
        title, body = seen["created"][0]
        self.assertEqual(title, "v4.5.0-rc.2 pre-release")
        self.assertTrue(body.startswith("**shint v4.5.0-rc.2 is out as a pre-release**: a release candidate for v4.5.0, to test - not the release. Two wrong answers fixed"))
        self.assertIn("## What's new in v4.5.0", body)
        self.assertIn("- **`ping` no longer reports a dead host as reachable.**", body)
        self.assertIn("(https://github.com/dmartsapp/shint/releases/tag/v4.5.0-rc.2)", body)
        self.assertIn("`go install github.com/dmartsapp/shint/v4@v4.5.0-rc.2`", body)
        self.assertNotIn("docker pull", body)                     # the images are tagged with the release
        self.assertEqual(len(seen["added"]), 1)
        self.assertIn("# shint v4.5.0-rc.2 - release assurance report", seen["added"][0][1])
        self.assertIn("releases/download/v4.5.0-rc.2/shint-v4.5.0-rc.2-assurance.json", seen["added"][0][1])
        self.assertIn("It is also on the pre-release, as", seen["added"][0][1])

    def test_nothing_is_announced_when_nothing_went_out(self):
        for n in (rc_needs(rc_gate="failure"), rc_needs(ghcr="failure"), rc_needs(), needs(publish="failure")):
            gh, seen = self.fake()
            result, out = self.run_main(self.env(n), gh)
            self.assertEqual((seen["created"], seen["added"]), ([], []), out)

    def test_a_rerun_updates_the_comment(self):
        self.report("v4.5.0")
        gh, seen = self.fake(existing=("v4.5.0 released",), comments=("Thanks!", "<!-- shint-assurance-report v4.5.0 -->\nold"))
        result, out = self.run_main(self.env(needs()), gh)
        self.assertEqual(result, 0, out)
        self.assertEqual(seen["created"], [])
        self.assertEqual(seen["added"], [])
        self.assertEqual([c for c, _ in seen["updated"]], ["DC_7"])
        self.assertIn("**Result: PASS**", seen["updated"][0][1])

    def test_no_report_no_comment(self):
        gh, seen = self.fake()
        result, out = self.run_main(self.env(needs()), gh)
        self.assertEqual(result, 0, out)
        self.assertEqual(len(seen["created"]), 1)
        self.assertEqual(seen["added"], [])
        self.assertIn("No assurance report for v4.5.0", out)

    def test_a_partial_release_is_announced_with_what_is_not_out_yet(self):
        gh, seen = self.fake()
        result, out = self.run_main(self.env(needs(docker_hub_tags="failure")), gh)
        self.assertEqual(result, 0, out)
        self.assertEqual([t for t, _ in seen["created"]], ["v4.5.0 released"])
        self.assertEqual(len(seen["added"]), 1)
        where, body = seen["added"][0]
        self.assertEqual(where, "D_new")
        self.assertTrue(body.startswith("<!-- shint-not-out-yet v4.5.0 -->"))
        self.assertIn("**Not out yet:** the Docker Hub image's version tags", body)
        self.assertIn("What is not out yet is under it", out)

    def test_a_rerun_that_puts_it_all_out_says_so(self):
        gh, seen = self.fake(existing=("v4.5.0 released",), comments=("<!-- shint-not-out-yet v4.5.0 -->\n**Not out yet:** winget.",))
        result, out = self.run_main(self.env(needs()), gh)
        self.assertEqual(result, 0, out)
        self.assertEqual((seen["created"], seen["added"]), ([], []))
        self.assertEqual([c for c, _ in seen["updated"]], ["DC_7"])
        self.assertIn("**Everything is out now:** every part of v4.5.0 is published.", seen["updated"][0][1])
        # a release that was whole the first time gets no such comment
        gh, seen = self.fake()
        self.run_main(self.env(needs()), gh)
        self.assertEqual(seen["added"], [])

    def test_a_failed_report_does_not_stop_the_announcement(self):
        # The release is out; its assurance job failing says so, and opens the issue.
        n = needs(assure="failure")
        self.assertEqual(ns.classify(n)[0], "published")
        head = payload(n)["attachments"][0]["blocks"][0]["text"]["text"]
        self.assertIn("%d of %d parts passed" % (len(ns.FINAL_PARTS) - 1, len(ns.FINAL_PARTS)), head)
        self.assertIn("the release is out", head)
        gh, seen = self.fake()
        self.run_main(self.env(n), gh)
        self.assertEqual([t for t, _ in seen["created"]], ["v4.5.0 released"])

    def test_the_result_is_in_the_parts_line(self):
        n = rc_needs()
        n["assure-rc"]["outputs"] = {"result": "PASS"}
        self.assertIn("*Assurance report on the rc*  ·  PASS", body_of(payload(n)))
        n = needs()
        n["assure"]["outputs"] = {"result": "INCOMPLETE"}
        self.assertIn("*Assurance report on the release*  ·  INCOMPLETE", body_of(payload(n)))

    def test_a_long_report_is_cut_at_a_section(self):
        report = "# shint v4.5.0 - release assurance report\n\n## Summary\n\nshort\n\n## Artifacts\n\n" + ("| x | y |\n" * 9000) + "\n## Reproduce\n\nz\n"
        body = ns.assurance_comment("v4.5.0", report, "https://github.com/dmartsapp/shint/releases/download/v4.5.0")
        self.assertLessEqual(len(body.encode("utf-8")), ns.COMMENT_LIMIT)
        self.assertIn("## Summary", body)
        self.assertNotIn("## Artifacts", body)                  # cut where the section that does not fit begins
        self.assertIn("The rest of the report is in [shint-v4.5.0-assurance.md]", body)
        short = ns.assurance_comment("v4.5.0", "# r\n\n## Summary\n", "https://x")
        self.assertNotIn("The rest of the report", short)


class RepositoryTests(unittest.TestCase):
    """The parts and their needs against each run's workflow itself."""

    RUNS = (("release.yaml", "rc"), ("final.yaml", "final"))

    def source(self, name):
        with open(os.path.join(ROOT, ".github", "workflows", name), encoding="utf-8") as f:
            return f.read()

    def jobs(self, name):
        """{job id: (its name:, its needs)} from a workflow - read by indentation, no YAML library."""
        source = self.source(name)
        block = source[source.index("\njobs:\n"):]
        found = {}
        current = None
        for line in block.splitlines():
            m = re.match(r"^  ([a-z0-9-]+):\s*$", line)
            if m:
                current = m.group(1)
                found[current] = ["", []]
                continue
            if current is None:
                continue
            m = re.match(r"^    name:\s*(.+)$", line)
            if m:
                found[current][0] = m.group(1).strip().strip('"')
            m = re.match(r"^    needs:\s*(.+)$", line)
            if m:
                value = m.group(1).strip()
                found[current][1] = [x.strip() for x in value.strip("[]").split(",")] if value.startswith("[") else [value]
        return found

    def test_the_parts_are_the_workflows_jobs(self):
        for name, kind in self.RUNS:
            ns.use(kind)
            jobs = self.jobs(name)
            self.assertEqual({p[0] for p in ns.PARTS}, set(jobs) - {"report-failure", "announce"}, name)
            for part, prefix, _ in ns.PARTS:
                self.assertTrue(jobs[part][0].startswith(prefix), "%s: %s's name %r does not start with %r" % (name, part, jobs[part][0], prefix))
                others = [j for j, (n, _) in jobs.items() if j != part and n.startswith(prefix)]
                self.assertEqual(others, [], "%s: %r would match another job's name too" % (name, prefix))

    def test_needs_of_is_the_workflows_needs(self):
        for name, kind in self.RUNS:
            ns.use(kind)
            jobs = self.jobs(name)
            for part, _, _ in ns.PARTS:
                self.assertEqual(sorted(ns.NEEDS_OF[part]), sorted(jobs[part][1]), "%s: %s" % (name, part))

    def test_the_last_jobs_need_every_part(self):
        for name, kind in self.RUNS:
            ns.use(kind)
            jobs = self.jobs(name)
            parts = {p[0] for p in ns.PARTS}
            self.assertEqual(set(jobs["report-failure"][1]), parts, name)
            self.assertEqual(set(jobs["announce"][1]), parts | {"report-failure"}, name)
            self.assertIn("NEEDS: ${{ toJSON(needs) }}", self.source(name))

    def test_only_the_final_run_announces_in_discussions(self):
        self.assertIn('ANNOUNCE_DISCUSSIONS: "1"', self.source("final.yaml"))
        self.assertNotIn("ANNOUNCE_DISCUSSIONS", self.source("release.yaml"))
        self.assertNotIn("discussions: write", self.source("release.yaml"))

    def test_the_webhook_is_a_secret_and_event_text_never_reaches_a_shell(self):
        for name, _ in self.RUNS:
            source = self.source(name)
            self.assertIn("SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}", source)
            for line in source.splitlines():
                if "${{ github.event" in line:
                    self.assertRegex(line.strip(), r"^[A-Z_]+: \$\{\{ github\.event", "event text only through env: " + line.strip())
            on_block = source[source.index("\non:"):source.index("\njobs:")]
            self.assertNotIn("workflow_run", on_block)      # the trigger rule allows only tag pushes

    def test_no_slack_webhook_url_is_committed(self):
        needle = "hooks.slack" + ".com/services/"
        listing = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
        if listing.returncode != 0:
            self.skipTest("not a git checkout")
        leaks = []
        for rel in listing.stdout.splitlines():
            path = os.path.join(ROOT, rel)
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    if needle in f.read():
                        leaks.append(rel)
            except OSError:
                pass
        self.assertEqual(leaks, [], "a Slack webhook URL is a credential: keep it in the SLACK_WEBHOOK_URL secret")


if __name__ == "__main__":
    unittest.main()
