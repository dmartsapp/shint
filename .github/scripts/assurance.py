#!/usr/bin/env python3
"""Check a published shint release yourself, and write down what was found.

    make assurance VERSION=X.Y.Z [OUT=DIR] [ASSURANCE_ARGS="--only shint.linux.amd64"]
    python3 .github/scripts/assurance.py X.Y.Z [--out DIR] [--only FILE]... [--no-rebuild] [--no-vulncheck] [--keep]

For anyone - a security team above all - who wants to check a release without taking our
word for it. It is read-only: it downloads the release from GitHub and changes nothing there
or in this clone (the git refs it needs live under refs/assurance/ and are removed at the end).
It writes shint-vX.Y.Z-assurance.md, for people, and shint-vX.Y.Z-assurance.json, for tools.

What it checks:
  1. The tag's commit, and that every binary says it was built from it, unmodified (the
     version string it carries, and Go's build information: vcs.revision, vcs.modified).
  2. Every binary and package against its .sha256, against SHA256SUMS (from v4.6.0) and
     against the SHA-256 GitHub recorded when it was uploaded.
  3. Every attestation, with gh attestation verify: made by .github/workflows/release.yaml in
     dmartsapp/shint, from that commit, on a GitHub-hosted runner - each binary's provenance and
     its two SBOMs, each package's provenance. From v4.6.0 against shint.intoto.jsonl; earlier
     releases against GitHub's attestation store.
  4. Every binary rebuilt from that commit, with the Go version and settings its build
     information records and the version string it carries, and compared byte for byte.
  5. The signed check report make attest put on the commit: its SSH signature against
     .github/allowed_signers on main, the tree, every stage passed, its log when one was kept -
     and whether the signing key is one of the signer's SSH signing keys on GitHub.
  6. The SBOMs: each binary's CycloneDX and SPDX SBOM is the one its attestation carries.
  7. Vulnerabilities: the govulncheck report that gated the release, and govulncheck run now
     on the released linux/amd64 binary (-mode=binary: the Go and modules really in it).
  8. Exceptions: whatever did not pass, and every gosec (#nosec) and linter (nolint)
     suppression in the commit's Go code, with the reason written next to it.

Needs git, go (1.21 or newer: it fetches the release's Go version when this one differs), gh
(signed in) for the attestations, ssh-keygen for the signed report, govulncheck for step 7.
Exit status: 0 every check passed, 1 something did not (the report says what), 2 usage or setup.

The Release workflow runs it the moment a release goes live - the rc once Gate 1 publishes it,
the release once it is published (.github/scripts/assure-release.sh) - and the report goes on
the release and under its announcement in Discussions. SHINT_REPO=owner/name checks a release
in another repository: the workflow sets it, so a rehearsal in a throwaway copy checks the copy.
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
# The repository the release is in: dmartsapp/shint, or SHINT_REPO - the Release workflow
# sets it to its own repository, so a rehearsal in a throwaway copy checks the copy.
REPO = os.environ.get("SHINT_REPO") or "dmartsapp/shint"
if not re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", REPO):
    sys.exit("assurance: SHINT_REPO is not owner/name: %r" % REPO)
REPO_URL = "https://github.com/" + REPO
WORKFLOW = REPO + "/.github/workflows/release.yaml"
PREDICATES = [
    ("provenance", "https://slsa.dev/provenance/v1", None),
    ("CycloneDX", "https://cyclonedx.org/bom", ".cdx.json"),
    ("SPDX", "https://spdx.dev/Document/v2.3", ".spdx.json"),
]
VERSION_RE = re.compile(rb"v\d+\.\d+\.\d+(?:-rc\.\d+)?/[0-9a-f]{40}/\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4}")
ENV_KEY = re.compile(r"^(GO[A-Z0-9]+|CGO_ENABLED)$")
# What release.yaml's go build can leave in the build information besides the environment.
KNOWN_FLAGS = {"-buildmode", "-compiler", "-trimpath", "-tags", "-ldflags"}
SUPPRESSION_RE = re.compile(r"(#nosec\b.*|//\s*nolint\b.*)")
REF_NS = "refs/assurance/"
NOTES_NS = "refs/notes/assurance-"  # git notes --ref wants refs/notes/...
# The environment that changes what go build makes: cleared, then set from the binary's build information.
BUILD_ENV = {"GOOS", "GOARCH", "GOARM", "GOARM64", "GOAMD64", "GO386", "GOMIPS", "GOMIPS64", "GOPPC64", "GORISCV64",
             "GOWASM", "GOEXPERIMENT", "GOFIPS140", "GOFLAGS", "GOTOOLCHAIN", "GOWORK", "GOENV",
             "CGO_ENABLED", "CGO_CFLAGS", "CGO_CPPFLAGS", "CGO_CXXFLAGS", "CGO_LDFLAGS", "CC", "CXX"}


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


downloads = _load("downloads", "downloads.py")
checkreport = _load("check_report", "check-report.py")
sbom = _load("sbom", "sbom.py")  # its build_info also reads AIX's XCOFF binaries, which go version -m cannot


class Usage(Exception):
    pass


# --- small pure helpers (tested in test_assurance.py) ----------------------------------

def norm_version(v):
    """4.6.0, v4.6.0 or 4.6.0-rc.4 -> without the v; anything else is a usage error."""
    v = (v or "").strip()
    v = v[1:] if v.startswith("v") else v
    if not re.fullmatch(r"\d+\.\d+\.\d+(-rc\.\d+)?", v):
        raise Usage("VERSION must look like 4.6.0 (or 4.6.0-rc.4), not %r" % v)
    return v


def base_version(v):
    return v.split("-", 1)[0]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sums(text):
    """sha256sum's format ("<hex>  <name>", or " *<name>") -> {name: hex}."""
    out = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            out[parts[1].lstrip("*")] = parts[0]
    return out


def version_strings(data):
    """The distinct version strings release.yaml's -X main.Version=<tag>/<sha>/<time> left in a binary."""
    return sorted({m.decode() for m in VERSION_RE.findall(data)})


