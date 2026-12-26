#!/usr/bin/env python3
"""Job outputs that GitHub would drop, found before they cost a release (#162).

    python3 .github/scripts/job-outputs.py check [workflow.yaml ...]
    python3 .github/scripts/job-outputs.py gate .github/workflows/release.yaml

GitHub drops a job output that holds the value of a secret - the job's log has a
"Skip output 'x' since it may contain secret" warning, and the jobs that read the
output get an empty string. v4.6.0's Docker Hub tags failed that way: the image's
name was a job output made from the secret DOCKERHUB_USERNAME, and the job that
tags the image runs after Gate 2, so it only failed once the release was out.

check (make workflows; every file in .github/workflows/ without arguments):
  * no job output is built from a secret: its expression names `secrets.`, or the
    step it comes from writes it to $GITHUB_OUTPUT from a variable that step sets
    from a secret. A job that needs such a value works it out itself, from the
    secret in its own `env`. (A step that only uses a secret - a login, a token for
    gh - is fine: its outputs do not hold the secret.)
  * in the release (release.yaml): a job `gate-outputs` exists, Gate 1 (`rc-gate`)
    needs it, and it needs every job before the gates whose outputs a job after
    them reads - so `gate` below can see each of those outputs.

gate (the job gate-outputs, before Gate 1): every output the jobs after the gates
read from the jobs before them - worked out from release.yaml, so the list cannot
fall behind - is in NEEDS (the job's toJSON(needs)) and not empty; a job that was
skipped (Docker Hub outside dmartsapp/shint) is left out. Then each job of this run
(REPO, RUN_ID; gh with GH_TOKEN, actions: read and checks: read) is looked at for a
"Skip output" warning. Anything found stops the rc before Gate 1.

Exit status 0: nothing found; 1: what was found is listed; 2: usage.
Standard library only, like the other workflow checks.
"""

import glob
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RELEASE = "release.yaml"
GATE_JOB = "gate-outputs"   # the job that runs `gate`
RC_GATE = "rc-gate"         # Gate 1: everything from it on is "after the gates"
SKIP_OUTPUT = "Skip output"  # the start of GitHub's warning


def _triggers():
    """check-workflow-triggers.py, imported: its workflow reader (jobs_of, waits_for)."""
    spec = importlib.util.spec_from_file_location("check_workflow_triggers", os.path.join(HERE, "check-workflow-triggers.py"))
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


T = _triggers()


def indent_of(line):
    return len(line) - len(line.lstrip())


def block(lines, key, at):
    """The lines under `key:` at indentation `at` (one job's lines), until the
    next key at that indentation or less."""
    out, inside = [], False
    for line in lines:
        if inside:
            if line.strip() and indent_of(line) <= at:
                break
            out.append(line)
        elif indent_of(line) == at and line.strip() == key + ":":
            inside = True
    return out


def outputs_of(lines):
    """{name: expression} from a job's `outputs:` block."""
    found = {}
    for line in block(lines, "outputs", 4):
        if indent_of(line) == 6 and ":" in line:
            name, value = line.strip().split(":", 1)
            found[name.strip()] = value.strip()
    return found


def steps_of(lines):
    """Each step of a job: {"id", "env": {name: value}, "run": text}."""
    steps, current = [], None
    for line in block(lines, "steps", 4):
        stripped = line.strip()
        if indent_of(line) == 6 and stripped.startswith("- "):
            current = {"id": None, "env": {}, "run": "", "lines": []}
            steps.append(current)
            line = " " * 8 + stripped[2:]
        if current is None:
            continue
        current["lines"].append(line)
    for step in steps:
        body = step["lines"]
        for line in body:
            if indent_of(line) == 8 and line.strip().startswith("id:"):
                step["id"] = T.unquote(line.strip()[3:].strip())
        for line in block(body, "env", 8):
            if indent_of(line) == 10 and ":" in line:
                name, value = line.strip().split(":", 1)
                step["env"][name.strip()] = value.strip()
        run = []
        for i, line in enumerate(body):
            if indent_of(line) == 8 and line.strip().startswith("run:"):
                first = line.strip()[4:].strip()
                if first in ("|", ">", "|-", ">-"):
                    run = []
                    for more in body[i + 1:]:
                        if more.strip() and indent_of(more) <= 8:
                            break
                        run.append(more)
                else:
                    run = [first]
        step["run"] = "\n".join(run)
    return steps


