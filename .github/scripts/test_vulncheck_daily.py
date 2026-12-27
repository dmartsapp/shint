#!/usr/bin/env python3
"""Tests for vulncheck-daily.py:  python3 .github/scripts/test_vulncheck_daily.py

A fake govulncheck answers for main's code and for the release binary, a fake gh
plays GitHub (releases, go-net's last run and its report, issues, the Discussion
through GraphQL) and records what it was asked, and a local HTTP server stands in
for Slack.
"""

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))

OSV = {"osv": {"id": "GO-2099-0001", "summary": "Crash in Parse", "aliases": ["CVE-2099-1234"]}}
CALLED = {"finding": {"osv": "GO-2099-0001", "fixed_version": "v0.99.0", "trace": [
    {"module": "golang.org/x/net", "version": "v0.64.0", "package": "golang.org/x/net/html", "function": "Parse"},
    {"module": "github.com/dmartsapp/shint", "package": "github.com/dmartsapp/shint/internal/web", "function": "Serve"}]}}
STDLIB = {"osv": {"id": "GO-2099-0002", "summary": "net/http leak"}}
STDLIB_CALLED = {"finding": {"osv": "GO-2099-0002", "fixed_version": "v1.27.5", "trace": [
    {"module": "stdlib", "version": "v1.27.4", "package": "net/http", "receiver": "*Client", "function": "Do"}]}}

FAKE_GOVULNCHECK = r'''#!/usr/bin/env python3
import json, os, sys
if sys.argv[1:] == ["-version"]:
    print("Go: go1.27.4\nScanner: govulncheck@v1.11.0"); sys.exit(0)
fx = json.load(open(os.environ["FIXTURES"]))
key = "binary" if "binary" in sys.argv else "source"
if key == "binary":   # "binary:<tag>" answers for that release's binary alone (the script keeps each in a folder named by its tag)
    key = next((k for k in fx if k.startswith("binary:") and os.sep + k[7:] + os.sep in sys.argv[-1]), key)
if fx.get("fail") == key:
    sys.stderr.write("govulncheck: boom\n"); sys.exit(1)
for obj in fx.get(key, []):
    print(json.dumps(obj, indent=2))
'''

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
st = json.load(open(os.environ["GH_STATE"]))
args = sys.argv[1:]
with open(os.environ["GH_LOG"], "a") as f: f.write(json.dumps(args) + "\n")
def arg(name):
    return args[args.index(name) + 1]
if args[:2] == ["release", "list"]:
    print(json.dumps(st.get("releases", [])))
elif args[:2] == ["release", "download"]:
    open(os.path.join(arg("--dir"), arg("--pattern")), "w").write("binary")
elif args[:2] == ["run", "list"] and "-R" not in args:   # shint's own runs (waiting.py)
    which = "waiting" if "waiting" in args else "commit:" + arg("--commit") if "--commit" in args else "main"
    if st.get("runs_fail") == which:
        sys.stderr.write("HTTP 502"); sys.exit(1)
    print(json.dumps(st.get("runs", {}).get(which, [])))
elif args[:2] == ["pr", "list"]:
    print(json.dumps(st.get("pulls", [])))
elif args[:2] == ["workflow", "list"]:
    print(json.dumps([{"name": n} for n in st.get("workflows", [])]))
elif args[0] == "api" and args[1].endswith("/releases/latest"):
    r = st.get("actions", {}).get(args[1][6:-16])
    if not r:
        sys.stderr.write("HTTP 404"); sys.exit(1)
    print(json.dumps(r))
elif args[:2] == ["run", "list"]:
    print(json.dumps(st.get("gonet_runs", [])))
elif args[:2] == ["run", "download"]:
    if "gonet_report" not in st:
        sys.stderr.write("no artifact matches"); sys.exit(1)
    d = arg("-D"); os.makedirs(d, exist_ok=True)
    json.dump(st["gonet_report"], open(os.path.join(d, "vulncheck-report.json"), "w"))