def build_plan(info):
    """What `go version -m -json` says about a binary -> how to build it again.

    {"go": "go1.27.5", "env": {...}, "tags": str|None, "revision", "modified", "problems": [...]}"""
    settings = {s.get("Key"): s.get("Value", "") for s in info.get("Settings") or []}
    plan = {
        "go": ((info.get("GoVersion") or "").split() or [""])[0],
        "env": {k: v for k, v in sorted(settings.items()) if ENV_KEY.match(k or "")},
        "tags": settings.get("-tags") or None,
        "revision": settings.get("vcs.revision", ""),
        "modified": settings.get("vcs.modified", ""),
        "module_version": (info.get("Main") or {}).get("Version", ""),
        "problems": [],
    }
    if not plan["go"].startswith("go"):
        plan["problems"].append("no Go version in its build information")
    if settings.get("-trimpath") != "true":
        plan["problems"].append("not built with -trimpath")
    if settings.get("-compiler", "gc") != "gc":
        plan["problems"].append("built with the %s compiler" % settings["-compiler"])
    extra = sorted(k for k in settings if k.startswith("-") and k not in KNOWN_FLAGS)
    if extra:
        plan["problems"].append("built with flags release.yaml does not use: " + ", ".join(extra))
    if settings.get("vcs") not in (None, "git"):
        plan["problems"].append("built from %s, not git" % settings.get("vcs"))
    return plan


SEMVER = re.compile(r"^v\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
PSEUDO = re.compile(r"(?:^v\d+\.\d+\.\d+-|[.-]0\.)\d{14}-[0-9a-f]{12}$")


def module_tag(version):
    """The tag the release's build saw, from the main module version Go wrote into the binary.
    Go 1.24 and later write that version from the repository's tags: the tag on the commit, when
    there is one - an rc's binaries say v4.6.0-rc.N, and stay so when they become v4.6.0. A
    rebuild where the commit also has v4.6.0 writes v4.6.0 and differs, so it is made where the
    commit has this tag and no other. None when the build saw no tag ("(devel)", a
    pseudo-version, a dirty tree): it is redone with every tag, as a pseudo-version is counted
    from them."""
    if not SEMVER.match(version or "") or PSEUDO.search(version):
        return None
    return version


def build_tree(work, commit, tag, repo=None):
    """A clone of the commit to build in, whose only tag is tag (or none): the checker's clone
    has every tag, and Go would write the newest one on the commit as the module version. --shared borrows
    the objects, so it is quick and small."""
    d = os.path.join(work, "build-" + (tag or "untagged"))
    shutil.rmtree(d, ignore_errors=True)
    run(["git", "clone", "-q", "--shared", "--no-checkout", "--no-tags", repo or ROOT, d])
    run(["git", "-C", d, "checkout", "-q", "--detach", commit])
    for t in out(["git", "-C", d, "tag", "--list"]).split():
        run(["git", "-C", d, "tag", "-d", t])
    if tag:
        run(["git", "-C", d, "-c", "tag.gpgSign=false", "tag", tag, commit])
    return d


def build_argv(version_string, out, tags=None):
    argv = ["go", "build", "-buildvcs=true", "-trimpath"]
    if tags:
        argv += ["-tags", tags]
    return argv + ["-ldflags=-s -w -X main.Version=" + version_string, "-o", out, "."]


def shell_line(env, go, version_string, out, tags=None):
    """The rebuild as one line someone can paste, in a checkout of the commit."""
    parts = ["%s=%s" % (k, env[k]) for k in sorted(env)] + ["GOTOOLCHAIN=" + go, "GOFLAGS=", "GOENV=off", "go build -buildvcs=true -trimpath"]
    if tags:
        parts.append("-tags '%s'" % tags)
    parts.append("-ldflags='-s -w -X main.Version=%s'" % version_string)
    parts.append("-o %s ." % out)
    return " ".join(parts)


def scan_suppressions(root):
    """Every #nosec and nolint comment in the Go code under root: [{"file", "line", "text"}], sorted."""
    found = []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("vendor", "testdata"))
        for name in sorted(files):
            if not name.endswith(".go"):
                continue
            path = os.path.join(d, name)
            with open(path, encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
            for i, line in enumerate(lines):
                m = SUPPRESSION_RE.search(line)
                if not m:
                    continue
                text = m.group(1).strip()
                # A reason that goes on in the comment lines right below belongs to it (at most three).
                for nxt in lines[i + 1:i + 4]:
                    c = re.match(r"^\s*//\s?(.*)$", nxt)
                    if not c or SUPPRESSION_RE.search(nxt) or not text.rstrip().endswith((":", ",", "-", "--")) and not c.group(1)[:1].islower():
                        break
                    text += " " + c.group(1).strip()
                found.append({"file": os.path.relpath(path, root).replace(os.sep, "/"), "line": i + 1, "text": text})
    return found


def govulncheck_summary(text):
    """The one line that says what a govulncheck text report found."""
    if "No vulnerabilities found" in text:
        return "No vulnerabilities found"
    m = re.search(r"Your code is affected by (\d+) vulnerabilit", text)
    if m:
        return "affected by %s vulnerabilit%s" % (m.group(1), "y" if m.group(1) == "1" else "ies")
    n = len(re.findall(r"^Vulnerability #\d+", text, re.M))
    return "%d vulnerabilit%s listed" % (n, "y" if n == 1 else "ies") if n else "no summary line found"


def rule_counts(sup):
    """"By rule: G304 x20, G115 x5, ...; 1 in tests." - the gosec rules named in the suppressions, most first."""
    rules = {}
    for s in sup:
        for r in sorted(set(re.findall(r"\bG\d{3}\b", s["text"]))):
            rules[r] = rules.get(r, 0) + 1
    tests = sum(1 for s in sup if s["file"].endswith("_test.go"))
    parts = ["By gosec rule: " + ", ".join("%s x%d" % (r, n) for r, n in sorted(rules.items(), key=lambda kv: (-kv[1], kv[0])))] if rules else []
    if tests:
        parts.append("%d in tests" % tests)
    return ("; ".join(parts) + ".") if parts else ""


def short(sha):
    return sha[:12] if sha else "?"


# --- the outside world -------------------------------------------------------------------

def run(argv, cwd=None, env=None, check=True, input=None):
    p = subprocess.run(argv, cwd=cwd, env=env, input=input, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError("%s: %s" % (" ".join(argv[:3]), (p.stderr or p.stdout).decode(errors="replace").strip()[-500:]))
    return p


def out(argv, **kw):
    return run(argv, **kw).stdout.decode().strip()


def git(*args, check=True):
    return run(["git", "-C", ROOT] + list(args), check=check)


def workflow_run(env):
    """The GitHub Actions run this is part of (its URL), or None outside one."""
    if env.get("GITHUB_ACTIONS") != "true" or not (env.get("GITHUB_REPOSITORY") and env.get("GITHUB_RUN_ID")):
        return None
    return "%s/%s/actions/runs/%s" % (env.get("GITHUB_SERVER_URL") or "https://github.com", env["GITHUB_REPOSITORY"], env["GITHUB_RUN_ID"])


def token():
    t = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not t and shutil.which("gh"):
        p = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        t = p.stdout.strip() if p.returncode == 0 else ""
    return t


def http(url, accept="application/vnd.github+json", auth=True):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "shint-assurance"})
    t = token() if auth else ""
    if t and url.startswith("https://api.github.com/"):
        req.add_header("Authorization", "Bearer " + t)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def download(url, path):
    if os.path.exists(path):
        return
    req = urllib.request.Request(url, headers={"User-Agent": "shint-assurance"})
    tmp = path + ".part"
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(tmp, path)


