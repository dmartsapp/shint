#!/usr/bin/env python3
"""Enforce shint's rule for what may start a GitHub Actions workflow.

    python3 .github/scripts/check-workflow-triggers.py [workflow.yaml ...]

With no arguments it checks every file in .github/workflows/. Exit status 0
means every workflow follows the rule; 1 lists what does not.

The rule (only main runs actions - and, below, the checks of a pull request into a release line):

  * The only events are `push` and `workflow_call`. No pull_request, schedule,
    workflow_dispatch, workflow_run, ... - nothing a branch or a person can
    start.
  * A `push` trigger is `branches: [main]` together with `paths-ignore: ['**.md', 'CNAME']`,
    so a change to the README or CNAME alone runs nothing - and nothing else; the two tag triggers are the release's (below).
  * A reusable workflow (`workflow_call`) has no other trigger, so it cannot be
    started directly.

The release is two runs (#171), and the files are held to more, so that neither can
publish on its own and only the second publishes at all:
  * the rc run (RELEASE, release.yaml) is started by a release-candidate tag -
    `push: tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']` (RC_TAG_PATTERN), and nothing else;
    make release pushes it, and the first job refuses a commit that is not stamped,
    attested and on its line. It has a job `rc-gate` with `environment:` `name: rc`, and
    no publishing job (PUBLISH_JOBS) and no publishing secret (PUBLISH_SECRETS) at all;
  * the final run (FINAL, final.yaml) is started by a release tag - `push: tags:
    ['v[0-9]+.[0-9]+.[0-9]+']` (TAG_PATTERN) - and nothing else; make release pushes it on
    the rc's commit. It has a job `approve` with `environment:` `name: release` - the
    environment's required reviewer is the gate; every job in PUBLISH_JOBS exists, waits
    for `approve` (through `needs:`, directly or not) and states its own `if:`; and the
    secrets that publish (the tap's and the package repository's deploy keys, the winget
    token) appear only in jobs that wait for `approve`.
No other file may be started by a tag.

The other exception, as narrow as it can be: the daily vulnerability check
(SCHEDULED, vulncheck-daily.yaml) may run on a `schedule` - one `- cron:` line -
and by hand (`workflow_dispatch`), and nothing else may start it. A schedule
always runs main's own copy of the file, so no branch can change what it does,
and because it can be started at all, the file itself is held to more:
  * `permissions:` at the top, with `read` for everything but `issues` and
    `discussions`, which may be `write` (it opens issues and comments on the
    Security status discussion) - it can publish nothing;
  * no secret but GITHUB_TOKEN and SLACK_WEBHOOK_URL.

The last exception: the checks of a pull request (PULL_REQUEST, pull-request.yaml) run on
`pull_request` into a release line, release/vX.Y (#171) - the one workflow someone outside the
project can start, so it can read and nothing more:
  * `pull_request:` with `branches: ['release/v[0-9]+.[0-9]+']` (PR_BRANCHES) and no other key,
    and no other event - never pull_request_target, which runs with this repository's token
    and secrets;
  * a job `guard` (pr-guard.py: the branch names and the files), which every other job waits
    for, so nothing runs for a pull request the line does not take;
  * what the opener chose - `github.head_ref`, `github.event.pull_request.*` - only as the
    whole value of an environment variable (`NAME: ${{ ... }}`), never inside a script;
  * a top-level `permissions:` block, every value `read` or `none`, and no `write` (nor
    `write-all`) anywhere in the file, so no job can ask for more;
  * no secret at all, and no `environment:` but the last job's: `approve`, in the environment
    `pull-request` (PR_GATE_ENVIRONMENT; my approval, no secrets), waiting for every other job.
GitHub itself gives a fork's pull request a read-only token and no secrets, whatever the file
says; these rules keep the file honest about it, and keep a branch of this repository's own
from getting more than a fork would.

Only the `on:` block is read, and only in block style (the way every workflow
here is written). A form it cannot read is reported rather than guessed at:
the check fails closed. Standard library only, like docs/build.py.
"""
import glob
import os
import re
import sys

