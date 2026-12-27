# shint v4.6.1 - work in progress

Summary: `web` counts the bytes it sent correctly again, and the release names its Docker Hub images itself
Includes:

> The working page for the next release of the 4.6 line, `release/v4.6`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's roadmap (`ROADMAP.md`) will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.6.1.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.6.1](https://github.com/dmartsapp/shint/milestone/18) - no due date |
| Built on | the `v4.6.0` tag - `release/v4.6` is the 4.6 line ([#171](https://github.com/dmartsapp/shint/issues/171)) |
| Everything since v4.6.0 | [v4.6.0...release/v4.6](https://github.com/dmartsapp/shint/compare/v4.6.0...release/v4.6) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language
- [ ] every platform test run for this release has its results file committed in `test/platforms/results/` (`.root.txt` for a run as root), and `readme-generate.py` has written `LIMITATIONS.md` and the Limitations page from them
- [ ] a full rehearsal of this release, in a throwaway repository, went through without a stop
- [x] #159's and #162's fixes are on `release/v4.7` too
- [ ] the release pipeline is unchanged since v4.6.0, or changed only as [the freeze](https://shint.dmarts.app/docs/tech-release.html#the-release-pipeline-is-frozen) allows - a fix, a change GitHub forced, an update of a pinned action or tool, or an exception with its issue, listed here (`git diff --stat v4.6.0 -- .github Makefile Dockerfile` shows what changed)

## Targets

| Target | Issue | State |
|---|---|---|
| The first release of a release line: `release/v4.6` releases v4.6.1 with #171's flow (pipeline: an exception to the freeze) | [#171](https://github.com/dmartsapp/shint/issues/171) | Built; a rehearsal of the whole release comes before it |

## Bugs

| Issue | State |
|---|---|
| [#159](https://github.com/dmartsapp/shint/issues/159) `web`: take go-net web v0.3.2 - `BytesSent` could read 0 for a request that was sent | Built, in review: [#173](https://github.com/dmartsapp/shint/pull/173) (4.7: [#175](https://github.com/dmartsapp/shint/pull/175)) |
| [#162](https://github.com/dmartsapp/shint/issues/162) Docker Hub tags job gets an empty image name: GitHub drops a job output that contains a secret - priority HIGH | Built, in review: [#174](https://github.com/dmartsapp/shint/pull/174) (4.7: [#176](https://github.com/dmartsapp/shint/pull/176)) - `gate-outputs` first runs in v4.6.1's own release |

## Other changes