def tool(name, argv):
    if not shutil.which(name):
        return None
    p = subprocess.run(argv, capture_output=True, text=True)
    return (p.stdout or p.stderr).strip().splitlines()[0] if p.returncode == 0 and (p.stdout or p.stderr).strip() else None


def say(msg):
    print("assurance: " + msg, file=sys.stderr, flush=True)


def check(ok, detail):
    """One finding: ok is True (passed), False (did not) or None (could not be checked)."""
    return {"ok": ok, "detail": detail}


# --- the steps -----------------------------------------------------------------------------

def fetch_source(tag):
    """Fetch the tag and main's tip from GitHub into refs/assurance/, the notes too."""
    git("fetch", "-q", "--no-tags", REPO_URL,
        "+refs/tags/%s:%stag" % (tag, REF_NS),
        "+refs/heads/main:%smain" % REF_NS)
    for ref in ("checks", "check-logs"):
        git("fetch", "-q", "--no-tags", REPO_URL, "+refs/notes/%s:%s%s" % (ref, NOTES_NS, ref), check=False)
    commit = out(["git", "-C", ROOT, "rev-parse", REF_NS + "tag^{commit}"])
    tree = out(["git", "-C", ROOT, "rev-parse", commit + "^{tree}"])
    epoch, subject = out(["git", "-C", ROOT, "show", "-s", "--format=%ct%x00%s", commit]).split("\x00", 1)
    when = datetime.datetime.fromtimestamp(int(epoch), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"commit": commit, "tree": tree, "time": when, "subject": subject}


def cleanup_refs():
    refs = out(["git", "-C", ROOT, "for-each-ref", "--format=%(refname)", REF_NS, NOTES_NS + "checks", NOTES_NS + "check-logs"])
    for r in refs.split():
        git("update-ref", "-d", r, check=False)


def verify_attestation(path, predicate, commit, bundle):
    argv = ["gh", "attestation", "verify", path, "--repo", REPO, "--signer-workflow", WORKFLOW,
            "--source-digest", commit, "--deny-self-hosted-runners", "--predicate-type", predicate, "--format", "json"]
    if bundle:
        argv += ["--bundle", bundle]
    p = subprocess.run(argv, capture_output=True, text=True)
    if p.returncode != 0:
        lines = (p.stderr or p.stdout).strip().splitlines()
        return check(False, lines[-1] if lines else "exit %d" % p.returncode), None
    try:
        a = json.loads(p.stdout)[0]["verificationResult"]
        cert = a["signature"]["certificate"]
        detail = {"signer": cert.get("buildSignerURI"), "ref": cert.get("sourceRepositoryRef"),
                  "run": cert.get("runInvocationURI"), "runner": cert.get("runnerEnvironment")}
        return check(True, detail), a["statement"].get("predicate")
    except (ValueError, KeyError, IndexError, TypeError) as e:
        return check(False, "unreadable output from gh attestation verify (%s)" % e), None


def rebuild(src, name, plan, version_string, outdir):
    """Build the binary again from the checked-out commit; its SHA-256, or raise."""
    env = {k: v for k, v in os.environ.items() if k not in BUILD_ENV}
    env.update(plan["env"])
    env.update({"GOTOOLCHAIN": plan["go"], "GOFLAGS": "", "GOWORK": "off", "GOENV": "off"})
    target = os.path.join(outdir, name)
    run(build_argv(version_string, target, plan["tags"]), cwd=src, env=env)
    return sha256_file(target)


def signing_key_on_github(principal, keyline):
    """Is the allowed signer's key one of the principal's SSH signing keys on GitHub? True/False/None."""
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", principal or ""):
        return None
    try:
        keys = json.loads(http("https://api.github.com/users/%s/ssh_signing_keys" % principal))
    except Exception:
        return None
    want = " ".join(keyline.split()[:2])
    if any(" ".join((k.get("key") or "").split()[:2]) == want for k in keys):
        return True
    return "none" if not keys else False


def fingerprint(keyline):
    p = subprocess.run(["ssh-keygen", "-lf", "-"], input=keyline + "\n", capture_output=True, text=True)
    return p.stdout.split()[1] if p.returncode == 0 and len(p.stdout.split()) > 1 else "?"