TAG_PATTERN = "v[0-9]+.[0-9]+.[0-9]+"
IGNORED_PATHS = ["**.md", "CNAME"]
SCHEDULED = {"vulncheck-daily.yaml"}
SCHEDULED_WRITES = {"issues", "discussions"}
SCHEDULED_SECRETS = {"GITHUB_TOKEN", "SLACK_WEBHOOK_URL"}
PULL_REQUEST = {"pull-request.yaml"}
PR_BRANCHES = "release/v[0-9]+.[0-9]+"
PR_GATE_JOB, PR_GATE_ENVIRONMENT = "approve", "pull-request"
OPENER_CHOSE = re.compile(r"github\.head_ref|github\.event\.pull_request\.(?!number\b)")
ENV_VALUE = re.compile(r"^\s+[A-Z][A-Z0-9_]*:\s*\$\{\{[^}]*\}\}\s*$")
RELEASE = {"release.yaml"}
FINAL = {"final.yaml"}
RC_TAG_PATTERN = "v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+"
RC_GATE_JOB, RC_GATE_ENVIRONMENT = "rc-gate", "rc"
GATE_JOB, GATE_ENVIRONMENT = "approve", "release"
PUBLISH_JOBS = {"publish", "docker-hub-tags", "ghcr-tags", "homebrew", "package-repo", "winget", "readme-row"}
PUBLISH_SECRETS = {"HOMEBREW_TAP_DEPLOY_KEY", "PACKAGES_DEPLOY_KEY", "WINGET_TOKEN"}


