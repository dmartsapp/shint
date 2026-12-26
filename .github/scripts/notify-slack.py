#!/usr/bin/env python3
"""The outcome of a release run, from the run's own jobs: to Slack, to a failure
issue, and - for a release that was published - as an announcement.

    python3 .github/scripts/notify-slack.py

A release is two runs (#171), and this serves both, telling them apart by their jobs
(NEEDS has `approve` only in the final run):
- the rc run, .github/workflows/release.yaml, started by vX.Y.Z-rc.N: the build,
  Gate 1 (the rc published as a pre-release) and the rc's assurance report. Its
  message says the rc is out, or what stopped it; it announces nothing.
- the final run, .github/workflows/final.yaml, started by vX.Y.Z on the newest rc's
  commit: Gate 2, the release published from the rc's files, the images' tags, the
  tap, apt and dnf, winget and main's README row.

Run by two jobs at the end of each, which `need` every other job, so nothing is
waited for: each job's result (success, failure, cancelled, skipped) and outputs
arrive in NEEDS (the workflow's toJSON(needs)), and the run's job list (GitHub's
API) adds durations and the step each failed job failed in.

- announce: posts one message to Slack - the tag, what went out, one line per part
  with its result, what failed and where (and why a part was skipped: the part it
  needs did not pass), the failure issue if one was opened - and, when the final
  run published the release, announces it, for the people who use shint rather
  than the ones who build it: a second Slack post, and a discussion in the
  repository's Announcements category ("vX.Y.Z released", once per version). Both
  hold the release's one-line summary (releases/vX.Y.Z.md), the headline of each
  changelog entry for the version, how to get it, and links to the release notes,
  the changelog and the documentation.
  An rc that went out as a pre-release and was not released (Gate 2 rejected, or
  the final run cancelled there) gets its own discussion, "vX.Y.Z-rc.N
  pre-release"; an rc that became the release does not - the release is
  announced. Under either, as a comment: the release assurance report the
  assurance job made the moment it went live
  (ASSURANCE_DIR/shint-<tag>-assurance.md), whole when it fits in a comment. A
  re-run finds the discussion and updates its comment.
  An older line's release (verify-tag's `newest` is false) goes to neither
  Homebrew nor winget: those parts skipped are not a gap.
- report-failure (ISSUE_BODY set): writes the failure issue's body - every part
  with its result, each failed job and step, the run's link - and posts nothing.

Settings come from the environment:

  NEEDS               toJSON(needs) of the calling job: {job: {result, outputs}}
  GH_TOKEN            token for the gh CLI (actions: read, contents: read)
  REPO, TAG, SHA      owner/name, the tag (v4.5.0) and the commit it points at
  RUN_ID              the Release workflow's run (its jobs, their steps)
  ACTOR               who pushed the tag
  SERVER_URL          https://github.com
  SLACK_WEBHOOK_URL   the incoming webhook; without it nothing is posted to Slack
                      (a fork, or the secret not set) and the run still succeeds
  ANNOUNCE_DISCUSSIONS=1  also announce a published release in Discussions
                      (GH_TOKEN then needs discussions: write)
  ASSURANCE_DIR       where the assurance report is (shint-<tag>-assurance.md),
                      for the comment under the announcement (default assurance)
  ISSUE_BODY          write the failure issue's body to this file, and only that
  DRY_RUN=1           print the messages instead of posting them
  CHANGELOG           the changelog to announce from (default CHANGELOG.md)
  RELEASES_DIR        where releases/vX.Y.Z.md lives (default releases)

The webhook URL is a credential: it is never printed, logged or put in an error.
Standard library only, like the other scripts here.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

# The release is two runs (#171): the rc run (release.yaml: the build, Gate 1, the rc's
# assurance) and the final run (final.yaml: Gate 2, then the publishing). Each run's
# jobs, in the order they are shown: (job id, the start of the job's `name:` - a matrix
# job's names share it -, the label shown). Tests keep these lists, and the needs, in
# step with the two files. use() picks the run's; main() picks it from NEEDS.
RC_PARTS = [
    ("verify-tag", "Verify ", "Release checks"),
    ("lint", "golangci-lint", "golangci-lint"),
    ("vulncheck", "govulncheck", "govulncheck"),
    ("hadolint", "hadolint", "Dockerfile (hadolint)"),
    ("binaries", "Build ", "Binaries"),
    ("github-release", "Draft ", "The rc's draft"),
    ("docker-hub", "Docker Hub image", "Docker Hub image"),
    ("ghcr", "GHCR image", "GHCR image"),
    ("linux-packages", "deb and rpm packages", "deb and rpm packages"),
    ("release-files", "Attestations, SBOMs and reports", "Attestations, SBOMs, reports and logs on the draft"),
    ("gate-outputs", "Outputs and the build record", "Outputs and the build record"),
    ("rc-gate", "Gate 1 (rc)", "Gate 1: the rc pre-release"),
    ("assure-rc", "Assurance (rc)", "Assurance report on the rc"),
]
FINAL_PARTS = [
    ("verify-tag", "Verify ", "Release checks"),
    ("approve", "Gate 2 (final)", "Gate 2: the final approval"),
    ("publish", "Publish ", "GitHub release published"),
    ("assure", "Assurance (release)", "Assurance report on the release"),
    ("docker-hub-tags", "Docker Hub tags", "Docker Hub tags"),
    ("ghcr-tags", "GHCR tags", "GHCR tags"),
    ("homebrew", "Homebrew tap", "Homebrew tap"),
    ("package-repo", "Package repository", "apt and dnf repository"),
    ("winget", "winget pull request", "winget pull request"),
    ("readme-row", "main's README", "main's README row"),
]
# Each part's `needs:` in its file - to say why a part was skipped.
RC_NEEDS_OF = {
    "verify-tag": [],
    "lint": ["verify-tag"],
    "vulncheck": ["verify-tag"],
    "hadolint": ["verify-tag"],
    "binaries": ["verify-tag", "lint", "vulncheck", "hadolint"],
    "github-release": ["verify-tag", "vulncheck", "binaries"],
    "docker-hub": ["verify-tag", "binaries"],
    "ghcr": ["verify-tag", "binaries"],
    "linux-packages": ["verify-tag", "github-release"],
    "release-files": ["verify-tag", "github-release", "linux-packages", "docker-hub", "ghcr"],
    "gate-outputs": ["verify-tag", "github-release", "linux-packages", "docker-hub", "ghcr", "release-files"],
    "rc-gate": ["verify-tag", "github-release", "linux-packages", "docker-hub", "ghcr", "release-files", "gate-outputs"],
    "assure-rc": ["verify-tag", "rc-gate"],
}
FINAL_NEEDS_OF = {
    "verify-tag": [],
    "approve": ["verify-tag"],
    "publish": ["verify-tag", "approve"],
    "assure": ["verify-tag", "publish"],
    "docker-hub-tags": ["verify-tag", "publish"],
    "ghcr-tags": ["verify-tag", "publish"],
    "homebrew": ["verify-tag", "publish"],
    "package-repo": ["verify-tag", "publish"],
    "winget": ["verify-tag", "publish"],
    "readme-row": ["verify-tag", "publish"],
}
# The assurance reports: checks of what went out, made after it went out - one
# that fails says so (and opens the failure issue), and the release is still out.
ASSURANCE = {"assure-rc", "assure"}
# Docker Hub runs only in dmartsapp/shint (or where the variable DOCKER_HUB is
# "on"): skipped there - a fork or a rehearsal repository - it is not a gap.
MAY_SKIP = {"docker-hub", "docker-hub-tags"}
# Only the newest line goes to Homebrew and winget: skipped for an older line, they are
# not a gap either (verify-tag's `newest`).
NEWEST_ONLY = {"homebrew", "winget"}


def use(kind):
    """The run's parts: "rc" (release.yaml) or "final" (final.yaml)."""
    global KIND, PARTS, NEEDS_OF, BUILD, PUBLISHING, LABEL
    KIND = kind
    PARTS = RC_PARTS if kind == "rc" else FINAL_PARTS
    NEEDS_OF = RC_NEEDS_OF if kind == "rc" else FINAL_NEEDS_OF
    # The build: everything before the run's gate.
    BUILD = [p for p, _, _ in RC_PARTS[:[x[0] for x in RC_PARTS].index("rc-gate")]] if kind == "rc" else ["verify-tag"]
    # What a release is: these all passed means it was published, whole.
    PUBLISHING = [p[0] for p in PARTS if p[0] not in ASSURANCE]
    LABEL = {p[0]: p[2] for p in PARTS}