def signed_report(src, commit, tree, log_from_zip):
    """Verify the signed check report on the commit; returns the section of the result."""
    sec = {"present": False}
    note = git("notes", "--ref=" + NOTES_NS + "checks", "show", commit, check=False)
    if note.returncode != 0:
        sec["check"] = check(False, "no signed check report on %s" % short(commit))
        return sec
    sec["present"] = True
    signers = git("show", REF_NS + "main:.github/allowed_signers", check=False)
    if signers.returncode != 0:
        sec["check"] = check(None, ".github/allowed_signers is not on main")
        return sec
    logp = git("notes", "--ref=" + NOTES_NS + "check-logs", "show", commit, check=False)
    log = logp.stdout if logp.returncode == 0 else None
    with tempfile.NamedTemporaryFile("wb", delete=False) as f:
        f.write(signers.stdout)
        allowed = f.name
    try:
        try:
            line = checkreport.verify(note.stdout, allowed, tree, max_age_days=10 ** 6, log=log)
            sec["check"] = check(True, line)
        except checkreport.Bad as e:
            sec["check"] = check(False, str(e))
            return sec
        raw, _ = checkreport.split_note(note.stdout)
        report = json.loads(raw)
        sec.update({"created": report.get("created"), "host": report.get("host"), "tools": report.get("tools"),
                    "stages": report.get("stages"), "log_kept": log is not None, "log_sha256": report.get("log_sha256")})
        principal = line.split()[2] if line.startswith("signed by ") else ""
        keyline = ""
        for l in signers.stdout.decode().splitlines():
            parts = l.split()
            if parts and not l.startswith("#") and principal in parts[0].split(","):
                keyline = " ".join(p for p in parts[1:] if not p.startswith("namespaces="))
        sec["principal"] = principal
        sec["key"] = fingerprint(keyline) if keyline else "?"
        sec["key_on_github"] = signing_key_on_github(principal, keyline) if keyline else None
        if log_from_zip is not None:
            same = sha256_bytes(checkreport.unzip_log(log_from_zip)) == report.get("log_sha256")
            sec["zip_log"] = check(same, "the one the signed report was made from" if same else "NOT the one the signed report was made from")
    finally:
        os.unlink(allowed)
    return sec


def vulncheck_now(binary):
    if not shutil.which(os.environ.get("GOVULNCHECK", "govulncheck")):
        return check(None, "govulncheck is not installed (go install golang.org/x/vuln/cmd/govulncheck@latest)")
    daily = _load("vulncheck_daily", "vulncheck-daily.py")
    r = daily.scan(["-mode=binary", binary], cwd=os.path.dirname(binary))
    if r["error"]:
        return check(None, "govulncheck failed: " + r["error"].splitlines()[-1])
    ver = subprocess.run([daily.GOVULNCHECK, "-version"], capture_output=True, text=True).stdout
    scanner = next((l.split(":", 1)[1].strip() for l in ver.splitlines() if l.startswith("Scanner:")), "govulncheck")
    called = sorted(r["called"])
    return check(not called, {"called": called, "imported": sorted(r["imported"]), "tool": scanner})


# --- the whole run ---------------------------------------------------------------------------

