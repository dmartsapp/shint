"""Tests for check-workflow-triggers.py:  python3 .github/scripts/test_check_workflow_triggers.py"""
import importlib.util
import os
import unittest

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("triggers", os.path.join(here, "check-workflow-triggers.py"))
triggers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(triggers)


def problems(on_block):
    """Problems for a workflow whose `on:` block is on_block (a str)."""
    return triggers.problems_in(triggers.parse_on_block("name: x\n" + on_block + "\njobs:\n  a:\n    runs-on: x\n"))


RELEASE = """on:
  push:
    tags:
      - 'v[0-9]+.[0-9]+.[0-9]+'
"""


class Accepted(unittest.TestCase):
    def test_release_tag_trigger(self):
        self.assertEqual(problems(RELEASE), [])

    def test_reusable_workflow_only(self):
        self.assertEqual(problems("on:\n  workflow_call:\n"), [])

    def test_push_to_main_ignoring_dot_github(self):
        block = "on:\n  push:\n    branches:\n      - main\n    paths-ignore:\n      - '.github/**'\n"
        self.assertEqual(problems(block), [])

    def test_flow_lists_and_comments(self):
        block = "on:  # what starts it\n  push:\n    branches: [main]\n    paths-ignore: ['.github/**']  # workflows only\n"
        self.assertEqual(problems(block), [])


class Refused(unittest.TestCase):
    def assert_refused(self, block, fragment):
        found = problems(block)
        self.assertTrue(any(fragment in f for f in found), "%r not in %r" % (fragment, found))

    def test_the_old_loose_tag_pattern(self):
        self.assert_refused("on:\n  push:\n    tags:\n      - 'v*.*.*'\n", "must be exactly")

    def test_a_second_tag_pattern(self):
        self.assert_refused(RELEASE + "      - 'release/**'\n", "must be exactly")

    def test_pull_request(self):
        self.assert_refused("on:\n  pull_request:\n    branches: [main]\n", "`pull_request` is not allowed")

    def test_schedule_and_manual_runs(self):
        self.assert_refused("on:\n  schedule:\n    - cron: '0 0 * * 0'\n", "`schedule` is not allowed")
        self.assert_refused("on:\n  workflow_dispatch:\n", "`workflow_dispatch` is not allowed")

    def test_release_branches(self):
        self.assert_refused("on:\n  push:\n    branches:\n      - 'release/**'\n      - main\n    paths-ignore: ['.github/**']\n", "must be exactly [main]")

    def test_main_without_ignoring_dot_github(self):
        self.assert_refused("on:\n  push:\n    branches: [main]\n", "paths-ignore")

    def test_main_ignoring_something_else(self):
        self.assert_refused("on:\n  push:\n    branches: [main]\n    paths-ignore: ['docs/**']\n", "paths-ignore")

    def test_bare_push_runs_everywhere(self):
        self.assert_refused("on:\n  push:\n", "bare `push:`")

    def test_tags_mixed_with_branches(self):
        self.assert_refused(RELEASE + "    branches: [main]\n", "must not be combined")

    def test_reusable_workflow_with_a_second_trigger(self):
        self.assert_refused("on:\n  workflow_call:\n  push:\n    tags:\n      - 'v[0-9]+.[0-9]+.[0-9]+'\n", "no other trigger")

    def test_unsupported_push_keys(self):
        self.assert_refused(RELEASE.replace("tags:", "tags-ignore:"), "unsupported keys")


class Unreadable(unittest.TestCase):
    """A shape the reader does not understand is an error, never a pass."""

    def test_inline_on(self):
        with self.assertRaises(ValueError):
            triggers.parse_on_block("on: push\njobs: {}\n")
        with self.assertRaises(ValueError):
            triggers.parse_on_block("on: [push, pull_request]\njobs: {}\n")

    def test_no_on_block(self):
        with self.assertRaises(ValueError):
            triggers.parse_on_block("name: x\njobs: {}\n")


DAILY = """name: Daily vulnerability check
on:
  schedule:
    - cron: '47 6 * * *'
  workflow_dispatch:
permissions:
  contents: read
  issues: write
  discussions: write
jobs:
  a:
    runs-on: x
    steps:
      - run: x
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}
"""