def kind_of(needs):
    """Which run NEEDS is from: the final run's has its gate, approve."""
    return "final" if "approve" in needs else "rc"


use("rc")
# The parts after the release that people get shint through, in their words: one that
# did not pass is named in the announcement ("not out yet") instead of the release
# counting as failed - the release itself is out (#162).
NOT_OUT = {
    "docker-hub-tags": "the Docker Hub image's version tags (`docker pull farhansabbir/shint:<version>`)",
    "ghcr-tags": "the GHCR image's version tags (`docker pull ghcr.io/dmartsapp/shint:<version>`)",
    "homebrew": "Homebrew (`brew upgrade shint`)",
    "package-repo": "apt and dnf (`apt upgrade`, `dnf upgrade`)",
    "winget": "winget",
}
# What the winget job's `state` output means, in a part's line.
WINGET_STATES = {
    "submitted": "submitted, waiting for Microsoft's review:",
    "open": "a pull request was already open:",
    "present": "already in winget",
    "older": "winget has a newer version",
    "not-yet": "not in winget yet (the first version is submitted by hand)",
    "skipped": "no WINGET_TOKEN",
}

GREEN, RED, AMBER = "#2EB67D", "#E01E5A", "#ECB22E"
ICON = {"success": ":white_check_mark:", "failure": ":x:", "cancelled": ":no_entry_sign:", "skipped": ":fast_forward:"}
MARK = {"success": "✅", "failure": "❌", "cancelled": "🚫", "skipped": "⏭️"}


def parse_time(text):
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return None


def human(seconds):
    if seconds is None:
        return None
    minutes, secs = divmod(int(seconds), 60)
    return "%dm %02ds" % (minutes, secs) if minutes else "%ds" % secs