def secret_output_problems(name, source):
    """Job outputs built from a secret, in one workflow file."""
    try:
        jobs = T.jobs_of(source)
    except ValueError as err:
        return ["%s: %s" % (name, err)]
    found = []
    for job, (_, lines) in sorted(jobs.items()):
        steps = {s["id"]: s for s in steps_of(lines) if s["id"]}
        for output, expression in sorted(outputs_of(lines).items()):
            where = "%s: job `%s`, output `%s`" % (name, job, output)
            if "secrets." in expression:
                found.append("%s is made from a secret: GitHub drops it (#162) - work the value out in the job that needs it" % where)
                continue
            for step_id, key in re.findall(r"steps\.([A-Za-z0-9_-]+)\.outputs\.([A-Za-z0-9_-]+)", expression):
                step = steps.get(step_id)
                if not step:
                    continue
                secret_vars = {var: re.search(r"secrets\.([A-Za-z0-9_]+)", value).group(1)
                               for var, value in step["env"].items() if "secrets." in value}
                for line in step["run"].splitlines():
                    if "GITHUB_OUTPUT" not in line or key + "=" not in line:
                        continue
                    direct = re.search(r"secrets\.([A-Za-z0-9_]+)", line)
                    used = [var for var in secret_vars if re.search(r"\$\{?%s\b" % re.escape(var), line)]
                    if direct or used:
                        secret = direct.group(1) if direct else secret_vars[used[0]]
                        found.append("%s comes from step `%s`, which writes it from secrets.%s: GitHub drops it (#162) - "
                                     "work the value out in the job that needs it" % (where, step_id, secret))
    return found


def required_outputs(source):
    """{(job before the gates, output): [jobs that read it]}, from release.yaml: the jobs after
    Gate 1, and gate-outputs itself - its build record carries the image digests to the final
    run (final.yaml, #171), so an output it reads is one the release needs as much."""
    jobs = T.jobs_of(source)
    after = {j for j in jobs if j == RC_GATE or T.waits_for(j, RC_GATE, jobs)}
    readers = after | ({GATE_JOB} if GATE_JOB in jobs else set())
    needed = {}
    for job in sorted(readers):
        for dep, output in re.findall(r"needs\.([A-Za-z0-9_-]+)\.outputs\.([A-Za-z0-9_-]+)", "\n".join(jobs[job][1])):
            if dep in jobs and dep not in after and dep != job:
                needed.setdefault((dep, output), [])
                if job not in needed[(dep, output)]:
                    needed[(dep, output)].append(job)
    return needed


def gate_problems(name, source):
    """The release's own rule: gate-outputs exists, Gate 1 needs it, and it needs every
    job whose outputs the jobs after the gates read."""
    try:
        jobs = T.jobs_of(source)
        needed = required_outputs(source)
    except ValueError as err:
        return ["%s: %s" % (name, err)]
    if GATE_JOB not in jobs:
        return ["%s: no `%s` job - nothing checks, before Gate 1, the outputs the jobs after the gates read (#162)" % (name, GATE_JOB)]
    found = []
    if RC_GATE in jobs and GATE_JOB not in jobs[RC_GATE][0]:
        found.append("%s: `%s` must need `%s`, so a missing output stops the rc before Gate 1" % (name, RC_GATE, GATE_JOB))
    have = set(jobs[GATE_JOB][0])
    for dep in sorted({dep for dep, _ in needed} - have):
        outs = sorted(o for d, o in needed if d == dep)
        found.append("%s: `%s` must need `%s`: the jobs after the gates read its %s" % (name, GATE_JOB, dep, ", ".join(outs)))
    return found