class DailyCheckException(unittest.TestCase):
    """vulncheck-daily.yaml alone may run on a schedule and by hand, and is held to more."""

    def check(self, text, name="vulncheck-daily.yaml"):
        import tempfile
        d = tempfile.mkdtemp()
        path = os.path.join(d, name)
        with open(path, "w") as f:
            f.write(text)
        return triggers.check_file(path)

    def assert_refused(self, text, fragment, name="vulncheck-daily.yaml"):
        found = self.check(text, name)
        self.assertTrue(any(fragment in m for m in found), found)

    def test_the_daily_check_is_accepted(self):
        self.assertEqual(self.check(DAILY), [])
        self.assertEqual(self.check(DAILY.replace("  workflow_dispatch:\n", "")), [])

    def test_only_that_file(self):
        self.assert_refused(DAILY, "`schedule` is not allowed", name="nightly.yaml")

    def test_no_other_trigger(self):
        self.assert_refused(DAILY.replace("  workflow_dispatch:\n", "  workflow_dispatch:\n  push:\n    branches: [main]\n"), "not `push`")

    def test_one_cron_line(self):
        self.assert_refused(DAILY.replace("    - cron: '47 6 * * *'\n", "    - cron: '47 6 * * *'\n    - cron: '0 * * * *'\n"), "single `- cron:` line")

    def test_permissions_required_and_limited(self):
        self.assert_refused(DAILY.replace("permissions:\n  contents: read\n  issues: write\n  discussions: write\n", ""), "needs a top-level `permissions:`")
        self.assert_refused(DAILY.replace("contents: read", "contents: write"), "`permissions: contents: write`")
        self.assert_refused(DAILY.replace("discussions: write", "discussions: write\n  packages: write"), "`permissions: packages: write`")

    def test_only_two_secrets(self):
        self.assert_refused(DAILY + "          X: ${{ secrets.DOCKERHUB_TOKEN }}\n", "secret DOCKERHUB_TOKEN is not allowed")


GATED = """name: Release
on:
  push:
    tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']
permissions: {}
jobs:
  verify-tag:
    runs-on: x
  binaries:
    needs: verify-tag
    runs-on: x
  rc-gate:
    needs: [verify-tag, binaries]
    environment:
      name: rc
      url: x
    runs-on: x
  approve:
    needs: [verify-tag, rc-gate]
    environment:
      name: release
      url: x
    runs-on: x
  publish:
    needs: [verify-tag, approve]
    if: ${{ !cancelled() && needs.approve.result == 'success' }}
    runs-on: x
  docker-hub-tags:
    needs: [verify-tag, publish]
    if: ${{ !cancelled() && needs.publish.result == 'success' }}
    runs-on: x
  ghcr-tags:
    needs: [verify-tag, publish]
    if: ${{ !cancelled() && needs.publish.result == 'success' }}
    runs-on: x
  homebrew:
    needs: [verify-tag, publish]
    if: ${{ !cancelled() && needs.publish.result == 'success' }}
    runs-on: x
    steps:
      - run: x
        env:
          TAP_KEY: ${{ secrets.HOMEBREW_TAP_DEPLOY_KEY }}
  package-repo:
    needs: [verify-tag, publish]
    if: ${{ !cancelled() && needs.publish.result == 'success' }}
    runs-on: x
  winget:
    needs: publish
    if: ${{ !cancelled() && needs.publish.result == 'success' }}
    runs-on: x
"""