def gh_json(args):
    """Run the gh CLI and parse its JSON output."""
    done = subprocess.run(["gh"] + list(args), capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("gh %s failed: %s" % (" ".join(args[:2]), done.stderr.strip()[:200]))
    return json.loads(done.stdout or "null")


def parse_needs(text):
    """NEEDS (toJSON(needs)) as {job: {"result": ..., "outputs": {...}}}; a job it does not
    name is missing, which reads as "did not run"."""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return {}
    out = {}
    for job, v in (data or {}).items():
        if isinstance(v, dict):
            out[job] = {"result": v.get("result") or "unknown", "outputs": v.get("outputs") or {}}
    return out


def fetch_jobs(gh, repo, run_id):
    """The run's jobs (name, conclusion, steps, times, URL), or [] when the API says nothing."""
    if not run_id:
        return []
    try:
        return gh(["api", "repos/%s/actions/runs/%s/jobs?per_page=100" % (repo, run_id)]).get("jobs") or []
    except (RuntimeError, AttributeError, TypeError):
        return []


def jobs_of(part, jobs):
    """The run's jobs that are this part - one, or a matrix job's legs."""
    prefix = next(p[1] for p in PARTS if p[0] == part)
    return [j for j in jobs if (j.get("name") or "").startswith(prefix)]


def failed_steps(part, jobs, limit=4):
    """'job › step' for each failed job of a part (a matrix's legs each), at most limit."""
    found = []
    for job in jobs_of(part, jobs):
        if job.get("conclusion") not in ("failure", "timed_out"):
            continue
        steps = [s["name"] for s in job.get("steps") or [] if s.get("conclusion") == "failure"]
        found.append("%s › %s" % (job["name"], steps[0]) if steps else job["name"])
    return found[:limit] + (["+%d more" % (len(found) - limit)] if len(found) > limit else [])


def part_duration(part, jobs):
    starts = [parse_time(j.get("started_at")) for j in jobs_of(part, jobs)]
    ends = [parse_time(j.get("completed_at")) for j in jobs_of(part, jobs)]
    starts, ends = [t for t in starts if t], [t for t in ends if t]
    if not starts or not ends or max(ends) < min(starts):
        return None
    return (max(ends) - min(starts)).total_seconds()


def result_of(part, needs):
    return needs.get(part, {}).get("result", "not run")


def why_skipped(part, needs):
    """For a skipped part: which part it needs did not pass."""
    for dep in NEEDS_OF.get(part, []):
        r = result_of(dep, needs)
        if r != "success":
            return "%s %s" % (LABEL[dep], "was skipped" if r == "skipped" else "did not pass (%s)" % r)
    return None


def newest_line(needs):
    return needs.get("verify-tag", {}).get("outputs", {}).get("newest", "true") != "false"


def passed_part(part, needs):
    r = result_of(part, needs)
    return r == "success" or (r == "skipped" and (part in MAY_SKIP or (part in NEWEST_ONLY and not newest_line(needs))))


def classify(needs):
    """(state, parts that passed). The rc run: 'refused' | 'rc-out' | 'unapproved' | 'failed';
    the final run: 'refused' | 'published' | 'partial' | 'unapproved' | 'failed'.
    'rc-out': Gate 1 published the rc as a pre-release - what the rc run is for.
    'partial': the GitHub release is published, and a part after it - an image's
    tags, the tap, the package repository, winget - did not pass: the release is
    out and is announced, with what is not out yet named (#162).
    'unapproved': everything built, and a gate did not pass - rejected, or the run
    cancelled at a gate - so the release was not published (the rc pre-release is,
    when only the final gate did not pass)."""
    passed = sum(1 for p, _, _ in PARTS if passed_part(p, needs))
    if result_of("verify-tag", needs) != "success":
        return "refused", passed
    if KIND == "rc":
        if result_of("rc-gate", needs) == "success":
            return "rc-out", passed
        if all(passed_part(p, needs) for p in BUILD):
            return "unapproved", passed
        return "failed", passed
    if all(passed_part(p, needs) for p in PUBLISHING):
        return "published", passed
    if result_of("publish", needs) == "success":
        return "partial", passed
    if result_of("approve", needs) != "success":
        return "unapproved", passed
    return "failed", passed


def not_out(needs):
    """The parts people get shint through that did not pass, in their words."""
    return [NOT_OUT[p] for p in NOT_OUT if not passed_part(p, needs)]


def published(needs):
    """What went out - only the publish phase publishes: the release, each image's
    tags, the tap and the package repository."""
    if KIND == "rc":
        return ["the rc pre-release"] if result_of("rc-gate", needs) == "success" else []
    return [LABEL[p] for p in ("publish", "docker-hub-tags", "ghcr-tags", "homebrew", "package-repo") if result_of(p, needs) == "success"]


def extra_for(part, outputs):
    """What a part handed on, worth a word in its line."""
    if part == "verify-tag" and outputs.get("version"):
        return "version %s" % outputs["version"]
    if part == "vulncheck" and outputs.get("vulnerabilities") not in (None, "", "unknown"):
        return "%s vulnerabilities" % outputs["vulnerabilities"]
    if part == "github-release" and outputs.get("assets"):
        return "%s files" % outputs["assets"]
    if part == "homebrew" and outputs.get("formula"):
        return outputs["formula"]
    if part == "package-repo" and outputs.get("repo"):
        return outputs["repo"] + " in pkg.dmarts.app"
    if part == "winget" and outputs.get("state"):
        return WINGET_STATES.get(outputs["state"], outputs["state"]) + (" %s" % outputs["pr"] if outputs.get("pr") else "")
    if part in ASSURANCE and outputs.get("result"):
        return outputs["result"]
    if part in ("docker-hub", "ghcr") and outputs.get("digest"):
        return "`%s`" % outputs["digest"].replace("sha256:", "")[:12]
    return None


def part_lines(needs, jobs, slack=True):
    """One line per part (Slack mrkdwn, or a Markdown table row): its result, what it
    handed on, how long it took, and - when it did not pass - why: the failed job and
    step, or the part it needed that did not pass."""
    lines = []
    for part, _, label in PARTS:
        result = result_of(part, needs)
        bits = []
        if result == "skipped":
            why = why_skipped(part, needs)
            bits.append("skipped: " + why if why else "skipped")
        elif result != "success":
            bits.append(result)
        extra = extra_for(part, needs.get(part, {}).get("outputs", {}))
        if extra and result == "success":
            bits.append(extra)
        took = human(part_duration(part, jobs)) if result != "skipped" else None
        if took:
            bits.append(took)
        fails = failed_steps(part, jobs)
        own = jobs_of(part, jobs)
        url = own[0].get("html_url") if len(own) == 1 else None
        if slack:
            name = "*<%s|%s>*" % (url, label) if url else "*%s*" % label
            text = "  ·  ".join(["%s  %s" % (ICON.get(result, ":grey_question:"), name)] + bits)
            text += "".join("\n        `%s`" % f for f in fails)
        else:
            name = "[%s](%s)" % (label, url) if url else label
            cell = "%s %s" % (MARK.get(result, "❔"), " · ".join(bits or [result]))
            if fails:
                cell += " - failed in " + ", ".join("`%s`" % f for f in fails)
            text = "| %s | %s |" % (name, cell.replace("|", "/"))
        lines.append(text)
    return lines


def build_payload(tag, repo, sha, subject, actor, server, run_id, needs, jobs, release_url, issue):
    """The Slack message (a legacy attachment holding Block Kit blocks, which is what
    gives it the coloured bar). Pure: no network, no environment."""
    state, passed = classify(needs)
    total = len(PARTS)
    # The rc this run built (v4.6.0-rc.2): two rcs of one version can be in flight,
    # so every message names the one it is about.
    rc = needs.get("verify-tag", {}).get("outputs", {}).get("rc") or ""
    of = " (%s)" % rc if rc else ""
    starts = [parse_time(j.get("started_at")) for j in jobs if j.get("started_at")]
    ends = [parse_time(j.get("completed_at")) for j in jobs if j.get("completed_at")]
    elapsed = human((max(ends) - min(starts)).total_seconds()) if starts and ends and max(ends) >= min(starts) else None

    if state == "published":
        color, headline = GREEN, ":rocket:  *shint %s is released*%s" % (tag, " from " + rc if rc else "")
        summary = "All %d parts passed" % total if passed == total else (
            "%d of %d parts passed  ·  the release is out; what did not pass came after it" % (passed, total))
    elif state == "partial":
        missing = [LABEL[p] for p in PUBLISHING if not passed_part(p, needs)]
        color, headline = AMBER, ":rocket:  *shint %s is released*%s - not everything went out: %s" % (
            tag, " from " + rc if rc else "", ", ".join(missing))
        summary = "%d of %d parts passed  ·  the release is out and announced; re-run the failed jobs once fixed" % (passed, total)
    elif state == "rc-out":
        color, headline = GREEN, ":test_tube:  *shint %s is out as a pre-release* - a candidate for %s: test it, then `make release` releases %s from it" % (rc or tag, tag, tag)
        summary = ("All %d parts passed" % total if passed == total else "%d of %d parts passed" % (passed, total)) + \
            "  ·  published: the pre-release only - %s waits for its tag and Gate 2" % tag
    elif state == "refused":
        color, headline = RED, ":no_entry:  *shint %s - the release was refused; nothing was built or published*" % (rc or tag)
        summary = ("An rc run is started by a tag vX.Y.Z-rc.N on a commit that is stamped, attested and on its line, with vX.Y.Z not made yet"
                   if KIND == "rc" else "A final run is started by the tag vX.Y.Z on the commit of its newest rc, once Gate 1 has published that rc")
    elif state == "unapproved" and KIND == "rc":
        color, headline = AMBER, ":hand:  *shint %s was built but not published* - Gate 1 (rc) did not pass (%s)" % (rc or tag, result_of("rc-gate", needs))
        summary = "%d of %d parts passed  ·  published: nothing - the rc's draft and the untagged images stay unseen" % (passed, total)
    elif state == "unapproved":
        color, headline = AMBER, ":hand:  *shint %s was not released* - %s is a pre-release, and Gate 2 (final) did not pass (%s)" % (tag, rc or "its rc", result_of("approve", needs))
        summary = "%d of %d parts passed  ·  published: nothing more - %s stays a pre-release, the images untagged" % (passed, total, rc or "the rc")
    else:
        color, headline = RED, ":rotating_light:  *shint %s%s - the release failed*" % (tag, of)
        out = published(needs)
        summary = "%d of %d parts passed  ·  published: %s" % (passed, total, ", ".join(out) if out else "nothing")
    if elapsed:
        summary += "  ·  finished in %s" % elapsed

    short = sha[:7]
    context = ["Tag *%s*" % (rc or tag), "Commit <%s/%s/commit/%s|`%s`>" % (server, repo, sha, short)]
    if subject:
        context.append(subject if len(subject) <= 80 else subject[:77] + "...")
    if actor:
        context.append("started by %s" % actor)

    buttons = []
    if release_url and state in ("published", "partial"):
        buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Release notes"}, "url": release_url, "style": "primary"})
    pre_url = needs.get("rc-gate", {}).get("outputs", {}).get("url")
    if pre_url and state == "rc-out":
        buttons.append({"type": "button", "text": {"type": "plain_text", "text": "The pre-release"}, "url": pre_url, "style": "primary"})
    run_url = "%s/%s/actions/runs/%s" % (server, repo, run_id) if run_id else "%s/%s/actions?query=branch%%3A%s" % (server, repo, tag)
    buttons.append({"type": "button", "text": {"type": "plain_text", "text": "The run"}, "url": run_url})
    if issue:
        buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Failure issue #%s" % issue},
                        "url": "%s/%s/issues/%s" % (server, repo, issue)})

    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": headline + "\n" + summary}},
        {"type": "divider"},
        {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(part_lines(needs, jobs))[:2900]}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": "  ·  ".join(context)}]},
        {"type": "actions", "elements": buttons},
    ]
    fallback = {"rc-out": "shint %s is out as a pre-release (%d of %d parts passed)" % (rc or tag, passed, total),
                "published": "shint %s released: %d of %d parts passed" % (tag, passed, total),
                "partial": "shint %s released, but not everything went out (%d of %d parts passed)" % (tag, passed, total),
                "refused": "shint %s: the release was refused, nothing was built" % tag,
                "unapproved": "shint %s: not released - a gate did not pass" % (rc or tag),
                "failed": "shint %s: the release failed (%d of %d parts passed)" % (tag, passed, total)}[state]
    return {"text": fallback, "attachments": [{"color": color, "blocks": blocks}]}