def assure(version, work, only=None, rebuild_bins=True, vulncheck=True):
    tag = "v" + version
    base = base_version(version)
    res = {"version": version, "tag": tag, "repo": REPO,
           "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "generator": {"script_commit": out(["git", "-C", ROOT, "rev-parse", "HEAD"]),
                         "script_modified": bool(out(["git", "-C", ROOT, "status", "--porcelain", "--", ".github/scripts"])),
                         "host": "%s/%s" % (platform.system().lower(), platform.machine()),
                         "go": tool("go", ["go", "version"]), "gh": tool("gh", ["gh", "--version"]),
                         "run": workflow_run(os.environ)},
           "artifacts": [], "sboms": [], "notes": []}
    for t in ("git", "go"):
        if not shutil.which(t):
            raise Usage("%s is not installed" % t)

    say("release %s: asking GitHub what it has" % tag)
    rel = json.loads(http("https://api.github.com/repos/%s/releases/tags/%s" % (REPO, tag)))
    assets = {a["name"]: a for a in rel.get("assets", [])}
    res["release"] = {"url": rel.get("html_url"), "published": rel.get("published_at"),
                      "prerelease": rel.get("prerelease"), "assets": len(assets)}
    bundle_layout = "shint.intoto.jsonl" in assets
    res["layout"] = "bundle" if bundle_layout else "separate"

    bins = [n for n in downloads.binaries() if n in assets]
    pkgs = [n for n in downloads.packages(base) if n in assets]
    missing = [n for n in downloads.binaries() + downloads.packages(base) if n not in assets]
    if missing:
        res["notes"].append("Not in this release (the current build makes them): " + ", ".join(missing))
    if only:
        unknown = [n for n in only if n not in bins + pkgs]
        if unknown:
            raise Usage("not a binary or package of %s: %s" % (tag, ", ".join(unknown)))
        bins = [n for n in bins if n in only]
        pkgs = [n for n in pkgs if n in only]

    rdir = os.path.join(work, "release")
    os.makedirs(rdir, exist_ok=True)
    extras = ["SHA256SUMS", "shint.intoto.jsonl", "shint.sboms.zip", "shint.reports.zip"] if bundle_layout else \
        ["govulncheck.txt"] + [b + ext for b in bins for _, _, ext in PREDICATES if ext and b + ext in assets]
    names = [f for n in bins + pkgs for f in (n, n + ".sha256") if f in assets] + [e for e in extras if e in assets]
    say("downloading %d files" % len(names))
    for n in names:
        download(assets[n]["browser_download_url"], os.path.join(rdir, n))
    path = lambda n: os.path.join(rdir, n)

    say("fetching %s and main from GitHub" % tag)
    src_info = fetch_source(tag)
    commit = src_info["commit"]
    res["commit"] = src_info

    # 2. checksums
    sums = parse_sums(open(path("SHA256SUMS")).read()) if os.path.exists(path("SHA256SUMS")) else {}
    def github_digest(n):
        d = assets[n].get("digest") or ""
        return d.split(":", 1)[1] if d.startswith("sha256:") else None
    for n in bins + pkgs:
        actual = sha256_file(path(n))
        side = parse_sums(open(path(n + ".sha256")).read()).get(n) if os.path.exists(path(n + ".sha256")) else None
        problems = []
        if side != actual:
            problems.append("its .sha256 says %s" % (short(side) if side else "nothing"))
        if github_digest(n) and github_digest(n) != actual:
            problems.append("GitHub recorded %s" % short(github_digest(n)))
        if sums and sums.get(n) != actual:
            problems.append("SHA256SUMS says %s" % short(sums.get(n)))
        res["artifacts"].append({"file": n, "kind": "binary" if n in bins else "package", "sha256": actual,
                                 "size": os.path.getsize(path(n)),
                                 "checksum": check(not problems, "; ".join(problems) or
                                                   ".sha256%s%s" % (", SHA256SUMS" if sums else "", ", GitHub's digest" if github_digest(n) else ""))})
    res["extras"] = []
    for e in extras:
        if os.path.exists(path(e)):
            actual = sha256_file(path(e))
            want = sums.get(e) or github_digest(e)
            res["extras"].append({"file": e, "sha256": actual,
                                  "checksum": check(None if want is None else want == actual,
                                                    "SHA256SUMS" if e in sums else ("GitHub's digest" if want else "nothing to check it against"))})

    # 1. the commit each binary says it came from
    plans = {}
    for a in res["artifacts"]:
        if a["kind"] != "binary":
            continue
        info = sbom.build_info(path(a["file"]))
        plan = build_plan(info)
        with open(path(a["file"]), "rb") as f:
            vs = version_strings(f.read())
        plan["version_string"] = vs[0] if len(vs) == 1 else None
        problems = list(plan["problems"])
        if len(vs) != 1:
            problems.append("%d version strings in it" % len(vs))
        elif vs[0].split("/")[1] != commit or vs[0].split("/")[0] not in (tag, "v" + base):
            problems.append("its version string is %s" % vs[0])
        if plan["revision"] != commit:
            problems.append("built from %s" % short(plan["revision"]))
        if plan["modified"] != "false":
            problems.append("built from a modified tree")
        a["origin"] = check(not problems, "; ".join(problems) or "built from %s, unmodified, %s" % (short(commit), plan["go"]))
        a["build"] = {"go": plan["go"], "env": plan["env"], "tags": plan["tags"], "version_string": plan["version_string"],
                      "module_version": plan["module_version"]}
        plans[a["file"]] = (plan, problems)

    # 3 and 6. attestations, and the SBOMs they carry
    have_gh = bool(shutil.which("gh"))
    bundle = path("shint.intoto.jsonl") if bundle_layout else None
    jobs = []
    for a in res["artifacts"]:
        preds = PREDICATES if a["kind"] == "binary" else PREDICATES[:1]
        a["attestations"] = {}
        for label, ptype, ext in preds:
            jobs.append((a, label, ptype, ext))
    sbom_zip = zipfile.ZipFile(path("shint.sboms.zip")) if os.path.exists(path("shint.sboms.zip")) else None
    if have_gh:
        say("verifying %d attestations" % len(jobs))
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda j: verify_attestation(path(j[0]["file"]), j[2], commit, bundle), jobs))
    else:
        results = [(check(None, "gh is not installed"), None)] * len(jobs)
    for (a, label, ptype, ext), (found, predicate) in zip(jobs, results):
        a["attestations"][label] = found
        if not ext:
            continue
        sbom_name = a["file"] + ext
        data = None
        if sbom_zip is not None:
            member = [m for m in sbom_zip.namelist() if m.endswith("/binaries/" + sbom_name)]
            data = sbom_zip.read(member[0]) if member else None
            where = member[0] if member else "shint.sboms.zip"
        elif os.path.exists(path(sbom_name)):
            with open(path(sbom_name), "rb") as f:
                data = f.read()
            where = sbom_name
        else:
            where = sbom_name
        if data is None:
            match = check(False, "not in the release")
        elif predicate is None:
            match = check(None, "its attestation could not be read")
        else:
            try:
                match = check(json.loads(data) == predicate, "the attested SBOM" if json.loads(data) == predicate else "differs from the attested SBOM")
            except ValueError:
                match = check(False, "not JSON")
        res["sboms"].append({"file": where, "binary": a["file"], "format": label,
                             "sha256": sha256_bytes(data) if data is not None else None, "attested": match})
    if sbom_zip is not None:
        res["image_sboms"] = [{"file": m, "sha256": sha256_bytes(sbom_zip.read(m))}
                              for m in sorted(sbom_zip.namelist()) if "/images/" in m and not m.endswith("/")]

    # 4. rebuild
    src = os.path.join(work, "src")
    if os.path.exists(src):
        git("worktree", "remove", "--force", src, check=False)
        shutil.rmtree(src, ignore_errors=True)
    git("worktree", "prune", check=False)
    git("worktree", "add", "-q", "--detach", src, commit)
    try:
        res["suppressions"] = scan_suppressions(src)
        if rebuild_bins:
            outdir = os.path.join(work, "rebuilt")
            os.makedirs(outdir, exist_ok=True)
            todo = [a for a in res["artifacts"] if a["kind"] == "binary"]
            say("rebuilding %d binaries from %s" % (len(todo), short(commit)))
            # a build that saw a tag is redone where the commit has that tag only; one that saw
            # none (a pseudo-version) needs the tags it was counted from, as the worktree has them
            trees = {None: src}
            for a in todo:
                t = module_tag(plans[a["file"]][0]["module_version"])
                if t not in trees:
                    trees[t] = build_tree(work, commit, t)

            def one(a):
                plan, problems = plans[a["file"]]
                if problems or not plan["version_string"]:
                    return check(None, "not rebuilt: " + "; ".join(problems or ["no version string"]))
                try:
                    got = rebuild(trees[module_tag(plan["module_version"])], a["file"], plan, plan["version_string"], outdir)
                except RuntimeError as e:
                    return check(False, "the build failed: %s" % e)
                return check(got == a["sha256"], "identical" if got == a["sha256"] else "differs: %s" % got)
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                for a, r in zip(todo, pool.map(one, todo)):
                    a["rebuilt"] = r
        for a in res["artifacts"]:
            a.setdefault("rebuilt", check(None, "not rebuilt" + ("" if a["kind"] == "binary" else ": a package")))

        # 5. the signed check report
        log_from_zip = None
        reports = path("shint.reports.zip")
        govuln_text = None
        if os.path.exists(reports):
            with zipfile.ZipFile(reports) as z:
                for m in z.namelist():
                    if m.endswith("/logs/make-check.log.gz"):
                        log_from_zip = z.read(m)
                    if m.endswith("/govulncheck.txt"):
                        govuln_text = z.read(m).decode(errors="replace")
        elif os.path.exists(path("govulncheck.txt")):
            govuln_text = open(path("govulncheck.txt"), errors="replace").read()
        say("checking the signed check report")
        res["check_report"] = signed_report(src, commit, src_info["tree"], log_from_zip)
    finally:
        git("worktree", "remove", "--force", src, check=False)
        for d in [d for d in os.listdir(work) if d.startswith("build-")]:
            shutil.rmtree(os.path.join(work, d), ignore_errors=True)

    # 7. vulnerabilities
    res["vulns"] = {"at_release": check(None if govuln_text is None else "No vulnerabilities found" in govuln_text,
                                        govulncheck_summary(govuln_text) if govuln_text is not None else "no govulncheck report in the release")}
    lx = "shint.linux.amd64"
    if vulncheck and os.path.exists(path(lx)):
        say("running govulncheck on %s" % lx)
        res["vulns"]["now"] = vulncheck_now(path(lx))
        res["vulns"]["now_on"] = lx
    res["verdict"] = verdict(res)
    return res


