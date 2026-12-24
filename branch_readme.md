# shint v4.7.0 - work in progress

Summary:
Includes:

> The working page for `release/v4.7.0`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's roadmap (`ROADMAP.md`) will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.7.0.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.7.0](https://github.com/dmartsapp/shint/milestone/14) - due 2027-03-31 |
| Built on | `main`, after the v4.6.0 tag |
| Everything that differs from main | [main...release/v4.7.0](https://github.com/dmartsapp/shint/compare/main...release/v4.7.0) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language
- [ ] every platform test run for this release has its results file committed in `test/platforms/results/` (`.root.txt` for a run as root), and `make readme` has written `LIMITATIONS.md` and the Limitations page from them
- [ ] the release pipeline is unchanged since v4.6.0, or changed only as [the freeze](https://shint.dmarts.app/docs/tech-release.html#the-release-pipeline-is-frozen) allows - a fix, a change GitHub forced, an update of a pinned action or tool, or an exception with its issue, listed here (`git diff --stat v4.6.0 -- .github Makefile Dockerfile` shows what changed)

## Targets

| Target | Issue | State |
|---|---|---|
| Show only what works (#151) - relevance: every command declares the shared flags it uses, and its help and completion list only those; a command is offered only where it runs, as this user; `disk` also names a flag given anyway (`ignored=`, `params_ignored`) | [#151](https://github.com/dmartsapp/shint/issues/151) | In progress - help for every command, platform and privilege (each module decides; `ping` by trying its socket) and `disk`'s notice done; the notice for the other commands to follow |

## Bugs

| Issue | State |
|---|---|

## Other changes