def issue_body(tag, sha, server, repo, run_id, needs, jobs):
    """The failure issue: every part with its result, each failed job and step, the run."""
    state, passed = classify(needs)
    run_url = "%s/%s/actions/runs/%s" % (server, repo, run_id)
    out = published(needs)
    went_out = ("**Published:** %s." % ", ".join(out) if out else "**Published:** nothing.") + (
        " The release is whole: what failed came after it." if state == "published"
        else " The release is out and was announced, with what did not go out named; re-run the failed jobs once fixed."
        if state == "partial"
        else " A part that did not pass stopped the parts that need it; the parts beside it ran.")
    lines = ["### CI failure: Release %s" % tag, "",
             "The %s failed on `%s` (commit `%s`): %d of %d parts passed." % (
                 "rc run (release.yaml)" if KIND == "rc" else "final run (final.yaml)", tag, sha, passed, len(PARTS)), "",
             "**Run:** %s" % run_url, "", went_out, "",
             "| Part | Result |", "|---|---|"]
    lines += part_lines(needs, jobs, slack=False)
    lines += ["", "Open the run, find the step that failed and read its log. Once it is fixed, "
              "**Re-run failed jobs** on the run starts the failed jobs again, and the ones that were "
              "skipped because of them."]
    return "\n".join(lines) + "\n"


