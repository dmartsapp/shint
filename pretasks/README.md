# v4.7.0 pre-tasks

Material made before v4.7.0's window that its work starts from. Each item is taken into the release branch
when its issue is worked on, and this folder is gone before v4.7.0 is released.

| Folder | What | Issue |
|---|---|---|
| `147-release-flow/` | The toy repository that rehearsed v4.7.0's release flow on 2026-12-18 and 19: its workflows (`rc`, `merge`, `merge-failed`, `publish`, `probe`) and scripts (`release.sh`, `build.sh`, `test.sh`, `verify-release.sh`), as its last release branch, `release/v1.2.0`, left them. The rehearsal repository was deleted after the run; the results are on the issue. Its workflows sit in a subfolder, so GitHub never runs them here. | [#147](https://github.com/dmartsapp/shint/issues/147) |
| `147-release-flow/evidence/` | What that rehearsal left: each rc run's log, the repository's issues, pull requests, releases, rulesets and rule-suite results as GitHub's API gave them, the throw-away tools that drove it (`tools/`: the forged release for the impostor test among them), and `repo.bundle`, the toy's whole history (`git clone repo.bundle`). | [#147](https://github.com/dmartsapp/shint/issues/147) |
| `rehearsal-v4.6.0/` | The 2026-12-18 rehearsal of v4.6.0's release flow in a throw-away fork: both runs' logs (gzipped) and job lists, and the assurance report that found the rebuild needed the binary's own tag ([Release assurance](https://shint.dmarts.app/docs/tech-release.html#release-assurance)). Kept as the rehearsal rules ask. | - |

The manual page for [#157](https://github.com/dmartsapp/shint/issues/157) is already where it belongs: `man/shint.1` (mdoc, written against the v4.6.0 binary's `--help`), and `man_test.go`, which holds it to `--help` and to `mandoc -Tlint`. `shint man`, which embeds and prints it, and the packaging come with the issue.

The docs validators for [#154](https://github.com/dmartsapp/shint/issues/154) are already where they belong, in `.github/scripts/`.
