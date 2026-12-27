#!/usr/bin/env python3
"""The final run's guard (final.yaml's first job, #171). make release pushes the tag vX.Y.Z on
the commit of the approved rc; this decides whether the run may release it, and how:

  * the ref is a tag vX.Y.Z, on the commit of vX.Y.Z's newest rc (tag-rules.py);
  * that rc's run (release.yaml) passed Gate 1, and its pre-release is out - or, on a re-run,
    vX.Y.Z is published already;
  * the rc run's build record (its artifact `build-record`: the commit, the rc and the image
    digests) is for this commit and this rc;
  * which line it is: the newest line - no published release of a higher minor - moves
    everything; an older line moves only its own names (`newest=false`).

    python3 .github/scripts/verify-final.py      REF, SHA, REPO, GH_TOKEN from the workflow;
                                                 every branch and tag fetched (fetch-depth 0)

Outputs (GITHUB_OUTPUT): tag, rc, version, minor, major, newest, rc_run, docker_hub_digest,
ghcr_digest, ghcr_image. No output holds a secret (#162). It fails closed: what it cannot
tell, it refuses. Standard library only.
"""
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("tag_rules", os.path.join(HERE, "tag-rules.py"))
tag_rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tag_rules)

FINAL_REF = re.compile(r"^refs/tags/(v(\d+)\.(\d+)\.(\d+))$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


class Refused(Exception):
    pass


def gh_cli(args, binary=False):
    r = subprocess.run(["gh"] + args, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).decode("utf-8", "replace").strip()[:300])
    return r.stdout if binary else r.stdout.decode()


def api(gh, path, paginate=False):
    out = gh(["api"] + (["--paginate", "--slurp"] if paginate else []) + [path])
    data = json.loads(out)
    if paginate:                       # --slurp: one list per page
        return [x for page in data for x in (page if isinstance(page, list) else [page])]
    return data


def release_of(gh, repo, tag):
    """The release for tag, or None when there is none (404)."""
    try:
        return api(gh, "repos/%s/releases/tags/%s" % (repo, tag))
    except RuntimeError as err:
        if "404" in str(err) or "Not Found" in str(err):
            return None
        raise


def newest_line(gh, repo, tag):
    """Whether tag's line is the newest: no published release of a higher X.Y."""
    mine = tuple(int(n) for n in tag[1:].split(".")[:2])
    for r in api(gh, "repos/%s/releases?per_page=100" % repo, paginate=True):
        m = re.match(r"^v(\d+)\.(\d+)\.\d+$", r.get("tag_name", ""))
        if m and not r.get("draft") and not r.get("prerelease") and (int(m.group(1)), int(m.group(2))) > mine:
            return False
    return True


def rc_run(gh, repo, rc, sha):
    """The release.yaml run for the tag rc on sha, and whether its Gate 1 passed."""
    runs = api(gh, "repos/%s/actions/workflows/release.yaml/runs?event=push&head_sha=%s&per_page=50" % (repo, sha)).get("workflow_runs", [])
    runs = sorted((r for r in runs if r.get("head_branch") == rc), key=lambda r: r.get("run_number", 0))
    if not runs:
        raise Refused("there is no release run for %s on %s: the rc's build is what this releases" % (rc, sha[:12]))
    run = runs[-1]
    jobs = api(gh, "repos/%s/actions/runs/%s/jobs?filter=latest&per_page=100" % (repo, run["id"])).get("jobs", [])
    gate = next((j for j in jobs if j.get("name", "").startswith("Gate 1")), None)
    if not gate or gate.get("conclusion") != "success":
        raise Refused("%s's run (%s) did not pass Gate 1 (%s): only a published rc is released"
                      % (rc, run.get("html_url", run["id"]), gate.get("conclusion") if gate else "no Gate 1 job"))
    return run


def build_record(gh, repo, run_id):
    arts = api(gh, "repos/%s/actions/runs/%s/artifacts?name=build-record" % (repo, run_id)).get("artifacts", [])
    arts = [a for a in arts if a.get("name") == "build-record" and not a.get("expired")]
    if not arts:
        raise Refused("the rc run %s has no build record (its artifact build-record): it is what names the images" % run_id)
    raw = gh(["api", "repos/%s/actions/artifacts/%s/zip" % (repo, arts[0]["id"])], binary=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return json.loads(z.read("build.json"))


def verify(ref, sha, repo, gh, rules_repo=None):
    m = FINAL_REF.match(ref)
    if not m:
        raise Refused("a final run is started by a release tag vX.Y.Z (make release pushes it), not by %r" % ref)
    tag = m.group(1)
    version = tag[1:]
    for p in tag_rules.problems(tag, sha, rules_repo or tag_rules.Repo()):
        raise Refused(p)
    rcs = (rules_repo or tag_rules.Repo()).tags(r"^%s-rc\.[1-9]\d*$" % re.escape(tag))
    rc = max(rcs, key=lambda t: int(t.rsplit(".", 1)[1]))
    run = rc_run(gh, repo, rc, sha)
    record = build_record(gh, repo, run["id"])
    if record.get("sha") != sha or record.get("rc") != rc:
        raise Refused("the build record of run %s is for %s on %s, not %s on %s" % (run["id"], record.get("rc"), str(record.get("sha"))[:12], rc, sha[:12]))
    for key in ("ghcr_digest",) + (("docker_hub_digest",) if record.get("docker_hub") else ()):
        if not DIGEST.match(record.get(key) or ""):
            raise Refused("the build record has no %s" % key)
    final = release_of(gh, repo, tag)
    if final and not final.get("draft"):
        note = "%s is published already: a re-run" % tag
    else:
        pre = release_of(gh, repo, rc)
        if not pre or pre.get("draft") or not pre.get("prerelease"):
            raise Refused("%s is not out as a pre-release: Gate 1 publishes it, and only a published rc is released" % rc)
        note = "%s is out as a pre-release" % rc
    newest = newest_line(gh, repo, tag)
    out = {"tag": tag, "rc": rc, "version": version, "minor": version.rsplit(".", 1)[0], "major": version.split(".")[0],
           "newest": "true" if newest else "false", "rc_run": str(run["id"]),
           "docker_hub_digest": record.get("docker_hub_digest") or "", "ghcr_digest": record["ghcr_digest"],
           "ghcr_image": record.get("ghcr_image") or ""}
    return out, note


def main(env, gh=gh_cli):
    try:
        out, note = verify(env.get("REF", ""), env.get("SHA", ""), env.get("REPO", ""), gh)
    except (Refused, RuntimeError, ValueError, KeyError, zipfile.BadZipFile) as err:
        print("::error title=Release refused::%s. Nothing was published." % err)
        return 1
    if env.get("GITHUB_OUTPUT"):
        with open(env["GITHUB_OUTPUT"], "a") as f:
            f.write("".join("%s=%s\n" % kv for kv in out.items()))
    line = "the newest line: Latest, every image name, Homebrew, winget, apt and dnf" if out["newest"] == "true" else \
        "an older line: only its own names - :%s and :%s - and apt and dnf; never Latest" % (out["minor"], out["version"])
    print("%s from %s (run %s): %s; %s." % (out["tag"], out["rc"], out["rc_run"], note, line))
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("Releasing **%s** from **%s** - %s. This is %s.\n" % (out["tag"], out["rc"], note, line))
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