# --- the announcement ------------------------------------------------------------------

DOCS_URL = "https://shint.dmarts.app/"
CHANGELOG_URL = "https://shint.dmarts.app/docs/changelog.html"
DOCKER_IMAGE = "farhansabbir/shint"   # the Docker Hub image the release workflow pushes
MAX_HIGHLIGHTS = 8                    # changelog headlines shown; the rest are counted
MAX_HEADLINE = 240                    # characters per headline, before it is cut


def changelog_entries(text, tag):
    """The entries ("- ..." items, one string each) of the changelog section for tag
    (## v4.4.0 - 2026-11-29), or [] when the changelog has no such section."""
    version = tag.lstrip("v")
    heading = re.compile(r"^## v%s( |$)" % re.escape(version))
    entries, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = bool(heading.match(line))
            continue
        if not inside:
            continue
        if line.startswith("- "):
            entries.append(line[2:].strip())
        elif entries and line.strip() and line.startswith("  "):
            entries[-1] += " " + line.strip()   # a wrapped entry
    return entries


def headline(entry):
    """What an entry says first: its leading bold sentence (with what comes before
    it, as in "Release process: **...**"), else its first sentence."""
    m = re.match(r"^([^*]{0,40}?)\*\*(.+?)\*\*", entry)
    if m:
        return (m.group(1) + "**" + m.group(2) + "**").strip()
    first = re.split(r"(?<=[.!?])\s", entry, maxsplit=1)[0]
    return first


def mrkdwn(md):
    """Markdown as Slack mrkdwn: &, < and > escaped, **bold** as *bold*, and
    [text](url) as <url|text>. `code` is the same in both."""
    text = md.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: "<%s|%s>" % (m.group(2), m.group(1)), text)
    return re.sub(r"\*\*(.+?)\*\*", r"*\1*", text)


def cut(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(" ", 1)[0] + "…"


def release_summary(text):
    """The Summary: line of a releases/vX.Y.Z.md, or None."""
    for line in text.splitlines():
        if line.startswith("Summary:"):
            return line[len("Summary:"):].strip() or None
    return None


def patch_of(tag):
    """For a patch release (v4.5.2), its minor version and that version's first
    release: ("v4.5", "v4.5.0"); None for vX.Y.0. A patch carries everything new in
    its minor version, and its announcement says so (owner's rule, 2026-12-13)."""
    m = re.match(r"^(v\d+\.\d+)\.(\d+)$", tag)
    if not m or m.group(2) == "0":
        return None
    return m.group(1), m.group(1) + ".0"


def release_page(tag):
    return "https://github.com/dmartsapp/shint/releases/tag/%s" % tag


def build_announcement(tag, summary, entries, release_url, missing=None):
    """The release announcement, posted after the result when the release is out, or
    None when the changelog has nothing for this version. missing: what people get
    shint through that is not out yet (NOT_OUT), named in it. Pure: no network."""
    items = [e for e in entries if not e.lower().startswith("release process")]
    if not items:
        return None
    shown = items[:MAX_HIGHLIGHTS]
    bullets = ["•  " + cut(mrkdwn(headline(e)), MAX_HEADLINE) for e in shown]
    if len(items) > len(shown):
        bullets.append("_...and %d more in the release notes._" % (len(items) - len(shown)))

    intro = ":tada:  *shint %s is out*" % tag
    if summary:
        intro += "\n" + mrkdwn(summary)
    version = tag.lstrip("v")
    get = ["Download from the <%s|release>" % release_url if release_url else "Download from GitHub",
           "`docker pull %s:%s`" % (DOCKER_IMAGE, version),
           "`go install github.com/dmartsapp/shint/v4@%s`" % tag]

    buttons = []
    if release_url:
        buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Release notes"}, "url": release_url, "style": "primary"})
    buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Changelog"}, "url": CHANGELOG_URL})
    buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Documentation"}, "url": DOCS_URL})

    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": intro}},
        {"type": "section", "text": {"type": "mrkdwn", "text": "*What's new*\n" + "\n".join(bullets)}},
    ]
    if missing:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text":
                       ":hourglass_flowing_sand:  *Not out yet:* %s. It follows as soon as it is fixed." % mrkdwn("; ".join(missing))}})
    patch = patch_of(tag)
    if patch:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text":
                       "A patch of %s, so it also has everything new in %s: <%s|%s release notes>" % (patch[0], patch[0], release_page(patch[1]), patch[1])}})
    blocks += [
        {"type": "context", "elements": [{"type": "mrkdwn", "text": "  ·  ".join(get)}]},
        {"type": "actions", "elements": buttons},
    ]
    fallback = "shint %s is out" % tag + (": " + summary if summary else "")
    return {"text": fallback, "attachments": [{"color": GREEN, "blocks": blocks}]}