def check(paths):
    found = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            source = f.read()
        name = os.path.relpath(path)
        found += secret_output_problems(name, source)
        if os.path.basename(path) == RELEASE:
            found += gate_problems(name, source)
    return found


# --- gate: in the run, before Gate 1 ----------------------------------------------

def gh_lines(args):
    """gh api ... --jq '<one object per line>': the objects."""
    done = subprocess.run(["gh"] + args, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("gh %s: %s" % (" ".join(args[:2]), done.stderr.strip()[:300]))
    return [json.loads(l) for l in done.stdout.splitlines() if l.strip()]


def missing_outputs(needed, needs):
    """What is missing or empty in NEEDS, of the outputs the jobs after the gates read."""
    found = []
    for (dep, output), users in sorted(needed.items()):
        if dep not in needs:
            found.append("`%s` is not among %s's needs, so its output `%s` (read by %s) cannot be checked"
                         % (dep, GATE_JOB, output, ", ".join(users)))
            continue
        if needs[dep].get("result") == "skipped":
            continue
        value = (needs[dep].get("outputs") or {}).get(output)
        if value is None or not str(value).strip():
            found.append("needs.%s.outputs.%s is empty - %s would get nothing after the gates" % (dep, output, ", ".join(users)))
    return found


def dropped_outputs(repo, run_id, gh=gh_lines):
    """Every "Skip output" warning on this run's jobs: GitHub dropped that output."""
    found = []
    jobs = gh(["api", "--paginate", "repos/%s/actions/runs/%s/jobs?filter=latest&per_page=100" % (repo, run_id),
               "--jq", ".jobs[] | {name, status, check_run_url}"])
    for job in jobs:
        if job.get("status") != "completed" or not job.get("check_run_url"):
            continue
        check_run = job["check_run_url"].rstrip("/").rsplit("/", 1)[-1]
        notes = gh(["api", "--paginate", "repos/%s/check-runs/%s/annotations" % (repo, check_run),
                    "--jq", ".[] | {level: .annotation_level, message}"])
        for note in notes:
            if (note.get("message") or "").startswith(SKIP_OUTPUT):
                found.append("job `%s`: %s - GitHub dropped that output (#162)" % (job.get("name"), note["message"].strip()))
    return found


def gate(path, env=None, gh=gh_lines):
    env = os.environ if env is None else env
    with open(path, encoding="utf-8") as f:
        needed = required_outputs(f.read())
    try:
        needs = json.loads(env.get("NEEDS") or "{}")
    except ValueError:
        return ["NEEDS is not JSON"]
    found = missing_outputs(needed, needs)
    repo, run_id = env.get("REPO", ""), env.get("RUN_ID", "")
    if repo and run_id:
        try:
            found += dropped_outputs(repo, run_id, gh)
        except RuntimeError as err:
            found.append("could not read this run's jobs and their warnings (%s)" % err)
    else:
        found.append("REPO and RUN_ID are needed to look for dropped outputs")
    checked = sum(1 for (dep, _) in needed if dep in needs and needs[dep].get("result") != "skipped")
    if not found:
        print("All %d outputs the jobs after the gates read are here, and no job had one dropped." % checked)
    return found


def main(argv):
    if len(argv) < 2 or argv[1] not in ("check", "gate"):
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        print(__doc__.strip().splitlines()[3], file=sys.stderr)
        return 2
    if argv[1] == "check":
        paths = argv[2:] or sorted(glob.glob(os.path.join(HERE, "..", "workflows", "*.yaml")))
        found = check(paths)
    else:
        if len(argv) != 3:
            print("usage: job-outputs.py gate .github/workflows/release.yaml", file=sys.stderr)
            return 2
        found = gate(argv[2])
        found = ["::error title=Job output::" + f if os.environ.get("GITHUB_ACTIONS") else f for f in found]
    for problem in found:
        print(problem, file=sys.stderr if argv[1] == "check" else sys.stdout)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
