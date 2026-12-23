---
title: Git, according to shint
lead: A free book I wrote while building shint. Git, Make, GitHub Actions and the cloud in simple words and pictures, with 235 worked examples.
description: Git, according to shint - a free book by Farhan Sabbir Siddique that teaches Git, Make, GitHub Actions and the way to the cloud in simple words and pictures, with 235 worked examples. PDF, under CC BY-NC-SA 4.0.
section: Guides
order: 3
nav: Learn Git (free book)
---

:::html
<div class="hero-actions">
  <a class="btn primary" href="https://github.com/dmartsapp/shint/raw/book/git-according-to-shint.pdf">Download the PDF</a>
  <a class="btn" href="https://github.com/dmartsapp/shint/blob/book/git-according-to-shint.pdf">Read it on GitHub</a>
</div>
:::

## What it is

Working on shint taught me how to keep a clean history, how to check my work with one command, and how to let a robot publish a release. I wrote it down as a book, for myself and for anybody who walks the same road. I publish it myself, only online, and it is free.

You build one small network tool in Go, from the first line to a published release and on to the cloud. Each section starts with one idea, then real situations: what to type, what happens to your files, commits, branches and `HEAD`, and other ways to do the same job. Pictures come before rules.

| Chapter | What you learn |
|---|---|
| 1. Git | save work in small steps, branches, undo almost anything, work with others, releases, bisect and blame, submodules, worktrees, hooks, and rescue recipes for when something went wrong |
| 2. Make | read and write a Makefile, variables, one `make check` for everything, checks that run by themselves, skipping work that is already done |
| 3. GitHub Actions | workflows, events, a release that builds itself, `env` and secrets, `gh` and `gh api`, a daily robot, attestations, and what to do when a run is red |
| 4. Moving history | turn a folder, some files or some commits into a new repo, and bring history in from another repo |
| 5. To the cloud | a Docker image, Google Cloud, Kubernetes and Cloudflare, and how to go back after a bad deploy |
| 6. Hack Git | the `.git` folder, branches and commits made by hand, the index, config tricks, and repairing a broken repo |

It ends with a quick reference of every everyday command and a word list.

## Who it is for

- You are new to Git and want to start without fear.
- You use Git every day, but rebase or a detached `HEAD` still make you nervous.
- You are tired of doing the same work by hand, and want Make and GitHub to do it for you.

Go in order: each section uses the files and commits of the sections before it.

## Good to know

- **First edition, December 2026**, 234 pages. Tested with Git 2.43, Go 1.27 and GNU Make 4.3 on Linux.
- **Not the full shint.** The program in the book is a small example that borrows shint's name and idea, so you need nothing from outside the book. Facts about the real shint are from 18 December 2026; [Releasing](tech-release.md) has shint's own release steps as they are now.
- **Format:** PDF, for screens and printing.
- **Licence:** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). You may share and adapt it, with credit, not for sale, under the same licence. shint itself stays under the MIT License.
- **Mistakes, or something not clear?** Write to me at farhansabbir@dmarts.app, or open a [discussion](https://github.com/dmartsapp/shint/discussions).

The file lives on the [`book` branch](https://github.com/dmartsapp/shint/tree/book) of shint's repository.