def strip_comment(line):
    """Drop a trailing `# comment` that is outside quotes."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def unquote(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        return text[1:-1]
    return text


def scalar_or_flow_list(text):
    """'' -> None; '[a, b]' -> ['a', 'b']; otherwise the unquoted scalar."""
    text = text.strip()
    if text == "":
        return None
    if text.startswith("["):
        if not text.endswith("]"):
            raise ValueError("unsupported flow list: " + text)
        inner = text[1:-1].strip()
        return [unquote(part) for part in inner.split(",")] if inner else []
    return unquote(text)


def parse_on_block(source):
    """The `on:` block of a workflow as nested dicts and lists.

    Raises ValueError for a shape this deliberately small reader does not
    understand (an inline `on: push`, a scalar where a mapping belongs, ...).
    """
    lines = []
    for raw in source.splitlines():
        line = strip_comment(raw).rstrip()
        if line.strip():
            lines.append(line)

    start = None
    for i, line in enumerate(lines):
        if line.startswith("on:") or line.startswith('"on":') or line.startswith("'on':"):
            start = i
            break
    if start is None:
        raise ValueError("no `on:` block found")
    if lines[start].split(":", 1)[1].strip():
        raise ValueError("`on:` must be written as a block (on:, then indented events), not inline")

    block = []
    for line in lines[start + 1:]:
        if not line.startswith((" ", "\t")):
            break  # the next top-level key
        block.append(line)
    if not block:
        raise ValueError("`on:` has no events")
    if any("\t" in line[: len(line) - len(line.lstrip())] for line in block):
        raise ValueError("tabs in the `on:` block")

    def parse(pos, indent):
        """Parse the mapping or list whose lines are indented by `indent`."""
        if block[pos].lstrip().startswith("- "):
            items = []
            while pos < len(block):
                cur = len(block[pos]) - len(block[pos].lstrip())
                if cur < indent:
                    break
                if cur > indent or not block[pos].lstrip().startswith("- "):
                    raise ValueError("unexpected line in list: " + block[pos].strip())
                items.append(unquote(block[pos].lstrip()[2:]))
                pos += 1
            return items, pos
        mapping = {}
        while pos < len(block):
            cur = len(block[pos]) - len(block[pos].lstrip())
            if cur < indent:
                break
            if cur > indent:
                raise ValueError("unexpected indentation: " + block[pos].strip())
            key, sep, rest = block[pos].strip().partition(":")
            if not sep:
                raise ValueError("expected `key:` but found: " + block[pos].strip())
            pos += 1
            value = scalar_or_flow_list(rest)
            if value is None and pos < len(block):
                child = len(block[pos]) - len(block[pos].lstrip())
                if child > indent:
                    value, pos = parse(pos, child)
            mapping[key.strip()] = value
        return mapping, pos

    first = len(block[0]) - len(block[0].lstrip())
    tree, end = parse(0, first)
    if end != len(block) or not isinstance(tree, dict):
        raise ValueError("could not read the whole `on:` block")
    return tree


def problems_in(tree):
    """Everything in a parsed `on:` tree that breaks the rule."""
    found = []
    for event in tree:
        if event not in ("push", "workflow_call"):
            found.append(
                "event `%s` is not allowed: only `push` and `workflow_call` may start a workflow" % event
            )
    if "workflow_call" in tree and set(tree) != {"workflow_call"}:
        found.append("a reusable workflow (`workflow_call`) must have no other trigger")
    if "push" not in tree:
        return found

    push = tree["push"]
    if not isinstance(push, dict):
        found.append("`push:` needs either `tags: ['%s']` or `branches: [main]` - bare `push:` runs for every branch and tag" % TAG_PATTERN)
        return found

    extra = set(push) - {"tags", "branches", "paths-ignore"}
    if extra:
        found.append("`push:` has unsupported keys: " + ", ".join(sorted(extra)))
    if "tags" in push:
        found.append("a tag starts only the release: release.yaml (`push: tags: ['%s']`) and final.yaml "
                     "(`push: tags: ['%s']`), found %r" % (RC_TAG_PATTERN, TAG_PATTERN, push["tags"]))
    elif "branches" in push:
        if push["branches"] != ["main"]:
            found.append("`push: branches:` must be exactly [main], found %r" % (push["branches"],))
        ignore = push.get("paths-ignore")
        if not isinstance(ignore, list) or sorted(ignore) != sorted(IGNORED_PATHS):
            found.append("a push-to-main workflow must have `paths-ignore: %r`, so a change to the README or CNAME alone runs nothing" % IGNORED_PATHS)
    else:
        found.append("`push:` needs either `tags: ['%s']` or `branches: [main]`" % TAG_PATTERN)
    return found


def top_level_mapping(source, key):
    """A top-level `key:` block of `name: value` lines, as a dict; None if there is none."""
    lines = [strip_comment(l).rstrip() for l in source.splitlines()]
    for i, line in enumerate(lines):
        if line == key + ":":
            out = {}
            for child in lines[i + 1:]:
                if not child.strip():
                    continue
                if not child.startswith((" ", "\t")):
                    break
                name, sep, value = child.strip().partition(":")
                if not sep or not value.strip():
                    raise ValueError("`%s:` must hold `name: value` lines only" % key)
                out[name.strip()] = unquote(value)
            return out
    return None


def scheduled_problems(tree, source):
    """The exception's own rules, for a file in SCHEDULED."""
    found = []
    extra = set(tree) - {"schedule", "workflow_dispatch"}
    if "schedule" not in tree or extra:
        found.append("the daily check may only have `schedule` (and `workflow_dispatch`)%s" % (
            ", not " + ", ".join("`%s`" % e for e in sorted(extra)) if extra else ""))
    sched = tree.get("schedule")
    if "schedule" in tree and not (isinstance(sched, list) and len(sched) == 1 and sched[0].startswith("cron:")):
        found.append("`schedule:` must be a single `- cron:` line")
    if tree.get("workflow_dispatch") not in (None, {}):
        found.append("`workflow_dispatch:` takes no inputs here")
    try:
        perms = top_level_mapping(source, "permissions")
    except ValueError as err:
        perms, found = {}, found + [str(err)]
    if perms is None:
        found.append("the daily check needs a top-level `permissions:` block")
    else:
        for name, value in sorted(perms.items()):
            if value not in ("read", "none") and not (name in SCHEDULED_WRITES and value == "write"):
                found.append("`permissions: %s: %s` - only %s may be write" % (name, value, " and ".join(sorted(SCHEDULED_WRITES))))
    for secret in sorted(set(re.findall(r"secrets\.([A-Za-z0-9_]+)", source)) - SCHEDULED_SECRETS):
        found.append("secret %s is not allowed in the daily check (only %s)" % (secret, ", ".join(sorted(SCHEDULED_SECRETS))))
    return found