def discussion_title(tag):
    return "%s released" % tag


def build_discussion(tag, summary, entries, release_url):
    """The Discussions announcement, in Markdown: every highlight (there is room), or
    None when the changelog has nothing for this version. Pure: no network."""
    items = [e for e in entries if not e.lower().startswith("release process")]
    if not items:
        return None
    release_url = release_url or "https://github.com/dmartsapp/shint/releases/tag/%s" % tag
    lines = ["**shint %s is out.**%s" % (tag, " " + summary if summary else ""), "", "## What's new", ""]
    lines += ["- " + headline(e) for e in items]
    patch = patch_of(tag)
    if patch:
        lines += ["", "This is a patch of %s, so it also has everything new in %s: see the [%s release notes](%s) and the [changelog](%s)." % (
            patch[0], patch[0], patch[1], release_page(patch[1]), CHANGELOG_URL)]
    lines += ["", "Every change, with the details, is in the [release notes](%s) and the [changelog](%s)." % (release_url, CHANGELOG_URL),
              "", "## Get it", "",
              "- [Download from the release](%s): a binary for each platform, with checksums, signed attestations and SBOMs" % release_url,
              "- `docker pull %s:%s`" % (DOCKER_IMAGE, tag.lstrip("v")),
              "- `go install github.com/dmartsapp/shint/v4@%s`" % tag,
              "", "[Documentation](%s)" % DOCS_URL]
    return "\n".join(lines) + "\n"


def rc_discussion_title(rc):
    return "%s pre-release" % rc


def build_rc_discussion(rc, tag, summary, entries, rc_url):
    """The announcement of an rc that went out and was not released: a pre-release, a
    candidate for tag, to test - with what is new in tag. None when the changelog has
    nothing for the version. Pure: no network."""
    items = [e for e in entries if not e.lower().startswith("release process")]
    if not items:
        return None
    rc_url = rc_url or release_page(rc)
    lines = ["**shint %s is out as a pre-release**: a release candidate for %s, to test - not the release.%s" % (
                 rc, tag, " " + summary if summary else ""),
             "", "## What's new in %s" % tag, ""]
    lines += ["- " + headline(e) for e in items]
    lines += ["", "Every change, with the details, is in the [pre-release's notes](%s) and the [changelog](%s)." % (rc_url, CHANGELOG_URL),
              "", "## Try it", "",
              "- [Download from the pre-release](%s): a binary for each platform, with checksums, signed attestations and SBOMs" % rc_url,
              "- `go install github.com/dmartsapp/shint/v4@%s`" % rc,
              "", "What you find - in the comments here, or in an [issue](https://github.com/dmartsapp/shint/issues) - "
              "decides what goes into %s. Packages, images and the Homebrew tap come with the release." % tag,
              "", "[Documentation](%s)" % DOCS_URL]
    return "\n".join(lines) + "\n"


# A comment holds at most 65,536 characters; gh takes the body as one argument.
COMMENT_LIMIT = 60000
ASSURANCE_MARK = "<!-- shint-assurance-report %s -->"
NOT_OUT_MARK = "<!-- shint-not-out-yet %s -->"


def not_out_comment(tag, missing):
    """The comment under a release's announcement when part of it is not out yet."""
    return "\n".join([NOT_OUT_MARK % tag,
                      "**Not out yet:** %s." % "; ".join(missing), "",
                      "The release itself is out - the binaries, checksums and attestations on the release page. "
                      "What is listed here follows as soon as it is fixed, and this comment will say so."]) + "\n"


def all_out_comment(tag):
    """The same comment, once a re-run has put out what was missing."""
    return "\n".join([NOT_OUT_MARK % tag, "**Everything is out now:** every part of %s is published." % tag]) + "\n"