class ReleaseGate(unittest.TestCase):
    """release.yaml is started by an rc tag, and nothing in it publishes before both gates."""

    check = DailyCheckException.check
    assert_refused = DailyCheckException.assert_refused

    def refused(self, text, fragment):
        self.assert_refused(text, fragment, name="release.yaml")

    def test_the_gated_release_is_accepted(self):
        self.assertEqual(self.check(GATED, name="release.yaml"), [])

    def test_only_an_rc_tag_starts_it(self):
        start = "  push:\n    tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']\n"
        self.refused(GATED.replace(start, "  push:\n    tags: ['v[0-9]+.[0-9]+.[0-9]+']\n"), "only be started by `push: tags:")
        self.refused(GATED.replace(start, "  workflow_dispatch:\n"), "only be started by `push: tags:")
        self.refused(GATED.replace(start, start + "  workflow_dispatch:\n"), "only be started by `push: tags:")
        self.refused(GATED.replace(start, "  push:\n    tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']\n    branches: [main]\n"), "only be started by `push: tags:")

    def test_an_rc_tag_start_elsewhere_is_refused(self):
        self.assert_refused(GATED, "must be exactly", name="other.yaml")

    def test_the_gate_must_exist_in_its_environment(self):
        self.refused(GATED.replace("    environment:\n      name: release\n      url: x\n", ""), "must have `environment:` with `name: release`")
        self.refused(GATED.replace("      name: release\n", "      name: production\n"), "must have `environment:` with `name: release`")
        no_gate = GATED.replace("  approve:\n    needs: [verify-tag, rc-gate]\n    environment:\n      name: release\n      url: x\n    runs-on: x\n", "")
        self.refused(no_gate, "no `approve` job")
        self.refused(GATED.replace("      name: rc\n", "      name: release\n"), "must have `environment:` with `name: rc`")
        no_rc = GATED.replace("  rc-gate:\n    needs: [verify-tag, binaries]\n    environment:\n      name: rc\n      url: x\n    runs-on: x\n", "")
        self.refused(no_rc, "no `rc-gate` job")

    def test_the_final_gate_waits_for_the_rc_gate(self):
        self.refused(GATED.replace("  approve:\n    needs: [verify-tag, rc-gate]", "  approve:\n    needs: [verify-tag, binaries]"),
                     "must wait for the rc gate")

    def test_every_publishing_job_states_its_own_condition(self):
        # the 2026-12-12 rehearsal: an approval that passed, a publish skipped because Docker Hub was
        self.refused(GATED.replace("    if: ${{ !cancelled() && needs.approve.result == 'success' }}\n", ""),
                     "`publish` needs its own `if:` with `!cancelled()` and `needs.approve.result == 'success'`")
        self.refused(GATED.replace("  winget:\n    needs: publish\n    if: ${{ !cancelled() && needs.publish.result == 'success' }}",
                                   "  winget:\n    needs: publish\n    if: needs.publish.result == 'success'"),
                     "`winget` needs its own `if:` with `!cancelled()`")

    def test_every_publishing_job_waits_for_the_gate(self):
        self.refused(GATED.replace("  ghcr-tags:\n    needs: [verify-tag, publish]", "  ghcr-tags:\n    needs: [verify-tag, binaries]"), "`ghcr-tags` does not wait for `approve`")
        self.refused(GATED.replace("  publish:\n    needs: [verify-tag, approve]", "  publish:\n    needs: [verify-tag, binaries]"), "`publish` does not wait for `approve`")
        self.refused(GATED.replace("  winget:\n    needs: publish\n    if: ${{ !cancelled() && needs.publish.result == 'success' }}\n    runs-on: x\n", ""), "publishing job `winget` is missing")

    def test_publishing_secrets_only_after_the_gate(self):
        early = GATED.replace("  binaries:\n    needs: verify-tag\n    runs-on: x\n",
                              "  binaries:\n    needs: verify-tag\n    runs-on: x\n    steps:\n      - run: x\n        env:\n          K: ${{ secrets.PACKAGES_DEPLOY_KEY }}\n")
        self.refused(early, "job `binaries` uses PACKAGES_DEPLOY_KEY before the gate")


PULL = """name: Pull request
on:
  pull_request:
    branches:
      - 'release/v[0-9]+.[0-9]+'
permissions:
  contents: read
jobs:
  guard:
    runs-on: x
    permissions:
      contents: read
    steps:
      - env:
          HEAD: ${{ github.head_ref }}
          AUTHOR: ${{ github.event.pull_request.user.login }}
        run: python3 .github/scripts/pr-guard.py
  check:
    needs: guard
    runs-on: x
    permissions:
      contents: read
    steps:
      - run: make check
"""


