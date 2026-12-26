#!/usr/bin/env python3
"""Tests for job-outputs.py: outputs GitHub would drop, and the check before Gate 1 (#162)."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("job_outputs", os.path.join(HERE, "job-outputs.py"))
jo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jo)

RELEASE = os.path.join(HERE, "..", "workflows", "release.yaml")

# v4.6.0's shape: the image's name made from the secret, handed on as a job output.
DROPPED = """on:
  push:
    tags: ['v1']
jobs:
  image:
    runs-on: ubuntu-latest
    outputs:
      image: ${{ steps.name.outputs.image }}
      digest: ${{ steps.push.outputs.digest }}
    steps:
      - name: Log in
        uses: docker/login-action@0000000000000000000000000000000000000000 # v4
        with:
          username: ${{ secrets.DOCKERHUB_USERNAME }}
      - name: The image's name
        id: name
        env:
          DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
        run: echo "image=docker.io/$DOCKERHUB_USERNAME/shint" >> "$GITHUB_OUTPUT"
      - name: Push
        id: push
        run: echo "digest=sha256:abc" >> "$GITHUB_OUTPUT"
"""

# A token used by a step does not put the token in its outputs: that is fine.
TOKEN_USED = """on:
  push:
    tags: ['v1']
jobs:
  draft:
    runs-on: ubuntu-latest
    outputs:
      url: ${{ steps.draft.outputs.url }}
    steps:
      - name: Draft
        id: draft
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          URL="$(gh release create v1 --draft)"
          echo "url=$URL" >> "$GITHUB_OUTPUT"
"""

DIRECT = """on:
  push:
    tags: ['v1']
jobs:
  a:
    runs-on: ubuntu-latest
    outputs:
      who: ${{ secrets.DOCKERHUB_USERNAME }}
    steps:
      - run: "true"