def pull_request_problems(tree, source):
    """The pull request exception's own rules, for a file in PULL_REQUEST."""
    found = []
    if set(tree) != {"pull_request"} or tree.get("pull_request") != {"branches": [PR_BRANCHES]}:
        found.append("the pull request checks may only have `pull_request:` with `branches: ['%s']`, found: %r" % (PR_BRANCHES, tree))
    try:
        jobs = jobs_of(source)
    except ValueError as err:
        jobs, found = {}, found + [str(err)]
    if "guard" not in jobs:
        found.append("the pull request checks need a job `guard` (pr-guard.py) that every other job waits for")
    else:
        for name in sorted(jobs):
            if name != "guard" and not waits_for(name, "guard", jobs):
                found.append("job `%s` does not wait for `guard`: it would run for a pull request the line does not take" % name)
    for raw in source.splitlines():
        line = strip_comment(raw)
        if OPENER_CHOSE.search(line) and not ENV_VALUE.match(line):
            found.append("`%s` - what the opener chose may only be the whole value of an environment variable" % line.strip())
    try:
        perms = top_level_mapping(source, "permissions")
    except ValueError as err:
        perms, found = {}, found + [str(err)]
    if perms is None:
        found.append("the pull request checks need a top-level `permissions:` block")
    else:
        for name, value in sorted(perms.items()):
            if value not in ("read", "none"):
                found.append("`permissions: %s: %s` - the pull request checks may only read" % (name, value))
    for raw in source.splitlines():
        line = strip_comment(raw).strip()
        if line.endswith("write-all") or re.match(r"^[a-z-]+:\s*write$", line):
            found.append("`%s` - no job of the pull request checks may write" % line)
    for secret in sorted(set(re.findall(r"secrets\.([A-Za-z0-9_]+)", source))):
        found.append("secret %s is not allowed in the pull request checks: they use none" % secret)
    for name, (_, body) in sorted(jobs.items()):
        lines = [strip_comment(l).strip() for l in body]
        if any(l.startswith("environment:") for l in lines):
            if name != PR_GATE_JOB or "environment:" not in lines or "name: %s" % PR_GATE_ENVIRONMENT not in lines:
                found.append("`environment:` is not allowed in the pull request checks, but in the job `%s` with `name: %s`"
                             % (PR_GATE_JOB, PR_GATE_ENVIRONMENT))
    if PR_GATE_JOB not in jobs:
        found.append("the pull request checks need a last job `%s` in the environment `%s`: my approval" % (PR_GATE_JOB, PR_GATE_ENVIRONMENT))
    else:
        if "name: %s" % PR_GATE_ENVIRONMENT not in [strip_comment(l).strip() for l in jobs[PR_GATE_JOB][1]]:
            found.append("the job `%s` must have `environment:` with `name: %s`" % (PR_GATE_JOB, PR_GATE_ENVIRONMENT))
        for name in sorted(jobs):
            if name != PR_GATE_JOB and not waits_for(PR_GATE_JOB, name, jobs):
                found.append("`%s` does not wait for `%s`: my approval comes after every check" % (PR_GATE_JOB, name))
    return found


def jobs_of(source):
    """{job id: (its needs, its lines)} from the top-level `jobs:` block. A job is a
    `  id:` line at the block's first indentation; `needs:` may be a scalar or a
    flow list. Raises ValueError for a shape it does not read."""
    lines = source.splitlines()
    try:
        start = lines.index("jobs:")
    except ValueError:
        raise ValueError("no top-level `jobs:` block")
    jobs, current = {}, None
    for raw in lines[start + 1:]:
        line = strip_comment(raw).rstrip()
        if not line.strip():
            continue
        if not line.startswith(" "):
            break
        indent = len(line) - len(line.lstrip())
        if indent == 2:
            name = line.strip()
            if not name.endswith(":"):
                raise ValueError("unexpected line in `jobs:`: " + name)
            current = name[:-1]
            jobs[current] = ([], [])
        elif current is None:
            raise ValueError("unexpected indentation in `jobs:`")
        else:
            jobs[current][1].append(line)
            if indent == 4 and line.strip().startswith("needs:"):
                needs = scalar_or_flow_list(line.strip()[len("needs:"):])
                jobs[current][0].extend([needs] if isinstance(needs, str) else needs or [])
    return jobs


def waits_for(job, gate, jobs, seen=None):
    """Whether `job` needs `gate`, directly or through the jobs it needs."""
    seen = seen or set()
    for dep in jobs.get(job, ([], []))[0]:
        if dep == gate or (dep not in seen and waits_for(dep, gate, jobs, seen | {dep})):
            return True
    return False