def findings(res):
    """Every check in the result: (where, what, finding)."""
    for a in res.get("artifacts", []):
        for what in ("checksum", "origin", "rebuilt"):
            if what in a:
                yield a["file"], what, a[what]
        for label, f in (a.get("attestations") or {}).items():
            yield a["file"], "attestation (%s)" % label, f
    for e in res.get("extras", []):
        yield e["file"], "checksum", e["checksum"]
    for s in res.get("sboms", []):
        yield s["file"], "SBOM matches its attestation", s["attested"]
    cr = res.get("check_report") or {}
    if "check" in cr:
        yield "the commit", "signed check report", cr["check"]
    if "zip_log" in cr:
        yield "shint.reports.zip", "make check log", cr["zip_log"]
    for k, f in (res.get("vulns") or {}).items():
        if isinstance(f, dict) and "ok" in f:
            yield "vulnerabilities", "govulncheck " + ("at release" if k == "at_release" else "now"), f


def verdict(res):
    """PASS when every check passed; FAIL when one did not; INCOMPLETE when some could not run.
    A package is never rebuilt, so its "not rebuilt" does not count."""
    failed = [(w, x, f) for w, x, f in findings(res) if f["ok"] is False]
    skipped = [(w, x, f) for w, x, f in findings(res) if f["ok"] is None
               and not (x == "rebuilt" and str(f["detail"]).startswith("not rebuilt: a package"))]
    return {"result": "FAIL" if failed else ("INCOMPLETE" if skipped else "PASS"),
            "failed": len(failed), "not_checked": len(skipped)}


# --- the report --------------------------------------------------------------------------------

def count(items, key):
    vals = [i[key]["ok"] for i in items if key in i]
    return sum(1 for v in vals if v is True), len(vals)


def mark(f):
    return {True: "ok", False: "**FAILED**", None: "not checked"}[f["ok"]]


