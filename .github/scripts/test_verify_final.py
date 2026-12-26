#!/usr/bin/env python3
"""Tests for verify-final.py, the final run's guard: a fake GitHub (its releases, the rc's run
and its build record) and a fake set of tags.

    python3 .github/scripts/test_verify_final.py
"""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("verify_final", os.path.join(HERE, "verify-final.py"))
vf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vf)

SHA, OTHER = "a" * 40, "b" * 40
REPO = "dmartsapp/shint"
DIGEST = "sha256:" + "cd" * 32


class Tags:
    """tag-rules' Repo, with the tags given and no branches needed (final tags look at rcs)."""

    def __init__(self, tags):
        self.t = tags

    def tags(self, pattern):
        import re
        return {k: v for k, v in self.t.items() if re.match(pattern, k)}


def record(**kw):
    base = {"rc": "v4.6.1-rc.2", "sha": SHA, "docker_hub": True, "docker_hub_digest": DIGEST, "ghcr_digest": DIGEST,
            "ghcr_image": "ghcr.io/dmartsapp/shint"}
    base.update(kw)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("build.json", json.dumps(base))
    return buf.getvalue()


def fake(releases=None, gate="success", runs=None, artifact=None, tags=None):
    releases = {"v4.6.1-rc.2": {"tag_name": "v4.6.1-rc.2", "draft": False, "prerelease": True},
                "v4.6.0": {"tag_name": "v4.6.0", "draft": False, "prerelease": False}} if releases is None else releases
    runs = [{"id": 7, "run_number": 3, "head_branch": "v4.6.1-rc.2", "html_url": "u7"},
            {"id": 5, "run_number": 1, "head_branch": "v4.6.1-rc.1"}] if runs is None else runs
    zipped = record() if artifact is None else artifact

    def gh(args, binary=False):
        path = args[-1]
        if path.endswith("/zip"):
            return zipped
        if "/releases/tags/" in path:
            tag = path.rsplit("/", 1)[1]
            if tag not in releases:
                raise RuntimeError("HTTP 404: Not Found")
            return json.dumps(releases[tag])
        if "/releases?" in path:
            return json.dumps([list(releases.values())])
        if "/workflows/release.yaml/runs" in path:
            return json.dumps({"workflow_runs": runs})
        if path.endswith("/jobs?filter=latest&per_page=100"):
            return json.dumps({"jobs": [{"name": "Gate 1 (rc): publish v4.6.1-rc.2 as a pre-release", "conclusion": gate}]})
        if "/artifacts?name=build-record" in path:
            return json.dumps({"artifacts": [{"id": 99, "name": "build-record", "expired": False}]})
        raise AssertionError("unexpected " + path)
    return gh, Tags(tags if tags is not None else {"v4.6.1-rc.1": OTHER, "v4.6.1-rc.2": SHA})


def verify(ref="refs/tags/v4.6.1", sha=SHA, **kw):
    gh, tags = fake(**kw)
    return vf.verify(ref, sha, REPO, gh, tags)


class Verify(unittest.TestCase):
    def test_the_newest_line(self):
        out, note = verify()
        self.assertEqual(out["tag"], "v4.6.1")
        self.assertEqual(out["rc"], "v4.6.1-rc.2")
        self.assertEqual((out["version"], out["minor"], out["major"]), ("4.6.1", "4.6", "4"))
        self.assertEqual(out["newest"], "true")
        self.assertEqual(out["rc_run"], "7")
        self.assertEqual(out["docker_hub_digest"], DIGEST)
        self.assertIn("is out as a pre-release", note)
        self.assertNotIn("farhansabbir", json.dumps(out))        # no output holds a secret (#162)

    def test_an_older_line(self):
        rel = {"v4.6.1-rc.2": {"tag_name": "v4.6.1-rc.2", "draft": False, "prerelease": True},
               "v4.7.0": {"tag_name": "v4.7.0", "draft": False, "prerelease": False},
               "v4.8.0-rc.1": {"tag_name": "v4.8.0-rc.1", "draft": False, "prerelease": True}}
        self.assertEqual(verify(releases=rel)[0]["newest"], "false")
        # an rc of a higher line is not a release of it
        del rel["v4.7.0"]
        self.assertEqual(verify(releases=rel)[0]["newest"], "true")

    def test_a_rerun_after_publishing(self):
        rel = {"v4.6.1": {"tag_name": "v4.6.1", "draft": False, "prerelease": False}}    # the rc's pre-release is gone
        out, note = verify(releases=rel)
        self.assertIn("published already: a re-run", note)

    def refused(self, fragment, **kw):
        with self.assertRaises(vf.Refused) as c:
            verify(**kw)
        self.assertIn(fragment, str(c.exception))

    def test_refusals(self):
        self.refused("not by 'refs/tags/v4.6.1-rc.2'", ref="refs/tags/v4.6.1-rc.2")
        self.refused("not by 'refs/heads/main'", ref="refs/heads/main")
        self.refused("newest rc, v4.6.1-rc.2", sha=OTHER)
        self.refused("there is no v4.6.1-rc.N", tags={})
        self.refused("did not pass Gate 1 (failure)", gate="failure")
        self.refused("there is no release run for v4.6.1-rc.2", runs=[{"id": 5, "run_number": 1, "head_branch": "v4.6.1-rc.1"}])
        self.refused("not out as a pre-release", releases={"v4.6.0": {"tag_name": "v4.6.0", "draft": False, "prerelease": False}})
        self.refused("is for v4.6.1-rc.1", artifact=record(rc="v4.6.1-rc.1"))
        self.refused("has no docker_hub_digest", artifact=record(docker_hub_digest=""))
        self.refused("has no ghcr_digest", artifact=record(ghcr_digest="latest"))

    def test_no_docker_hub_there(self):
        # a rehearsal repository or a fork: no Docker Hub image, no digest needed
        out, _ = verify(artifact=record(docker_hub=False, docker_hub_digest=""))
        self.assertEqual(out["docker_hub_digest"], "")

    def test_main_writes_outputs_and_says_no_in_an_error(self):
        gh, tags = fake()
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out")
            orig = vf.tag_rules.Repo
            vf.tag_rules.Repo = lambda pushing=None: tags
            try:
                buf = io.StringIO()
                sys_stdout, sys.stdout = sys.stdout, buf
                try:
                    self.assertEqual(vf.main({"REF": "refs/tags/v4.6.1", "SHA": SHA, "REPO": REPO, "GITHUB_OUTPUT": out}, gh=gh), 0)
                    self.assertEqual(vf.main({"REF": "refs/tags/v4.6.1-rc.2", "SHA": SHA, "REPO": REPO}, gh=gh), 1)
                finally:
                    sys.stdout = sys_stdout
            finally:
                vf.tag_rules.Repo = orig
            with open(out) as f:
                self.assertIn("newest=true\n", f.read())
            self.assertIn("::error title=Release refused::", buf.getvalue())
            self.assertIn("the newest line: Latest", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