"""

BRACED = DROPPED.replace("docker.io/$DOCKERHUB_USERNAME/shint", "docker.io/${DOCKERHUB_USERNAME}/shint")
MULTILINE = DROPPED.replace(
    """        run: echo "image=docker.io/$DOCKERHUB_USERNAME/shint" >> "$GITHUB_OUTPUT"\n""",
    """        run: |\n          echo "checking"\n          echo "image=docker.io/$DOCKERHUB_USERNAME/shint" >> "$GITHUB_OUTPUT"\n""")


def release_source():
    with open(RELEASE, encoding="utf-8") as f:
        return f.read()


class Check(unittest.TestCase):
    def test_an_output_written_from_a_secret_is_found(self):
        found = jo.secret_output_problems("w.yaml", DROPPED)
        self.assertEqual(len(found), 1, found)
        self.assertIn("job `image`, output `image`", found[0])
        self.assertIn("secrets.DOCKERHUB_USERNAME", found[0])

    def test_braces_and_multi_line_scripts_are_found_too(self):
        self.assertEqual(len(jo.secret_output_problems("w.yaml", BRACED)), 1)
        self.assertEqual(len(jo.secret_output_problems("w.yaml", MULTILINE)), 1)

    def test_an_output_made_from_a_secret_directly_is_found(self):
        found = jo.secret_output_problems("w.yaml", DIRECT)
        self.assertEqual(len(found), 1, found)
        self.assertIn("output `who` is made from a secret", found[0])

    def test_a_step_that_only_uses_a_secret_is_fine(self):
        self.assertEqual(jo.secret_output_problems("w.yaml", TOKEN_USED), [])

    def test_the_workflows_pass(self):
        paths = sorted(os.path.join(HERE, "..", "workflows", f) for f in os.listdir(os.path.join(HERE, "..", "workflows")) if f.endswith(".yaml"))
        self.assertEqual(jo.check(paths), [])

    def test_the_v460_release_would_have_been_caught(self):
        # the Docker Hub job as v4.6.0 had it: the name as an output
        old = release_source().replace(
            "    outputs:\n      digest: ${{ steps.push.outputs.digest }}\n    steps:\n      - name: Checkout code",
            "    outputs:\n      image: ${{ steps.image.outputs.image }}\n      digest: ${{ steps.push.outputs.digest }}\n    steps:\n      - name: Checkout code", 1)
        self.assertNotEqual(old, release_source())
        found = jo.secret_output_problems("release.yaml", old)
        self.assertTrue(any("job `docker-hub`, output `image`" in f for f in found), found)


class Gate(unittest.TestCase):
    def test_what_the_jobs_after_the_gates_read(self):
        needed = jo.required_outputs(release_source())
        self.assertIn(("docker-hub", "digest"), needed)
        self.assertIn(("ghcr", "image"), needed)
        self.assertIn(("verify-tag", "tag"), needed)
        self.assertIn("gate-outputs", needed[("docker-hub", "digest")])    # into the build record, for the final run (#171)
        self.assertIn("assure-rc", needed[("verify-tag", "rc")])
        self.assertNotIn(("docker-hub", "image"), needed)          # its name holds a secret: never an output (#162)
        self.assertFalse(any(dep in ("rc-gate", "gate-outputs") for dep, _ in needed))   # only jobs before the gate

    def test_the_release_has_the_check_before_gate_1(self):
        self.assertEqual(jo.gate_problems("release.yaml", release_source()), [])

    def test_gate_1_must_wait_for_it(self):
        src = release_source().replace("release-files, gate-outputs]\n    if: >-\n      !cancelled() &&\n      needs.github-release.result",
                                       "release-files]\n    if: >-\n      !cancelled() &&\n      needs.github-release.result", 1)
        self.assertNotEqual(src, release_source())
        self.assertTrue(any("`rc-gate` must need `gate-outputs`" in f for f in jo.gate_problems("release.yaml", src)))

    def test_it_must_need_every_job_whose_outputs_are_read(self):
        src = release_source().replace(
            "  gate-outputs:\n    name: Outputs and the build record\n    needs: [verify-tag, github-release, linux-packages, docker-hub, ghcr, release-files]",
            "  gate-outputs:\n    name: Outputs and the build record\n    needs: [verify-tag, github-release, linux-packages, docker-hub, release-files]", 1)
        self.assertNotEqual(src, release_source())
        found = jo.gate_problems("release.yaml", src)
        self.assertTrue(any("must need `ghcr`" in f for f in found), found)

    def test_without_the_job_it_says_so(self):
        found = jo.gate_problems("release.yaml", DROPPED)
        self.assertIn("no `gate-outputs` job", found[0])


def needs_all(**override):
    """A NEEDS where every output the release reads is set."""
    needs = {}
    for (dep, output) in jo.required_outputs(release_source()):
        needs.setdefault(dep, {"result": "success", "outputs": {}})["outputs"][output] = "x"
    for key, value in override.items():
        needs[key.replace("_", "-")] = value
    return needs


class Run(unittest.TestCase):
    def gh(self, jobs, notes):
        def fake(args):
            path = args[2]
            if path.endswith("/jobs?filter=latest&per_page=100"):
                return jobs
            return notes.get(path.rsplit("/", 2)[-2], [])
        return fake

    def run_gate(self, needs, jobs=(), notes=None):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
            f.write(release_source())
        try:
            env = {"NEEDS": json.dumps(needs), "REPO": "o/r", "RUN_ID": "1"}
            return jo.gate(f.name, env, gh=self.gh(list(jobs), notes or {}))
        finally:
            os.unlink(f.name)

    def test_everything_there_passes(self):
        self.assertEqual(self.run_gate(needs_all()), [])

    def test_an_empty_output_stops_it(self):
        needs = needs_all()
        needs["docker-hub"]["outputs"]["digest"] = ""
        found = self.run_gate(needs)
        self.assertEqual(len(found), 1, found)
        self.assertIn("needs.docker-hub.outputs.digest is empty", found[0])
        self.assertIn("gate-outputs", found[0])

    def test_a_missing_one_stops_it_too(self):
        needs = needs_all()
        del needs["ghcr"]["outputs"]["image"]
        self.assertTrue(any("needs.ghcr.outputs.image is empty" in f for f in self.run_gate(needs)))

    def test_a_skipped_docker_hub_is_left_out(self):
        self.assertEqual(self.run_gate(needs_all(docker_hub={"result": "skipped", "outputs": {}})), [])

    def test_a_job_it_does_not_need_is_named(self):
        needs = needs_all()
        del needs["ghcr"]
        self.assertTrue(any("`ghcr` is not among gate-outputs's needs" in f for f in self.run_gate(needs)))

    def test_a_dropped_output_warning_stops_it(self):
        jobs = [{"name": "Docker Hub image", "status": "completed", "check_run_url": "https://api.github.com/repos/o/r/check-runs/77"},
                {"name": "GHCR image", "status": "completed", "check_run_url": "https://api.github.com/repos/o/r/check-runs/78"},
                {"name": "Outputs and the build record", "status": "in_progress", "check_run_url": "https://api.github.com/repos/o/r/check-runs/79"}]
        notes = {"77": [{"level": "warning", "message": "Skip output 'image' since it may contain secret."}],
                 "78": [{"level": "warning", "message": "Node.js 20 actions are deprecated."}]}
        found = self.run_gate(needs_all(), jobs, notes)
        self.assertEqual(len(found), 1, found)
        self.assertIn("job `Docker Hub image`: Skip output 'image'", found[0])

    def test_an_unreadable_run_is_a_problem_not_a_pass(self):
        def broken(args):
            raise RuntimeError("HTTP 403")
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
            f.write(release_source())
        try:
            found = jo.gate(f.name, {"NEEDS": json.dumps(needs_all()), "REPO": "o/r", "RUN_ID": "1"}, gh=broken)
        finally:
            os.unlink(f.name)
        self.assertTrue(any("could not read this run's jobs" in f for f in found), found)


if __name__ == "__main__":
    unittest.main()
