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

    def test_reusable_workflow_only(self):
        self.assertEqual(problems("on:\n  workflow_call:\n"), [])

    def test_push_to_main_ignoring_dot_github(self):
        block = "on:\n  push:\n    branches:\n      - main\n    paths-ignore:\n      - '**.md'\n      - 'CNAME'\n"
        self.assertEqual(problems(block), [])

    def test_flow_lists_and_comments(self):
        block = "on:  # what starts it\n  push:\n    branches: [main]\n    paths-ignore: ['**.md', 'CNAME']  # workflows only\n"
        self.assertEqual(problems(block), [])


class Refused(unittest.TestCase):
    def assert_refused(self, block, fragment):
        found = problems(block)
        self.assertTrue(any(fragment in f for f in found), "%r not in %r" % (fragment, found))

    def test_a_tag_starts_only_the_release(self):
        # release.yaml and final.yaml have rules of their own (below); any other file: no tag
        self.assert_refused(RELEASE, "a tag starts only the release")
        self.assert_refused("on:\n  push:\n    tags:\n      - 'v*.*.*'\n", "a tag starts only the release")
        self.assert_refused("on:\n  push:\n    tags:\n      - 'dev-v*'\n", "a tag starts only the release")

    def test_pull_request(self):
        self.assert_refused("on:\n  pull_request:\n    branches: [main]\n", "`pull_request` is not allowed")

    def test_schedule_and_manual_runs(self):
        self.assert_refused("on:\n  schedule:\n    - cron: '0 0 * * 0'\n", "`schedule` is not allowed")
        self.assert_refused("on:\n  workflow_dispatch:\n", "`workflow_dispatch` is not allowed")

    def test_release_branches(self):
        self.assert_refused("on:\n  push:\n    branches:\n      - 'release/**'\n      - main\n    paths-ignore: ['**.md', 'CNAME']\n", "must be exactly [main]")

    def test_main_without_ignoring_dot_github(self):
        self.assert_refused("on:\n  push:\n    branches: [main]\n", "paths-ignore")

    def test_main_ignoring_something_else(self):
        self.assert_refused("on:\n  push:\n    branches: [main]\n    paths-ignore: ['docs/**']\n", "paths-ignore")

    def test_bare_push_runs_everywhere(self):
        self.assert_refused("on:\n  push:\n", "bare `push:`")

    def test_tags_mixed_with_branches_too(self):
        self.assert_refused(RELEASE + "    branches: [main]\n", "a tag starts only the release")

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


RC_RUN = """name: Release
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
  announce:
    needs: [verify-tag, binaries, rc-gate]
    runs-on: x
"""

FINAL_RUN = """name: Final release
on:
  push:
    tags: ['v[0-9]+.[0-9]+.[0-9]+']
permissions: {}
jobs:
  verify-tag:
    runs-on: x
  approve:
    needs: [verify-tag]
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
    if: ${{ !cancelled() && needs.publish.result == 'success' && needs.verify-tag.outputs.newest == 'true' }}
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
  readme-row:
    needs: [verify-tag, publish]
    if: ${{ !cancelled() && needs.publish.result == 'success' }}
    runs-on: x
"""