def render(res):
    tag, commit = res["tag"], res["commit"]["commit"]
    arts = res["artifacts"]
    bins = [a for a in arts if a["kind"] == "binary"]
    v = res["verdict"]
    L = []
    w = L.append
    w("# shint %s - release assurance report" % tag)
    w("")
    head = {"PASS": "every check below passed",
            "FAIL": "%d check%s did not pass - see [Exceptions](#exceptions)" % (v["failed"], "" if v["failed"] == 1 else "s"),
            "INCOMPLETE": "%d check%s could not be run - see [Exceptions](#exceptions)" % (v["not_checked"], "" if v["not_checked"] == 1 else "s")}
    w("**Result: %s** - %s." % (v["result"], head[v["result"]]))
    w("")
    g = res["generator"]
    w("Made %s by `make assurance VERSION=%s` (shint `%s`) on %s with %s and %s%s. "
      "Anyone can make it again: see [Reproduce](#reproduce)." % (
          res["generated"].replace("T", " ").replace("Z", " UTC"), res["version"], short(g["script_commit"]), g["host"],
          (g["go"] or "no go").replace("go version ", ""), (g["gh"] or "no gh").split(" (")[0],
          ", in the Release workflow's [run](%s) the moment the release went live" % g["run"] if g.get("run") else ""))
    w("")
    w("## Summary")
    w("")
    w("| Check | Result |")
    w("|---|---|")
    c = res["commit"]
    ok_o, n_o = count(bins, "origin")
    w("| Release commit | [`%s`](%s/commit/%s) (%s, committed %s): %d of %d binaries say they were built from it, unmodified |" % (
        short(commit), REPO_URL, commit, tag, c["time"].replace("T", " ").replace("Z", " UTC"), ok_o, n_o))
    ok_c, n_c = count(arts, "checksum")
    w("| Checksums | %d of %d files match their `.sha256`%s and the SHA-256 GitHub recorded at upload |" % (
        ok_c, n_c, ", `SHA256SUMS`" if res["layout"] == "bundle" else ""))
    att = [f for a in arts for f in a.get("attestations", {}).values()]
    w("| Attestations | %d of %d verified%s: made by `release.yaml` in %s, from this commit, on GitHub-hosted runners |" % (
        sum(1 for f in att if f["ok"]), len(att), " against `shint.intoto.jsonl`" if res["layout"] == "bundle" else " against GitHub's attestation store", REPO))
    rb = [a["rebuilt"] for a in bins]
    w("| Rebuilt from source | %d of %d binaries identical, byte for byte |" % (sum(1 for f in rb if f["ok"]), len(rb)))
    cr = res.get("check_report") or {}
    if cr.get("check", {}).get("ok"):
        battery = next((s.get("detail") for s in cr.get("stages") or [] if s.get("name") == "black-box battery"), None)
        gh_key = {True: ", also an SSH signing key of github.com/%s" % cr["principal"],
                  False: ", **not** among github.com/%s's SSH signing keys" % cr["principal"],
                  "none": "; github.com/%s lists no SSH signing keys to compare it with" % cr["principal"],
                  None: ""}[cr.get("key_on_github")]
        w("| Signed check report | valid: signed by `%s` (key `%s`%s) at %s; all %d stages passed%s%s |" % (
            cr.get("principal"), cr.get("key"), gh_key, (cr.get("created") or "?").replace("T", " ").replace("Z", " UTC"),
            len(cr.get("stages") or []), "; black-box battery: " + battery if battery else "",
            "; its log kept" if cr.get("log_kept") else "; no log kept"))
    else:
        w("| Signed check report | %s: %s |" % (mark(cr.get("check", check(None, "?"))), cr.get("check", {}).get("detail")))
    sm = [s["attested"] for s in res["sboms"]]
    w("| SBOMs | %d of %d are the SBOMs their attestations carry |" % (sum(1 for f in sm if f["ok"]), len(sm)))
    vu = res.get("vulns", {})
    now = vu.get("now")
    now_text = ""
    if now:
        if isinstance(now["detail"], dict):
            called = now["detail"]["called"]
            now_text = "; now (%s, `%s`): %s" % (res["generated"][:10], vu.get("now_on"), ", ".join(called) + " called" if called else "nothing called")
        else:
            now_text = "; now: " + now["detail"]
    w("| Vulnerabilities | at release: %s%s |" % (vu.get("at_release", {}).get("detail"), now_text))
    sup = res.get("suppressions", [])
    w("| Exceptions | %d check%s failed, %d not checked; %d suppression%s in the code, listed below |" % (
        v["failed"], "" if v["failed"] == 1 else "s", v["not_checked"], len(sup), "" if len(sup) == 1 else "s"))
    w("")

    w("## Artifacts")
    w("")
    w("| File | SHA-256 | Checksum | Attestations | Rebuilt |")
    w("|---|---|---|---|---|")
    for a in arts:
        at = a.get("attestations", {})
        att_text = ", ".join("%s %s" % (k, "ok" if f["ok"] else mark(f)) for k, f in at.items())
        rb = a["rebuilt"]
        rb_text = "identical" if rb["ok"] else ("-" if a["kind"] == "package" else "%s: %s" % (mark(rb), rb["detail"]))
        w("| `%s` | `%s` | %s | %s | %s |" % (a["file"], a["sha256"], mark(a["checksum"]), att_text, rb_text))
    for e in res.get("extras", []):
        if not e["file"].endswith((".cdx.json", ".spdx.json")):  # those are under SBOMs
            w("| `%s` | `%s` | %s | - | - |" % (e["file"], e["sha256"], mark(e["checksum"])))
    if res["notes"]:
        w("")
        for n in res["notes"]:
            w("- " + n)
    w("")

    w("## Signed check report")
    w("")
    if cr.get("stages"):
        w("`make attest` ran `make check` on the maintainer's machine (%s), signed a report of it with an SSH key and attached it to the commit "
          "(`refs/notes/checks`). Checked against `.github/allowed_signers` on main: %s." % (
              "%s/%s" % (cr["host"].get("os"), cr["host"].get("arch")) if cr.get("host") else "?", cr["check"]["detail"]))
        w("")
        w("| Stage | Passed | Detail |")
        w("|---|---|---|")
        for s in cr["stages"]:
            w("| %s | %s | %s |" % (s.get("name"), "yes" if s.get("ok") else "**no**", s.get("detail", "")))
        w("")
        if cr.get("tools"):
            w("Tools: " + "; ".join("%s `%s`" % (k, v) for k, v in sorted(cr["tools"].items())) + ".")
            w("")
        if "zip_log" in cr:
            w("The log in `shint.reports.zip` (`logs/make-check.log.gz`) is %s." % cr["zip_log"]["detail"])
            w("")
    else:
        w("%s." % (cr.get("check") or {}).get("detail", "Not checked"))
        w("")

    w("## SBOMs")
    w("")
    w("Each binary's SBOMs, compared with the SBOM its attestation carries:")
    w("")
    w("| SBOM | SHA-256 | Attested |")
    w("|---|---|---|")
    for s in res["sboms"]:
        w("| `%s` | `%s` | %s |" % (s["file"], s["sha256"] or "-", "yes" if s["attested"]["ok"] else "%s: %s" % (mark(s["attested"]), s["attested"]["detail"])))
    if res.get("image_sboms"):
        w("")
        w("The container images' SBOMs are in `shint.sboms.zip` too; their attestations are in the registries and not checked here:")
        w("")
        for s in res["image_sboms"]:
            w("- `%s` `%s`" % (s["file"], s["sha256"]))
    w("")

    w("## Vulnerabilities")
    w("")
    w("- **At release:** the govulncheck report that gated the release says: %s." % vu.get("at_release", {}).get("detail"))
    gv = next((s.get("detail") for s in cr.get("stages") or [] if s.get("name") == "govulncheck"), None)
    if gv:
        w("- **In the signed check report:** govulncheck: %s." % gv)
    if now:
        if isinstance(now["detail"], dict):
            d = now["detail"]
            w("- **Now** (%s, %s, `-mode=binary` on `%s`): %s called%s." % (
                res["generated"][:10], d.get("tool") or "govulncheck", vu.get("now_on"),
                ", ".join(d["called"]) if d["called"] else "no vulnerable function",
                "; in modules or packages it contains but does not call: " + ", ".join(d["imported"]) if d["imported"] else ""))
        else:
            w("- **Now:** %s" % now["detail"])
    w("")

    w("## Exceptions")
    w("")
    bad = [(wh, x, f) for wh, x, f in findings(res) if f["ok"] is not True
           and not (x == "rebuilt" and str(f["detail"]).startswith("not rebuilt: a package"))]
    w("### Checks that did not pass")
    w("")
    if bad:
        for wh, x, f in bad:
            w("- `%s` - %s: %s - %s" % (wh, x, mark(f), f["detail"] if not isinstance(f["detail"], dict) else json.dumps(f["detail"])))
    else:
        w("None.")
    w("")
    w("### Suppressions in the code")
    w("")
    if sup:
        w("Where a linter's finding was looked at and left, with the reason written next to it. %s" % rule_counts(sup))
        w("")
        w("| Where | Suppression |")
        w("|---|---|")
        for s in sup:
            w("| [`%s:%d`](%s/blob/%s/%s#L%d) | `%s` |" % (s["file"], s["line"], REPO_URL, commit, s["file"], s["line"], s["text"].replace("|", "\\|")))
    else:
        w("None.")
    w("")
    w("### Not covered by this report")
    w("")
    w("- The Linux packages (`.deb`, `.rpm`) are checked by checksum and attestation, not rebuilt.")
    w("- The container images (Docker Hub, GHCR) are not checked here: `gh attestation verify oci://<image> --repo %s` checks them." % REPO)
    w("- What shint does not do, or does differently on some systems: [LIMITATIONS.md](%s/blob/%s/LIMITATIONS.md) at this commit; "
      "the [Known issues](%s/wiki/Known-issues) page." % (REPO_URL, commit, REPO_URL))
    w("")

    w("## Reproduce")
    w("")
    w("All of it (needs git, go, gh signed in, ssh-keygen and govulncheck):")
    w("")
    w("```sh")
    w("git clone %s && cd shint" % REPO_URL)
    w("make assurance VERSION=%s" % res["version"])
    w("```")
    w("")
    ex = next((a for a in bins if a["file"] == "shint.linux.amd64"), bins[0] if bins else None)
    if ex and ex.get("build", {}).get("version_string"):
        b = ex["build"]
        w("One binary by hand (`shasum -a 256` on macOS):")
        w("")
        w("```sh")
        w("curl -fsSLO %s/releases/download/%s/%s" % (REPO_URL, tag, ex["file"]))
        w("curl -fsSLO %s/releases/download/%s/%s.sha256 && sha256sum -c %s.sha256" % (REPO_URL, tag, ex["file"], ex["file"]))
        w("gh attestation verify %s --repo %s --signer-workflow %s --source-digest %s --deny-self-hosted-runners" % (ex["file"], REPO, WORKFLOW, commit))
        mtag = module_tag(b.get("module_version"))
        w("git clone --no-tags %s src && cd src && git checkout %s%s" % (REPO_URL, commit, " && git tag %s" % mtag if mtag else ""))
        w(shell_line(b["env"], b["go"], b["version_string"], "../rebuilt." + ex["file"], b["tags"]))
        w("cd .. && sha256sum %s rebuilt.%s    # both %s" % (ex["file"], ex["file"], ex["sha256"]))
        w("```")
        w("")
        if mtag:
            w("The clone has no tags but `%s`: Go (1.24 and later) writes the module version from the tags it finds, and the release's build saw only that one - %s. A clone with every tag would write another." % (
                mtag, "the release was built as its release candidate, and its files are that candidate's" if mtag != tag else "the release's own"))
            w("")
        w("Every binary is built the same way; what differs is its environment and the version string it carries (the build time is part of it, so it is read from the released binary):")
        w("")
        w("| Binary | Environment | Version string |")
        w("|---|---|---|")
        for a in bins:
            b = a.get("build") or {}
            env = " ".join("%s=%s" % kv for kv in sorted((b.get("env") or {}).items()))
            w("| `%s` | `%s GOTOOLCHAIN=%s` | `%s` |" % (a["file"], env, b.get("go"), b.get("version_string")))
        w("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version", help="the release: 4.6.0 (or v4.6.0, or an rc: 4.6.0-rc.4)")
    ap.add_argument("--out", default=".", help="where to write the report (default: here)")
    ap.add_argument("--work", help="a directory for the downloads and builds (default: a temporary one, removed afterwards)")
    ap.add_argument("--keep", action="store_true", help="keep the work directory")
    ap.add_argument("--only", action="append", help="check only this binary or package (repeatable)")
    ap.add_argument("--no-rebuild", action="store_true", help="skip rebuilding the binaries")
    ap.add_argument("--no-vulncheck", action="store_true", help="skip running govulncheck now")
    a = ap.parse_args(argv)
    try:
        version = norm_version(a.version)
    except Usage as e:
        print("assurance: %s" % e, file=sys.stderr)
        return 2
    work = os.path.abspath(a.work) if a.work else tempfile.mkdtemp(prefix="shint-assurance-")
    os.makedirs(work, exist_ok=True)
    try:
        res = assure(version, work, a.only, not a.no_rebuild, not a.no_vulncheck)
    except Usage as e:
        print("assurance: %s" % e, file=sys.stderr)
        return 2
    except urllib.error.HTTPError as e:
        print("assurance: GitHub said %s for %s" % (e.code, e.url), file=sys.stderr)
        return 2
    finally:
        cleanup_refs()
        if not a.keep and not a.work:
            shutil.rmtree(work, ignore_errors=True)
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.join(a.out, "shint-%s-assurance" % res["tag"])
    # No local paths in what may be published.
    private = lambda text: text.replace(work, "<work>").replace(ROOT, "<clone>").replace(os.path.expanduser("~"), "~")
    with open(stem + ".md", "w") as f:
        f.write(private(render(res)) + "\n")
    with open(stem + ".json", "w") as f:
        f.write(private(json.dumps(res, indent=2, sort_keys=True)) + "\n")
    v = res["verdict"]
    say("%s: %s (%d failed, %d not checked) - %s.md and .json" % (res["tag"], v["result"], v["failed"], v["not_checked"], stem))
    return 0 if v["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