def assurance_comment(tag, report, files_url):
    """The comment under the announcement: the release assurance report - whole, or
    cut at a section when it would not fit, with where the rest is. Pure: no network."""
    md, js = "shint-%s-assurance.md" % tag, "shint-%s-assurance.json" % tag
    head = "\n".join([
        ASSURANCE_MARK % tag,
        "**The release assurance report for %s**, made by the Release workflow the moment it went live. It is also on "
        "the %s, as [%s](%s/%s) and, for tools, [%s](%s/%s). `make assurance VERSION=%s` in a clone of the "
        "repository makes it again, on your own machine." % (tag, "pre-release" if "-rc." in tag else "release",
                                                              md, files_url, md, js, files_url, js, tag.lstrip("v")),
        "", "---", "", ""])
    body = head + report.strip() + "\n"
    if len(body.encode("utf-8")) <= COMMENT_LIMIT:
        return body
    tail = "\n\n---\n\n*The rest of the report is in [%s](%s/%s): all of it does not fit in a comment.*\n" % (md, files_url, md)
    room = COMMENT_LIMIT - len(head.encode("utf-8")) - len(tail.encode("utf-8"))
    text = report.strip().encode("utf-8")[:room].decode("utf-8", "ignore")
    cut_at = text.rfind("\n## ")
    return head + (text[:cut_at] if cut_at > 0 else text).rstrip() + tail


DISCUSSION_LOOKUP = """query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    id
    discussionCategories(first: 25) { nodes { id name } }
    discussions(first: 50, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { id title url } }
  }
}"""

DISCUSSION_CREATE = """mutation($repo: ID!, $category: ID!, $title: String!, $body: String!) {
  createDiscussion(input: {repositoryId: $repo, categoryId: $category, title: $title, body: $body}) {
    discussion { id url }
  }
}"""

COMMENTS_LOOKUP = """query($id: ID!) {
  node(id: $id) { ... on Discussion { comments(first: 100) { nodes { id body url } } } }
}"""

COMMENT_ADD = """mutation($discussion: ID!, $body: String!) {
  addDiscussionComment(input: {discussionId: $discussion, body: $body}) { comment { url } }
}"""

COMMENT_UPDATE = """mutation($comment: ID!, $body: String!) {
  updateDiscussionComment(input: {commentId: $comment, body: $body}) { comment { url } }
}"""


def discussion(gh, repo, title, body, category="Announcements"):
    """The discussion with this title - made, unless one exists already (a re-run):
    {"id", "url"}, or None if it could not be made. The body goes to gh as a raw
    field (-f), so nothing in it is read as a file name."""
    owner, name = repo.split("/", 1)
    try:
        found = gh(["api", "graphql", "-f", "query=" + DISCUSSION_LOOKUP, "-f", "owner=" + owner, "-f", "name=" + name])["data"]["repository"]
    except (RuntimeError, KeyError, TypeError) as err:
        print("could not look up the repository's discussions (%s)" % err)
        return None
    for d in found["discussions"]["nodes"]:
        if d["title"] == title:
            print("Discussions already has %r: %s" % (title, d["url"]))
            return {"id": d.get("id"), "url": d["url"]}
    ids = [c["id"] for c in found["discussionCategories"]["nodes"] if c["name"] == category]
    if not ids:
        print("the repository has no %r discussion category" % category)
        return None
    try:
        made = gh(["api", "graphql", "-f", "query=" + DISCUSSION_CREATE, "-f", "repo=" + found["id"],
                   "-f", "category=" + ids[0], "-f", "title=" + title, "-f", "body=" + body])
        d = made["data"]["createDiscussion"]["discussion"]
        return {"id": d.get("id"), "url": d["url"]}
    except (RuntimeError, KeyError, TypeError) as err:
        print("could not create the discussion (%s)" % err)
        return None


def announce_in_discussions(gh, repo, tag, body, category="Announcements"):
    """The release's discussion ("vX.Y.Z released"), made once: its URL, or None."""
    made = discussion(gh, repo, discussion_title(tag), body, category)
    return made["url"] if made else None


def comment_once(gh, discussion_id, mark, body, add=True):
    """The comment carrying mark under the discussion: updated if it is there (a
    re-run), else added - unless add is False. Its URL, or None if it was not
    posted (or, with add False, not there)."""
    try:
        nodes = gh(["api", "graphql", "-f", "query=" + COMMENTS_LOOKUP, "-f", "id=" + discussion_id])["data"]["node"]["comments"]["nodes"]
        mine = [c for c in nodes if mark in (c.get("body") or "")]
        if mine:
            made = gh(["api", "graphql", "-f", "query=" + COMMENT_UPDATE, "-f", "comment=" + mine[0]["id"], "-f", "body=" + body])
            return made["data"]["updateDiscussionComment"]["comment"]["url"]
        if not add:
            return None
        made = gh(["api", "graphql", "-f", "query=" + COMMENT_ADD, "-f", "discussion=" + discussion_id, "-f", "body=" + body])
        return made["data"]["addDiscussionComment"]["comment"]["url"]
    except (RuntimeError, KeyError, TypeError) as err:
        print("could not post the comment (%s)" % err)
        return None


def read_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def post(url, payload, attempts=3, sleep=time.sleep):
    """POST to the webhook. Returns True on Slack's 'ok'. Never prints the URL."""
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=20) as response:
                answer = response.read().decode("utf-8", "replace").strip()
            if answer == "ok":
                return True
            print("Slack answered %r" % answer[:80])
            return False  # a message Slack refuses will be refused again
        except urllib.error.HTTPError as err:
            print("Slack answered HTTP %d" % err.code)
            if 400 <= err.code < 500 and err.code != 429:
                return False
        except (urllib.error.URLError, OSError) as err:
            print("could not reach Slack (%s)" % type(err).__name__)
        if attempt < attempts:
            sleep(3 * attempt)
    return False


def write_step_summary(needs, jobs, tag):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as out:
        out.write("### Release %s\n\n| Part | Result |\n|---|---|\n%s\n" % (tag, "\n".join(part_lines(needs, jobs, slack=False))))