def own_condition_problems(job, jobs):
    """A publishing job states its own `if:` - `!cancelled()` and the success of the gate or
    publishing job it needs. Without one, GitHub's implied `success()` looks at every job
    further up, so a job skipped on purpose (Docker Hub outside dmartsapp/shint) skips the
    publish after an approval that passed - found by the 2026-12-12 rehearsal."""
    needs, body = jobs[job]
    cond = next((l.strip()[len("if:"):].strip() for l in body if l.startswith("    if:")), "")
    want = ["needs.%s.result == 'success'" % d for d in needs if d == GATE_JOB or d in PUBLISH_JOBS]
    if "!cancelled()" in cond and all(w in cond for w in want):
        return []
    return ["the publishing job `%s` needs its own `if:` with `!cancelled()`%s: without it, a job skipped further up "
            "(Docker Hub outside dmartsapp/shint) skips it" % (job, "".join(" and `%s`" % w for w in want))]


def gate_problems(jobs, job, environment):
    gate = jobs.get(job)
    if gate is None:
        return ["no `%s` job: nothing gates it" % job]
    body = [l.strip() for l in gate[1]]
    if "environment:" not in body or "name: %s" % environment not in body:
        return ["the `%s` job must have `environment:` with `name: %s` (the required reviewer is the gate)" % (job, environment)]
    return []


def release_problems(tree, source):
    """The rc run's own rules, for a file in RELEASE: built and gated, and nothing published."""
    found = []
    push = tree.get("push")
    if set(tree) != {"push"} or not isinstance(push, dict) or push != {"tags": [RC_TAG_PATTERN]}:
        found.append("the rc run may only be started by `push: tags: ['%s']` (a release-candidate tag), found: %r"
                     % (RC_TAG_PATTERN, tree))
    try:
        jobs = jobs_of(source)
    except ValueError as err:
        return found + [str(err)]
    found += gate_problems(jobs, RC_GATE_JOB, RC_GATE_ENVIRONMENT)
    for job in sorted(set(jobs) & (PUBLISH_JOBS | {GATE_JOB})):
        found.append("the rc run has a job `%s`: publishing is the final run's (final.yaml)" % job)
    for job, (_, body) in sorted(jobs.items()):
        used = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", "\n".join(body))) & PUBLISH_SECRETS
        if used:
            found.append("job `%s` uses %s: no job of the rc run may - only the final run's, after its gate" % (job, ", ".join(sorted(used))))
    return found


def final_problems(tree, source):
    """The final run's own rules, for a file in FINAL: nothing published before its gate."""
    found = []
    push = tree.get("push")
    if set(tree) != {"push"} or not isinstance(push, dict) or push != {"tags": [TAG_PATTERN]}:
        found.append("the final run may only be started by `push: tags: ['%s']` (a release tag), found: %r"
                     % (TAG_PATTERN, tree))
    try:
        jobs = jobs_of(source)
    except ValueError as err:
        return found + [str(err)]
    found += gate_problems(jobs, GATE_JOB, GATE_ENVIRONMENT)
    for job in sorted(PUBLISH_JOBS):
        if job not in jobs:
            found.append("the publishing job `%s` is missing" % job)
        elif not waits_for(job, GATE_JOB, jobs):
            found.append("the publishing job `%s` does not wait for `%s`" % (job, GATE_JOB))
        else:
            found += own_condition_problems(job, jobs)
    for job, (_, body) in sorted(jobs.items()):
        used = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", "\n".join(body))) & PUBLISH_SECRETS
        if used and not waits_for(job, GATE_JOB, jobs):
            found.append("job `%s` uses %s before the gate: only jobs that wait for `%s` may" % (job, ", ".join(sorted(used)), GATE_JOB))
    return found


def check_file(path):
    try:
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
        tree = parse_on_block(source)
    except (OSError, ValueError) as err:
        return ["cannot read the triggers (%s)" % err]
    if os.path.basename(path) in SCHEDULED:
        return scheduled_problems(tree, source)
    if os.path.basename(path) in PULL_REQUEST:
        return pull_request_problems(tree, source)
    if os.path.basename(path) in RELEASE:
        return release_problems(tree, source)
    if os.path.basename(path) in FINAL:
        return final_problems(tree, source)
    return problems_in(tree)


def main(argv):
    paths = argv or sorted(glob.glob(".github/workflows/*.yaml") + glob.glob(".github/workflows/*.yml"))
    if not paths:
        print("no workflow files found", file=sys.stderr)
        return 1
    failed = False
    for path in paths:
        found = check_file(path)
        if found:
            failed = True
            for message in found:
                print("%s: %s" % (path, message), file=sys.stderr)
        else:
            print("ok  " + path)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
