# Git, according to shint

*Git, Make and GitHub Actions in simple words and pictures* - a free book I wrote while building shint. 150 worked examples from this project: what to type, what happens to your files, commits, branches and `HEAD`, and other ways to do the same job. I publish it myself, only online.

| | |
|---|---|
| **Read** | [PDF on GitHub](https://github.com/dmartsapp/shint/blob/book/git-according-to-shint.pdf) |
| **Download** | [PDF](https://github.com/dmartsapp/shint/raw/book/git-according-to-shint.pdf) for screens and printing, [EPUB](https://github.com/dmartsapp/shint/raw/book/git-according-to-shint.epub) for e-readers |
| **Edition** | First edition, December 2026: shint as it was on 18 December 2026 (commit b40b692) |
| **Licence** | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): share and adapt it, with credit, not for sale, under the same licence |
| **Files** | the [`book` branch](https://github.com/dmartsapp/shint/tree/book) of shint's repository |
| **In the docs** | [Learn Git (free book)](https://shint.dmarts.app/docs/git-book.html) |

## What changed in shint since this edition

The Git, Make and Actions ideas do not change; some of shint's own details did. Where the book and shint differ, shint's [release documentation](https://shint.dmarts.app/docs/tech-release.html) is right.

| In the book | In shint now |
|---|---|
| 3.2: three workflow files | Five: `check.yaml`, `release.yaml` and `vulncheck-daily.yaml`, plus `pull-request.yaml` and `scorecard.yaml` |
| 3.2.1, 3.2.3: a `vX.Y.Z` tag starts `release.yaml`; an rc tag does not; a pull request may not start a workflow | From v4.6.0 an rc tag (`v4.6.0-rc.1`) starts `release.yaml`, and `vX.Y.Z` is pushed by the release itself. `pull-request.yaml` runs the checks on a pull request to `main` |
| 3.9: `make release` pushes `main`, then the tag | `make release` pushes the rc tag; the run builds everything, waits at two approval gates (the pre-release, then the release), publishes, and then `main` moves to the release commit |

## Errata

None reported yet. Found a mistake, or something not clear? Write to me at farhansabbir@dmarts.app, or start a [discussion](https://github.com/dmartsapp/shint/discussions).