elif args[:2] == ["issue", "list"]:
    print(json.dumps(st.get("issues", [])))
elif args[:2] == ["api", "repos/{owner}/{repo}/milestones?state=open&sort=due_on&direction=asc"]:
    print(json.dumps(st.get("milestones", [])))
elif args[:2] == ["issue", "create"]:
    print("https://github.com/dmartsapp/shint/issues/77")
elif args[:2] == ["api", "graphql"]:
    q = arg("-f")
    if q.startswith("query=query"):
        print(json.dumps({"data": {"repository": {"id": "R1", "hasDiscussionsEnabled": st.get("discussions_on", True),
            "discussionCategories": {"nodes": [{"id": "C1", "slug": "general"}, {"id": "C2", "slug": "announcements"}]},
            "discussions": {"nodes": st.get("discussions", [])}}}}))
    elif "createDiscussion" in q:
        print(json.dumps({"data": {"createDiscussion": {"discussion": {"id": "DNEW", "url": "https://github.com/dmartsapp/shint/discussions/1"}}}}))
    else:
        print(json.dumps({"data": {}}))
'''


class Slack(http.server.BaseHTTPRequestHandler):
    posts = []

    def do_POST(self):
        Slack.posts.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


GONET_CLEAN = {"schema": 1, "status": "clean", "generated_at": None, "vulns": [], "errors": [], "targets": ["ping (main)"]}
RUNS = [{"databaseId": 5, "conclusion": "success", "url": "https://github.com/dmartsapp/go-net/actions/runs/5"}]
RELEASES = [{"tagName": "v4.5.1", "isDraft": False, "isPrerelease": False, "isLatest": False, "publishedAt": "2026-12-12T17:00:00Z"},
            {"tagName": "v4.5.2", "isDraft": False, "isPrerelease": False, "isLatest": True, "publishedAt": "2026-12-12T19:00:00Z"},
            {"tagName": "v4.6.0", "isDraft": True, "isPrerelease": False, "isLatest": False, "publishedAt": ""}]
RC_OLD = {"tagName": "v4.5.2-rc.1", "isDraft": False, "isPrerelease": True, "isLatest": False, "publishedAt": "2026-12-12T18:00:00Z"}
RC_NEW = {"tagName": "v4.6.0-rc.4", "isDraft": False, "isPrerelease": True, "isLatest": False, "publishedAt": "2026-12-16T05:00:00Z"}
RC_DRAFT = {"tagName": "v4.6.0-rc.5", "isDraft": True, "isPrerelease": True, "isLatest": False, "publishedAt": ""}
MILESTONES = [{"title": "v5.0.0", "due_on": None}, {"title": "v4.6.0", "due_on": "2027-01-03T00:00:00Z"},
              {"title": "v4.7.0", "due_on": "2027-01-17T00:00:00Z"}]


def sh(cmd, cwd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


def make_repo(tmp):
    """A shint stand-in with an origin: main, the lines release/v4.5 (released) and release/v4.6 (not yet), a branch of the old naming, a merged dev branch."""
    origin = os.path.join(tmp, "origin.git")
    sh(["git", "init", "-q", "--bare", "-b", "main", origin], tmp)
    seed = os.path.join(tmp, "seed")
    sh(["git", "clone", "-q", origin, seed], tmp)
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    with open(os.path.join(seed, "go.mod"), "w") as f:
        f.write("module github.com/dmartsapp/shint/v4\n")
    sh(["git", "add", "-A"], seed)
    sh(g + ["commit", "-qm", "main"], seed)
    sh(["git", "push", "-q", "origin", "HEAD:main", "HEAD:refs/heads/release/v4.5", "HEAD:refs/heads/release/v4.6", "HEAD:refs/heads/release/v4.1.0", "HEAD:refs/heads/dev/v4.6.0/done"], seed)
    sh(["git", "tag", "v4.5.2"], seed)
    sh(["git", "push", "-q", "origin", "v4.5.2"], seed)
    repo = os.path.join(tmp, "repo")
    sh(["git", "clone", "-q", origin, repo], tmp)
    os.makedirs(os.path.join(repo, ".github", "scripts"), exist_ok=True)
    for name in ("vulncheck-daily.py", "waiting.py"):
        with open(os.path.join(HERE, name)) as a, open(os.path.join(repo, ".github", "scripts", name), "w") as b:
            b.write(a.read())
    return repo


class VulncheckDaily(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.bin = os.path.join(cls.tmp, "bin")
        os.makedirs(cls.bin)
        for name, body in (("govulncheck", FAKE_GOVULNCHECK), ("gh", FAKE_GH)):
            p = os.path.join(cls.bin, name)
            with open(p, "w") as f:
                f.write(body)
            os.chmod(p, 0o755)
        cls.repo = make_repo(cls.tmp)
        cls.server = http.server.HTTPServer(("127.0.0.1", 0), Slack)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def go(self, fixtures, state=None, **env):
        Slack.posts.clear()
        paths = {}
        for name, data in (("fixtures", fixtures), ("state", state or {})):
            paths[name] = os.path.join(self.tmp, name + ".json")
            with open(paths[name], "w") as f:
                json.dump(data, f)
        log, summary = os.path.join(self.tmp, "gh.log"), os.path.join(self.tmp, "summary.md")
        for p in (log, summary):
            open(p, "w").close()
        e = dict(os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"], FIXTURES=paths["fixtures"], GH_STATE=paths["state"],
                 GH_LOG=log, GITHUB_STEP_SUMMARY=summary, GH_REPO="dmartsapp/shint", RUN_URL="https://example.invalid/run/9",
                 SLACK_WEBHOOK_URL="http://127.0.0.1:%d/hook" % self.server.server_port)
        e.pop("DRY_RUN", None)  # make release DRY_RUN=1 passes it down to make check: only a test may set it
        e.update(env)
        p = subprocess.run([sys.executable, "-B", os.path.join(self.repo, ".github", "scripts", "vulncheck-daily.py")],
                           env=e, capture_output=True, text=True)
        with open(log) as f:
            calls = [json.loads(l) for l in f if l.strip()]
        with open(summary) as f:
            return p, calls, f.read()

    def state(self, **kw):
        report = dict(GONET_CLEAN, generated_at=now_utc())
        s = {"releases": RELEASES, "gonet_runs": RUNS, "gonet_report": report, "issues": [], "discussions": [], "milestones": MILESTONES}
        s.update(kw)
        return s

    def slack_text(self):
        self.assertEqual(len(Slack.posts), 1)
        p = Slack.posts[0]
        return p["text"] + "\n" + "\n".join(b["text"]["text"] for b in p["attachments"][0]["blocks"]), p["attachments"][0]["color"]

    def test_clean_with_clean_gonet_is_green_and_creates_the_discussion(self):
        p, calls, summary = self.go({}, self.state())
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        text, color = self.slack_text()
        self.assertEqual(color, "#2EB67D")
        self.assertIn("shint daily vulnerability check: clean", text)
        self.assertIn("go-net: clean (checked ", text)
        # main, both release lines (not a branch of the old naming, release/v4.1.0) and the newest release
        self.assertIn("Scanned: main, release/v4.5, release/v4.6, v4.5.2 (shint.linux.amd64)", summary)
        dl = [c for c in calls if c[:2] == ["release", "download"]][0]
        self.assertEqual(dl[dl.index("--pattern") + 1], "shint.linux.amd64")
        self.assertEqual(dl[2], "v4.5.2")
        create = [c for c in calls if c[:2] == ["api", "graphql"] and "createDiscussion" in c[3]]
        self.assertEqual(len(create), 1)
        self.assertIn("cat=C2", create[0])                                    # Announcements
        self.assertIn("posts its report", " ".join(create[0]))
        comment = [c for c in calls if c[:2] == ["api", "graphql"] and "addDiscussionComment" in c[3]]
        self.assertEqual(len(comment), 1)
        body = [a for a in comment[0] if a.startswith("body=")][0]
        self.assertIn("<!-- security-status: clean -->", body)
        self.assertIn("### go-net", body)
        self.assertNotIn("Status changed", body)                              # nothing to compare on the first run

    def test_findings_open_issues_fail_and_still_include_gonet(self):
        p, calls, summary = self.go({"source": [OSV, CALLED, STDLIB, STDLIB_CALLED], "binary": [STDLIB, STDLIB_CALLED]}, self.state())
        self.assertEqual(p.returncode, 1)
        creates = [c for c in calls if c[:2] == ["issue", "create"]]
        self.assertEqual(len(creates), 2)
        titles = sorted(c[c.index("--title") + 1] for c in creates)
        self.assertIn("Vulnerability GO-2099-0001 in golang.org/x/net: Crash in Parse", titles)
        self.assertIn("Vulnerability GO-2099-0002 in stdlib: net/http leak", titles)
        for c in creates:
            self.assertEqual(c[c.index("--assignee") + 1], "farhansabbir")
            self.assertEqual([c[i + 1] for i, a in enumerate(c) if a == "--label"], ["bug", "security", "priority-HIGH"])
            self.assertEqual(c[c.index("--milestone") + 1], "v4.6.0")             # the open one due soonest
        stdlib = [c for c in creates if "GO-2099-0002" in c[c.index("--title") + 1]][0]
        body = stdlib[stdlib.index("--body") + 1]
        self.assertIn("main, release/v4.5, release/v4.6, v4.5.2 (shint.linux.amd64)", body)
        self.assertIn("`net/http.Client.Do`", body)
        text, color = self.slack_text()
        self.assertEqual(color, "#E01E5A")
        self.assertIn("2 vulnerabilities called", text)
        self.assertIn("go-net: clean", text)
        self.assertIn("go-net: clean", summary)

    def downloads(self, calls):
        return [c[2] for c in calls if c[:2] == ["release", "download"]]

    def test_a_newer_release_candidate_is_scanned_with_the_latest_release(self):
        # The newest release is rc.4, a pre-release: v4.5.2 - what people install - is still scanned,
        # and rc.4 with it, as its files become v4.6.0. Not the rc older than v4.5.2, nor a draft.
        p, calls, summary = self.go({}, self.state(releases=RELEASES + [RC_OLD, RC_NEW, RC_DRAFT]))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.downloads(calls), ["v4.5.2", "v4.6.0-rc.4"])
        self.assertIn("Scanned: main, release/v4.5, release/v4.6, v4.5.2 (shint.linux.amd64), v4.6.0-rc.4 (pre-release, shint.linux.amd64)", summary)

    def test_a_finding_in_the_release_candidate_alone_fails_and_names_it(self):
        p, calls, summary = self.go({"binary:v4.6.0-rc.4": [STDLIB, STDLIB_CALLED]}, self.state(releases=RELEASES + [RC_NEW]))
        self.assertEqual(p.returncode, 1)
        creates = [c for c in calls if c[:2] == ["issue", "create"]]
        self.assertEqual(len(creates), 1)
        self.assertIn("- **Found in**: v4.6.0-rc.4 (pre-release, shint.linux.amd64)\n", creates[0][creates[0].index("--body") + 1])

    def test_no_worktree_is_left_behind(self):
        self.go({}, self.state())
        out = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=self.repo, capture_output=True, text=True).stdout
        self.assertEqual(out.count("worktree "), 1, out)                      # the repository itself, nothing prunable

    def test_an_older_release_candidate_is_not_scanned(self):
        _, calls, summary = self.go({}, self.state(releases=RELEASES + [RC_OLD]))
        self.assertEqual(self.downloads(calls), ["v4.5.2"])
        self.assertIn("Scanned: main, release/v4.5, release/v4.6, v4.5.2 (shint.linux.amd64) - ", summary)

    def test_the_release_marked_latest_wins_and_only_candidates_is_still_a_scan(self):
        # GitHub's Latest is what install scripts download, even when a newer release is not marked so.
        marked = [dict(RELEASES[0], isLatest=True), dict(RELEASES[1], isLatest=False)]
        _, calls, _ = self.go({}, self.state(releases=marked))
        self.assertEqual(self.downloads(calls), ["v4.5.1", "v4.5.2"])          # and v4.5.2, its line's newest
        # Older data without isLatest: the newest release that is not a pre-release.
        _, calls, _ = self.go({}, self.state(releases=[{k: v for k, v in r.items() if k != "isLatest"} for r in RELEASES]))
        self.assertEqual(self.downloads(calls), ["v4.5.2"])
        _, calls, _ = self.go({}, self.state(releases=[RC_OLD, RC_NEW]))
        self.assertEqual(self.downloads(calls), ["v4.6.0-rc.4"])

    def test_gonet_findings_make_it_amber_but_not_failed(self):
        report = dict(GONET_CLEAN, generated_at=now_utc(), status="findings",
                      vulns=[{"id": "GO-2099-0009", "issue": 3, "summary": "x"}])
        p, _, _ = self.go({}, self.state(gonet_report=report))
        self.assertEqual(p.returncode, 0)
        text, color = self.slack_text()
        self.assertEqual(color, "#ECB22E")
        self.assertIn("shint daily vulnerability check: clean", text)
        self.assertIn("go-net: 1 vulnerability called", text)
        self.assertIn("<https://pkg.go.dev/vuln/GO-2099-0009|GO-2099-0009> (go-net #3)", text)

    def test_missing_or_stale_gonet_report_is_said(self):
        st = self.state()
        del st["gonet_report"]
        self.go({}, st)
        text, color = self.slack_text()
        self.assertEqual(color, "#ECB22E")
        self.assertIn("go-net: no report - its latest run (success) left no readable report", text)
        old = dict(GONET_CLEAN, generated_at="2026-01-01T00:00:00Z")
        self.go({}, self.state(gonet_report=old))
        text, _ = self.slack_text()
        self.assertIn("go-net: clean (checked 2026-01-01 00:00:00 UTC) - warning: its latest report is", text)
        self.go({}, self.state(gonet_runs=[]))
        text, _ = self.slack_text()
        self.assertIn("go-net: no report - it has not run yet", text)

    def test_report_is_a_comment_marked_when_the_status_changed(self):
        d = [{"id": "D1", "title": "Security status", "body": "intro", "url": "u", "category": {"slug": "announcements"},
              "comments": {"nodes": [{"body": "<!-- security-status: clean -->\nold"}, {"body": "<!-- security-status: findings -->\nnewer"}]}}]
        p, calls, _ = self.go({}, self.state(discussions=d))
        muts = [c for c in calls if c[:2] == ["api", "graphql"] and not c[3].startswith("query=query")]
        self.assertEqual(len(muts), 1)
        self.assertIn("addDiscussionComment", muts[0][3])
        body = [a for a in muts[0] if a.startswith("body=")][0]
        self.assertTrue(body.startswith("body=<!-- security-status: clean -->\n**Status changed: findings -> clean.**"), body[:120])
        self.assertIn("status changed", p.stdout)

    def test_unchanged_status_comment_has_no_lead(self):
        d = [{"id": "D1", "title": "Security status", "body": "intro", "url": "u", "category": {"slug": "announcements"},
              "comments": {"nodes": [{"body": "<!-- security-status: clean -->\nold"}]}}]
        _, calls, _ = self.go({}, self.state(discussions=d))
        muts = [c for c in calls if c[:2] == ["api", "graphql"] and not c[3].startswith("query=query")]
        self.assertEqual(len(muts), 1)
        self.assertNotIn("Status changed", " ".join(muts[0]))
        self.assertFalse([c for c in calls if "updateDiscussion" in " ".join(c)])   # never edits the post

    def test_old_post_with_the_report_in_its_body_still_gives_the_status(self):
        d = [{"id": "D1", "title": "Security status", "body": "<!-- security-status: findings -->\nold", "url": "u",
              "category": {"slug": "announcements"}, "comments": {"nodes": []}}]
        _, calls, _ = self.go({}, self.state(discussions=d))
        self.assertIn("Status changed: findings -> clean", " ".join(calls[-1] if calls else []) + " ".join(" ".join(c) for c in calls))

    def test_discussions_off_is_a_problem_not_a_crash(self):
        p, _, summary = self.go({}, self.state(discussions_on=False))
        self.assertEqual(p.returncode, 1)
        self.assertIn("the Security status discussion was not updated", summary)
        self.slack_text()                                                      # Slack still sent

    def test_existing_issue_not_duplicated_and_stale_listed(self):
        issues = [{"number": 12, "title": "Vulnerability GO-2099-0001 in golang.org/x/net: Crash"},
                  {"number": 13, "title": "Vulnerability GO-2098-0007 in x: gone"}]
        _, calls, summary = self.go({"source": [OSV, CALLED]}, self.state(issues=issues))
        self.assertFalse([c for c in calls if c[:2] == ["issue", "create"]])
        self.assertIn("#12", summary)
        self.assertIn("Open issues no longer found - close them if fixed: #13 GO-2098-0007", summary)

    def test_scan_error_fails(self):
        p, _, summary = self.go({"fail": "binary"}, self.state())
        self.assertEqual(p.returncode, 1)
        self.assertIn("scan error, v4.5.2 (shint.linux.amd64): govulncheck: boom", summary)

    def test_dry_run_touches_nothing(self):
        p, calls, _ = self.go({"source": [OSV, CALLED]}, self.state(), DRY_RUN="1")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(Slack.posts, [])
        self.assertFalse([c for c in calls if c[0] in ("issue",) or c[:2] == ["api", "graphql"]])

    def test_webhook_never_printed(self):
        p, _, _ = self.go({}, self.state(), SLACK_WEBHOOK_URL="http://127.0.0.1:1/secret-token-abc")
        self.assertNotIn("secret-token-abc", p.stdout + p.stderr)
        self.assertIn("the report was not posted", p.stdout)

    # ---- each line's newest release

    def test_an_older_supported_lines_release_is_scanned_too(self):
        rels = RELEASES + [{"tagName": "v4.6.0", "isDraft": False, "isPrerelease": False, "isLatest": True, "publishedAt": "2026-12-24T00:00:00Z"}]
        rels = [dict(r, isLatest=r["tagName"] == "v4.6.0") for r in rels if not r["isDraft"]]
        _, calls, _ = self.go({}, self.state(releases=rels))
        self.assertEqual(self.downloads(calls), ["v4.6.0", "v4.5.2"])          # not v4.5.1; v4.6.0 once

    # ---- what is waiting (waiting.py)

    def pull(self, n, sha, **kw):
        return dict({"number": n, "title": "Change %d" % n, "url": "https://example.invalid/pull/%d" % n, "createdAt": now_utc(),
                     "isDraft": False, "baseRefName": "release/v4.6", "headRefOid": sha}, **kw)

    def a_run(self, status="completed", conclusion="success", name="Pull request", **kw):
        return dict({"workflowName": name, "status": status, "conclusion": conclusion, "event": "pull_request", "headBranch": "b",
                     "headSha": "x", "url": "https://example.invalid/run/1", "createdAt": now_utc()}, **kw)

    def test_each_pull_request_says_what_it_waits_for(self):
        runs = {"commit:a": [self.a_run("waiting", "")], "commit:b": [self.a_run(conclusion="failure")],
                "commit:c": [self.a_run("in_progress", "")], "commit:d": [self.a_run(), self.a_run(conclusion="failure")]}   # d: re-run, passed
        pulls = [self.pull(1, "a"), self.pull(2, "b"), self.pull(3, "c"), self.pull(4, "d"), self.pull(5, "e", isDraft=True)]
        p, _, summary = self.go({}, self.state(pulls=pulls, runs=runs))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for n, what in ((1, "*waits for your approval*"), (2, "its checks failed"), (3, "its checks are running"),
                        (4, "*approved, ready to merge*"), (5, "a draft")):
            self.assertIn("[#%d](https://example.invalid/pull/%d) into `release/v4.6`: %s, open for" % (n, n, what), summary)
        self.assertIn("<https://example.invalid/pull/1|#1> into", self.slack_text()[0])

    def test_a_gate_and_a_run_left_by_a_closed_pull_request(self):
        runs = {"waiting": [self.a_run("waiting", "", name="Release", event="push", headBranch="v4.6.0-rc.1"),
                            self.a_run("waiting", "", headSha="gone", headBranch="dev/v4.6.0/closed"),
                            self.a_run("waiting", "", headSha="a", headBranch="dev/v4.6.0/open")]}
        _, _, summary = self.go({}, self.state(pulls=[self.pull(1, "a")], runs=runs))
        self.assertIn("*v4.6.0-rc.1 is waiting at its gate*: [Release]", summary)
        self.assertIn("[cancel it](https://example.invalid/run/1) (`dev/v4.6.0/closed`)", summary)
        self.assertNotIn("(`dev/v4.6.0/open`)", summary)

    def test_a_failure_on_main_counts_only_while_it_is_the_latest_and_the_workflow_exists(self):
        runs = {"main": [self.a_run(conclusion="failure", name="pages-build-deployment"), self.a_run(name="Scorecard"),
                         self.a_run(conclusion="failure", name="Scorecard"), self.a_run(conclusion="failure", name="Check")]}
        _, _, summary = self.go({}, self.state(runs=runs, workflows=["pages-build-deployment", "Scorecard"]))
        self.assertIn("*pages-build-deployment failed on main*", summary)
        self.assertNotIn("Scorecard failed", summary)
        self.assertNotIn("Check failed", summary)

    def test_merged_branches_are_named_and_the_long_lived_ones_never(self):
        _, _, summary = self.go({}, self.state())
        self.assertIn("merged, can be deleted: `dev/v4.6.0/done`, `release/v4.1.0`\n", summary)

    def test_what_waits_stays_out_of_the_public_discussion_and_never_fails_the_run(self):
        p, calls, summary = self.go({}, self.state(runs_fail="waiting"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("pull requests and runs could not be read", summary)
        self.assertNotIn("Waiting for you", " ".join(" ".join(c) for c in calls))

    def test_a_long_list_still_fits_slack(self):
        self.go({}, self.state(pulls=[self.pull(n, "a", title="T" * 200) for n in range(40)]))
        text = Slack.posts[0]["attachments"][0]["blocks"][0]["text"]["text"]
        self.assertLess(len(text), 3000)
        self.assertRegex(text, r"and \d+ more, on the run's page$")

    def test_somebody_elses_title_cannot_make_a_link(self):
        self.go({}, self.state(pulls=[self.pull(1, "a", title="[free](http://evil.invalid) <!channel>")]))
        text, _ = self.slack_text()
        self.assertNotIn("<http://evil.invalid", text)
        self.assertNotIn("<!channel>", text)

    def test_actions_behind_wait_for_the_cooldown(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("waiting", os.path.join(HERE, "waiting.py"))
        w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(w)
        pin = "      - uses: actions/checkout@" + "a" * 40 + " # v5.1.0\n"
        w.branches = lambda: ["main", "release/v4.6"]
        w.run = lambda cmd: pin
        now = 1800000000
        for days, said in ((13, False), (15, True)):
            when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - days * 86400))
            w.gh = lambda *a: {"tag_name": "v7.0.1", "published_at": when}
            self.assertEqual(w.actions(now), ["`actions/checkout` v7.0.1 is out: v5.1.0 on main, release/v4.6"] if said else [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
