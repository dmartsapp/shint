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
- [x] a full rehearsal of this release, in a throwaway repository, went through without a stop (2026-12-31, [what it showed](#the-rehearsal))
- [x] #159's and #162's fixes are on `release/v4.7` too
- [ ] the release pipeline is unchanged since v4.6.0, or changed only as [the freeze](https://shint.dmarts.app/docs/tech-release.html#the-release-pipeline-is-frozen) allows - a fix, a change GitHub forced, an update of a pinned action or tool, or an exception with its issue, listed here (`git diff --stat v4.6.0 -- .github Makefile Dockerfile` shows what changed)

## Targets

| Target | Issue | State |
|---|---|---|
| The first release of a release line: `release/v4.6` releases v4.6.1 with #171's flow (pipeline: an exception to the freeze) | [#171](https://github.com/dmartsapp/shint/issues/171) | Built and [rehearsed](#the-rehearsal) |

## Bugs

| Issue | State |
|---|---|
| [#159](https://github.com/dmartsapp/shint/issues/159) `web`: take go-net web v0.3.2 - `BytesSent` could read 0 for a request that was sent | Merged: [#173](https://github.com/dmartsapp/shint/pull/173) (4.7: [#175](https://github.com/dmartsapp/shint/pull/175)) |
| [#162](https://github.com/dmartsapp/shint/issues/162) Docker Hub tags job gets an empty image name: GitHub drops a job output that contains a secret - priority HIGH | Merged: [#174](https://github.com/dmartsapp/shint/pull/174) (4.7: [#176](https://github.com/dmartsapp/shint/pull/176)) - `gate-outputs` first runs in v4.6.1's own release |

## The rehearsal

On 2026-12-31, in a public throwaway copy of the repository, deleted afterwards. The release scripts were the ones on this line with the two fixes below.

| Step | Result |
|---|---|
| `v4.6.1-rc.1`, **rejected** at Gate 1 | Nothing was published, and `make release` said how to go on |
| `make release` again | Took rc.1 as not released, kept its profile and made `v4.6.1-rc.2` |
| rc.2, approved at Gate 1 | A pre-release with its assurance report: PASS (26 checksums, 62 attestations, 18 of 18 binaries rebuilt identical) |
| "Release v4.6.1?" answered **n** | No tag was pushed |
| `make release` again, answered **y**, Gate 2 approved | rc.2's own files published as v4.6.1, the Latest release, in 8 minutes: 58 files, the image tags on the tested image, the announcement, and assurance PASS again |
| After it | `main` took the line's code and kept its own documentation, README and `check.yaml`'s removal; the pull request into `docs` was opened and its checks passed |

It found two faults, both fixed on this line and on `release/v4.7`:

- pushing `main` from a second worktree ran the hook's checks inside the repository itself, and could push their test commits and tags;
- after a rejected rc, the pull request with the fix was refused: the guard found no open version.

It could not show what needs the real secrets: Docker Hub, Homebrew, winget, the package repository and the Slack message. Each of those jobs can be re-run on its own.

To know on the day:

- `main`'s README has no row marked `<!-- line v4.6 -->`, so the final run changes nothing there and says so in a warning;
- the next patch is not opened by the release: `make release START=4.6.2` does it;
- winget needs the `winget-pkgs` fork synced just before the release.

## Other changes