def main(env=None, gh=gh_json, sleep=time.sleep):
    env = os.environ if env is None else env
    repo, tag, sha = env.get("REPO", ""), env.get("TAG", ""), env.get("SHA", "")
    if not (repo and tag and sha):
        print("REPO, TAG and SHA are required", file=sys.stderr)
        return 2
    needs = parse_needs(env.get("NEEDS", ""))
    use(kind_of(needs))
    run_id = env.get("RUN_ID", "")
    server = env.get("SERVER_URL", "https://github.com")

    if env.get("ISSUE_BODY"):
        body = issue_body(tag, sha, server, repo, run_id, needs, fetch_jobs(gh, repo, run_id))
        with open(env["ISSUE_BODY"], "w", encoding="utf-8") as f:
            f.write(body)
        print(body)
        return 0

    url = env.get("SLACK_WEBHOOK_URL", "")
    dry = env.get("DRY_RUN") == "1"
    discussions = env.get("ANNOUNCE_DISCUSSIONS") == "1"
    if not url and not dry:
        print("SLACK_WEBHOOK_URL is not set (a fork, or the secret is missing): nothing to post to Slack.")
        if not discussions:
            return 0

    jobs = fetch_jobs(gh, repo, run_id)
    state, _ = classify(needs)
    release_url = needs.get("publish", {}).get("outputs", {}).get("url") or None
    issue = needs.get("report-failure", {}).get("outputs", {}).get("issue") or None
    subject = None
    try:
        subject = gh(["api", "repos/%s/commits/%s" % (repo, sha), "--jq", "{message: .commit.message}"])["message"].splitlines()[0]
    except (RuntimeError, IndexError, KeyError, TypeError):
        pass

    payload = build_payload(tag, repo, sha, subject, env.get("ACTOR", ""), server, run_id, needs, jobs, release_url, issue)
    print(payload["text"])
    write_step_summary(needs, jobs, tag)

    # The announcement: for a release that was published, whole - or, in Discussions
    # only, for an rc that went out and was not released. An rc that became the
    # release is not announced: the release is. Its assurance report goes under it.
    announcement = body = None
    title = went_out = None
    rc = needs.get("verify-tag", {}).get("outputs", {}).get("rc") or ""
    entries = summary = None
    # An rc whose final run's Gate 2 was rejected is announced on its own: it is out, as a
    # pre-release, and is not going to be released.
    rc_alone = KIND == "final" and state == "unapproved" and bool(rc)
    if state in ("published", "partial") or rc_alone:
        entries = changelog_entries(read_file(env.get("CHANGELOG", "CHANGELOG.md")), tag)
        summary = release_summary(read_file(os.path.join(env.get("RELEASES_DIR", "releases"), tag + ".md")))
    missing = not_out(needs) if state == "partial" else []
    if state in ("published", "partial"):
        announcement = build_announcement(tag, summary, entries, release_url, missing)
        body = build_discussion(tag, summary, entries, release_url)
        title, went_out = discussion_title(tag), tag
        if announcement is None:
            print("The changelog has no entries for %s: no announcement." % tag)
    elif entries is not None:
        rc_url = "%s/%s/releases/tag/%s" % (server, repo, rc)
        body = build_rc_discussion(rc, tag, summary, entries, rc_url)
        title, went_out = rc_discussion_title(rc), rc
        if body is None:
            print("The changelog has no entries for %s: %s is not announced." % (tag, rc))
    report = read_file(os.path.join(env.get("ASSURANCE_DIR", "assurance"), "shint-%s-assurance.md" % went_out)) if went_out else ""
    comment = assurance_comment(went_out, report, "%s/%s/releases/download/%s" % (server, repo, went_out)) if report else None
    if went_out and body is not None and not report:
        print("No assurance report for %s to put under its announcement (its assurance job made none)." % went_out)

    if dry:
        print(json.dumps(payload, indent=2))
        if announcement:
            print(json.dumps(announcement, indent=2))
        if body and discussions:
            print("--- the discussion %r ---\n%s" % (title, body))
            if missing:
                print("--- its comment: not out yet ---\n%s" % not_out_comment(tag, missing))
            if comment:
                print("--- its comment ---\n%s" % comment)
        return 0

    status = 0
    if url:
        if post(url, payload, sleep=sleep):
            print("Posted to Slack.")
            if announcement is not None:
                if post(url, announcement, sleep=sleep):
                    print("Posted the announcement to Slack.")
                else:
                    print("The announcement was not delivered to Slack.", file=sys.stderr)
                    status = 1
        else:
            print("The message was not delivered to Slack.", file=sys.stderr)
            status = 1
    if discussions and body is not None:
        made = discussion(gh, repo, title, body)
        if made:
            print("Announced in Discussions: %s" % made["url"])
            if made.get("id") and state == "partial":
                posted = comment_once(gh, made["id"], NOT_OUT_MARK % tag, not_out_comment(tag, missing))
                if posted:
                    print("What is not out yet is under it: %s" % posted)
                else:
                    print("What is not out yet was not posted under the announcement.", file=sys.stderr)
                    status = 1
            elif made.get("id") and state == "published":
                # a re-run that put out what an earlier run could not: say so under it
                if comment_once(gh, made["id"], NOT_OUT_MARK % tag, all_out_comment(tag), add=False):
                    print("Its 'not out yet' comment now says everything is out.")
            if comment and made.get("id"):
                posted = comment_once(gh, made["id"], ASSURANCE_MARK % went_out, comment)
                if posted:
                    print("The assurance report is under it: %s" % posted)
                else:
                    print("The assurance report was not posted under the announcement.", file=sys.stderr)
                    status = 1
        else:
            print("%s was not announced in Discussions." % went_out, file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