class ReleaseRuns(unittest.TestCase):
    """release.yaml builds and gates, and publishes nothing; final.yaml publishes, after its gate."""

    check = DailyCheckException.check
    assert_refused = DailyCheckException.assert_refused

    def rc_refused(self, text, fragment):
        self.assert_refused(text, fragment, name="release.yaml")

    def refused(self, text, fragment):
        self.assert_refused(text, fragment, name="final.yaml")

    def test_both_runs_are_accepted(self):
        self.assertEqual(self.check(RC_RUN, name="release.yaml"), [])
        self.assertEqual(self.check(FINAL_RUN, name="final.yaml"), [])

    def test_each_is_started_by_its_own_tag(self):
        rc, final = "  push:\n    tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']\n", "  push:\n    tags: ['v[0-9]+.[0-9]+.[0-9]+']\n"
        self.rc_refused(RC_RUN.replace(rc, final), "only be started by `push: tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']`")
        self.rc_refused(RC_RUN.replace(rc, "  workflow_dispatch:\n"), "only be started by")
        self.rc_refused(RC_RUN.replace(rc, rc + "  workflow_dispatch:\n"), "only be started by")
        self.rc_refused(RC_RUN.replace(rc, rc + "    branches: [main]\n"), "only be started by")
        self.refused(FINAL_RUN.replace(final, rc), "only be started by `push: tags: ['v[0-9]+.[0-9]+.[0-9]+']`")
        self.refused(FINAL_RUN.replace(final, final + "  workflow_dispatch:\n"), "only be started by")

    def test_a_release_tag_start_elsewhere_is_refused(self):
        self.assert_refused(RC_RUN, "a tag starts only the release", name="other.yaml")
        self.assert_refused(FINAL_RUN, "a tag starts only the release", name="other.yaml")

    def test_the_gates_in_their_environments(self):
        self.rc_refused(RC_RUN.replace("      name: rc\n", "      name: release\n"), "must have `environment:` with `name: rc`")
        self.rc_refused(RC_RUN.replace("  rc-gate:\n", "  gate:\n"), "no `rc-gate` job")
        self.refused(FINAL_RUN.replace("    environment:\n      name: release\n      url: x\n", ""), "must have `environment:` with `name: release`")
        self.refused(FINAL_RUN.replace("      name: release\n", "      name: production\n"), "must have `environment:` with `name: release`")
        self.refused(FINAL_RUN.replace("  approve:\n", "  ok:\n"), "no `approve` job")

    def test_the_rc_run_publishes_nothing(self):
        for job in ("publish", "homebrew", "readme-row", "approve"):
            self.rc_refused(RC_RUN + "  %s:\n    needs: rc-gate\n    runs-on: x\n" % job, "the rc run has a job `%s`" % job)
        self.rc_refused(RC_RUN + "    steps:\n      - env:\n          K: ${{ secrets.WINGET_TOKEN }}\n        run: x\n",
                        "job `announce` uses WINGET_TOKEN: no job of the rc run may")

    def test_every_publishing_job_states_its_own_condition(self):
        # the 2026-12-12 rehearsal: an approval that passed, a publish skipped because Docker Hub was
        self.refused(FINAL_RUN.replace("    if: ${{ !cancelled() && needs.approve.result == 'success' }}\n", ""),
                     "`publish` needs its own `if:` with `!cancelled()` and `needs.approve.result == 'success'`")
        self.refused(FINAL_RUN.replace("  winget:\n    needs: publish\n    if: ${{ !cancelled() && needs.publish.result == 'success' }}",
                                       "  winget:\n    needs: publish\n    if: needs.publish.result == 'success'"),
                     "`winget` needs its own `if:` with `!cancelled()`")

    def test_every_publishing_job_waits_for_the_gate(self):
        self.refused(FINAL_RUN.replace("  ghcr-tags:\n    needs: [verify-tag, publish]", "  ghcr-tags:\n    needs: [verify-tag]"), "`ghcr-tags` does not wait for `approve`")
        self.refused(FINAL_RUN.replace("  publish:\n    needs: [verify-tag, approve]", "  publish:\n    needs: [verify-tag]"), "`publish` does not wait for `approve`")
        self.refused(FINAL_RUN.replace("  readme-row:\n    needs: [verify-tag, publish]\n    if: ${{ !cancelled() && needs.publish.result == 'success' }}\n    runs-on: x\n", ""), "publishing job `readme-row` is missing")

    def test_publishing_secrets_only_after_the_gate(self):
        early = FINAL_RUN.replace("  verify-tag:\n    runs-on: x\n",
                                  "  verify-tag:\n    runs-on: x\n    steps:\n      - run: x\n        env:\n          K: ${{ secrets.PACKAGES_DEPLOY_KEY }}\n")
        self.refused(early, "job `verify-tag` uses PACKAGES_DEPLOY_KEY before the gate")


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
  approve:
    needs: [guard, check]
    runs-on: x
    environment:
      name: pull-request
    permissions:
      contents: read
    steps:
      - run: echo approved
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
        through = PULL.replace("    needs: [guard, check]\n", "    needs: [guard, later]\n") + \
            "  later:\n    needs: check\n    runs-on: x\n    permissions:\n      contents: read\n    steps:\n      - run: x\n"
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

    def test_no_environment_but_my_approval(self):
        self.refused(PULL.replace("    runs-on: x\n", "    runs-on: x\n    environment: release\n", 1), "`environment:` is not allowed")
        self.refused(PULL.replace("      name: pull-request\n", "      name: release\n"), "must have `environment:` with `name: pull-request`")

    def test_my_approval_comes_last(self):
        self.refused(PULL.replace("  approve:\n", "  ok:\n"), "need a last job `approve` in the environment `pull-request`")
        self.refused(PULL.replace("    needs: [guard, check]\n", "    needs: [guard]\n"), "`approve` does not wait for `check`")

    def test_comments_about_writing_do_not_count(self):
        # the file explains what it may not do; saying so is not doing it
        commented = PULL.replace("jobs:\n", "# no `contents: write` here\n#   contents: write\n#   environment: release\njobs:\n", 1)
        self.assertEqual(self.check(commented, name="pull-request.yaml"), [])

    def test_a_secret_is_refused_even_in_a_comment(self):
        # as for the daily check, the whole file is searched: it fails closed
        self.refused(PULL.replace("jobs:\n", "# secrets.GITHUB_TOKEN\njobs:\n"), "secret GITHUB_TOKEN is not allowed")


class RealWorkflows(unittest.TestCase):
    def test_every_workflow_in_the_repository_follows_the_rule(self):
        root = os.path.normpath(os.path.join(here, "..", "workflows"))
        names = sorted(n for n in os.listdir(root) if n.endswith((".yaml", ".yml")))
        # the rc run (an rc tag, Gate 1) and the final run (a release tag, Gate 2), Scorecard
        # (pushes to main), the daily vulnerability check (the scheduled exception) and the
        # checks of a pull request into a release line (read-only). No Check: a push to main
        # runs nothing (#171)
        self.assertEqual(sorted(os.path.basename(n) for n in names),
                         ["final.yaml", "pull-request.yaml", "release.yaml", "scorecard.yaml", "vulncheck-daily.yaml"])
        for name in names:
            self.assertEqual(triggers.check_file(os.path.join(root, name)), [], name)


if __name__ == "__main__":
    unittest.main()