class PullRequestException(unittest.TestCase):
    """pull-request.yaml alone may run on a pull request into a release line, and may only read."""

    check = DailyCheckException.check
    assert_refused = DailyCheckException.assert_refused

    def refused(self, text, fragment):
        self.assert_refused(text, fragment, name="pull-request.yaml")

    def test_the_pull_request_checks_are_accepted(self):
        self.assertEqual(self.check(PULL, name="pull-request.yaml"), [])
        self.assertEqual(self.check(PULL.replace("  contents: read\njobs:", "  contents: read\n  actions: none\njobs:"), name="pull-request.yaml"), [])
        self.assertEqual(self.check(PULL.replace("    branches:\n      - 'release/v[0-9]+.[0-9]+'\n", "    branches: ['release/v[0-9]+.[0-9]+']\n"), name="pull-request.yaml"), [])

    def test_only_that_file(self):
        self.assert_refused(PULL, "`pull_request` is not allowed", name="pr.yaml")
        self.assert_refused(PULL, "`pull_request` is not allowed", name="check.yaml")

    def test_only_pull_requests_into_a_release_line(self):
        line = "      - 'release/v[0-9]+.[0-9]+'\n"
        wanted = "may only have `pull_request:` with `branches: ['release/v[0-9]+.[0-9]+']`"
        self.refused(PULL.replace(line, "      - main\n"), wanted)                       # no pull requests into main (#171)
        self.refused(PULL.replace(line, line + "      - main\n"), wanted)
        self.refused(PULL.replace(line, "      - 'release/**'\n"), wanted)
        self.refused(PULL.replace("    branches:\n" + line, ""), wanted)
        self.refused(PULL.replace(line, line + "    paths-ignore: ['docs/**']\n"), wanted)

    def test_every_job_waits_for_the_guard(self):
        self.refused(PULL.replace("    needs: guard\n", ""), "job `check` does not wait for `guard`")
        self.refused(PULL.replace("  guard:\n", "  names:\n").replace("needs: guard", "needs: names"), "need a job `guard`")
        through = PULL + "  later:\n    needs: check\n    runs-on: x\n    permissions:\n      contents: read\n    steps:\n      - run: x\n"
        self.assertEqual(self.check(through, name="pull-request.yaml"), [])

    def test_what_the_opener_chose_never_reaches_a_script(self):
        for expr in ("github.head_ref", "github.event.pull_request.title", "github.event.pull_request.head.ref"):
            self.refused(PULL.replace("      - run: make check\n", "      - run: echo ${{ %s }}\n" % expr), "may only be the whole value of an environment variable")
            self.refused(PULL.replace("      - run: make check\n", "      - env:\n          X: x-${{ %s }}\n        run: x\n" % expr), "whole value")

    def test_never_pull_request_target(self):
        self.refused(PULL.replace("pull_request:", "pull_request_target:"), "may only have `pull_request:`")

    def test_no_other_trigger(self):
        self.refused(PULL.replace("permissions:\n", "  push:\n    branches: [main]\npermissions:\n", 1), "may only have `pull_request:`")
        self.refused(PULL.replace("permissions:\n", "  workflow_dispatch:\npermissions:\n", 1), "may only have `pull_request:`")

    def test_permissions_required_and_read_only(self):
        self.refused(PULL.replace("permissions:\n  contents: read\njobs:", "jobs:"), "need a top-level `permissions:` block")
        self.refused(PULL.replace("permissions:\n  contents: read\njobs:", "permissions:\n  contents: write\njobs:"), "`permissions: contents: write`")
        self.refused(PULL.replace("permissions:\n  contents: read\njobs:", "permissions: write-all\njobs:"), "write-all")

    def test_no_job_may_write(self):
        self.refused(PULL.replace("    permissions:\n      contents: read\n", "    permissions:\n      pull-requests: write\n"), "`pull-requests: write` - no job")
        self.refused(PULL.replace("    permissions:\n      contents: read\n", "    permissions: write-all\n"), "`permissions: write-all` - no job")

    def test_no_secret(self):
        self.refused(PULL + "        env:\n          T: ${{ secrets.GITHUB_TOKEN }}\n", "secret GITHUB_TOKEN is not allowed")
        self.refused(PULL + "        env:\n          K: ${{ secrets.PACKAGES_DEPLOY_KEY }}\n", "secret PACKAGES_DEPLOY_KEY is not allowed")

    def test_no_environment(self):
        self.refused(PULL.replace("    runs-on: x\n", "    runs-on: x\n    environment: release\n"), "`environment:` is not allowed")

    def test_comments_about_writing_do_not_count(self):
        # the file explains what it may not do; saying so is not doing it
        commented = PULL.replace("jobs:\n", "# no `contents: write` here\n#   contents: write\n#   environment: release\njobs:\n")
        self.assertEqual(self.check(commented, name="pull-request.yaml"), [])

    def test_a_secret_is_refused_even_in_a_comment(self):
        # as for the daily check, the whole file is searched: it fails closed
        self.refused(PULL.replace("jobs:\n", "# secrets.GITHUB_TOKEN\njobs:\n"), "secret GITHUB_TOKEN is not allowed")


class RealWorkflows(unittest.TestCase):
    def test_every_workflow_in_the_repository_follows_the_rule(self):
        root = os.path.normpath(os.path.join(here, "..", "workflows"))
        names = sorted(n for n in os.listdir(root) if n.endswith((".yaml", ".yml")))
        # the Release workflow (started by an rc tag, two gates), Check and Scorecard (pushes
        # to main), the daily vulnerability check (the scheduled exception) and the checks of
        # a pull request into main (read-only)
        self.assertEqual(sorted(os.path.basename(n) for n in names),
                         ["check.yaml", "pull-request.yaml", "release.yaml", "scorecard.yaml", "vulncheck-daily.yaml"])
        for name in names:
            self.assertEqual(triggers.check_file(os.path.join(root, name)), [], name)


if __name__ == "__main__":
    unittest.main()
