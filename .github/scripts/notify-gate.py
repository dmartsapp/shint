#!/usr/bin/env python3
"""Tell Slack that a release run is waiting at a gate for my approval: which release, what
approving does, and where to look. The last step of the job before each gate - release.yaml's
Gate 1 and final.yaml's Gate 2 - as a run that waits says nothing until it ends.

    python3 .github/scripts/notify-gate.py 1|2

RC, TAG, REPO, RUN_ID, SERVER_URL and GH_TOKEN from the workflow; DRAFT_URL at Gate 1;
SLACK_WEBHOOK_URL, never printed. DRY_RUN=1 prints the message. It never fails the run: what it
cannot read it leaves out, and a message that cannot be posted is a warning. Standard library only.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("notify_slack", os.path.join(os.path.dirname(os.path.abspath(__file__)), "notify-slack.py"))
notify_slack = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(notify_slack)

YELLOW = "#ECB22E"


def gh(*args):
    r = subprocess.run(["gh"] + list(args), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:200])
    return r.stdout


def key(tag):
    return tuple(int(n) for n in tag[1:].split("."))


def previous_release(repo, tag):
    """The newest release before tag, for the link to what changed - or None."""
    found = json.loads(gh("release", "list", "--repo", repo, "--limit", "100", "--exclude-drafts", "--exclude-pre-releases", "--json", "tagName"))
    older = [r["tagName"] for r in found if re.match(r"^v\d+\.\d+\.\d+$", r["tagName"]) and key(r["tagName"]) < key(tag)]
    return max(older, key=key) if older else None


def assurance(repo, rc):
    """PASS, FAIL or INCOMPLETE from the report on the pre-release."""
    name = "shint-%s-assurance.json" % rc
    with tempfile.TemporaryDirectory() as d:
        gh("release", "download", rc, "--repo", repo, "--pattern", name, "--dir", d)
        with open(os.path.join(d, name)) as f:
            return str(json.load(f)["verdict"]["result"])


def attempt(what, *args):
    try:
        return what(*args)
    except (RuntimeError, ValueError, KeyError, TypeError, OSError) as err:
        print("left out of the message: %s (%s)" % (what.__name__, str(err)[:200]))
        return None


def message(gate, env):
    rc, tag, repo, site = env["RC"], env["TAG"], env["REPO"], env.get("SERVER_URL", "https://github.com")
    links = ["<%s/%s/actions/runs/%s|approve>" % (site, repo, env["RUN_ID"])]
    if gate == "1":
        name = rc
        text = ["Approving publishes the pre-release. Nothing reaches users of the latest version.",
                "Passed: lint, govulncheck, every build, the packages and the images."]
        if env.get("DRAFT_URL"):
            links.append("<%s|draft release>" % env["DRAFT_URL"])
    else:
        name = tag
        text = ["Approving publishes *%s to everyone*, from %s's own files. Nothing is built again." % (tag, rc)]
        result = attempt(assurance, repo, rc)
        page = "%s/%s/releases/tag/%s" % (site, repo, rc)
        text.append("The assurance report of %s says *%s*." % (rc, result) if result else "The assurance report of %s could not be read: look at it first." % rc)
        links += ["<%s|pre-release>" % page, "<%s/%s/releases/download/%s/shint-%s-assurance.md|assurance report>" % (site, repo, rc, rc)]
    before = attempt(previous_release, repo, tag)
    if before:
        links.append("<%s/%s/compare/%s...%s|changes since %s>" % (site, repo, before, rc, before))
    head = "Waiting for you: Gate %s, shint %s" % (gate, name)
    body = "\n".join([":hourglass_flowing_sand: *%s*" % head] + text + [" · ".join(links), "It waits 30 days, then expires."])
    return {"text": head, "attachments": [{"color": YELLOW, "blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": body}}]}]}


def main(argv, env):
    if len(argv) != 2 or argv[1] not in ("1", "2"):
        print(__doc__)
        return 2
    payload = message(argv[1], env)
    webhook = env.get("SLACK_WEBHOOK_URL", "")
    if env.get("DRY_RUN"):
        print(json.dumps(payload, indent=2))
    elif not webhook:
        print("::notice title=Slack::no SLACK_WEBHOOK_URL secret, so nobody was told the gate waits")
    elif notify_slack.post(webhook, payload):
        print("Slack knows: " + payload["text"])
    else:
        print("::warning title=Slack::the message that the gate waits was not posted")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv, os.environ))
