---
title: Git, according to shint
lead: A free book I wrote while building shint. Git, Make and GitHub Actions in simple words and pictures, with 150 worked examples from a real project.
description: Git, according to shint - a free book by Farhan Sabbir Siddique that teaches Git, Make and GitHub Actions in simple words and pictures, with 150 worked examples from building shint. PDF and EPUB, under CC BY-NC-SA 4.0.
section: Guides
order: 3
nav: Learn Git (free book)
---

:::html
<div class="hero-actions">
  <a class="btn primary" href="https://github.com/dmartsapp/shint/raw/book/git-according-to-shint.pdf">Download the PDF</a>
  <a class="btn" href="https://github.com/dmartsapp/shint/raw/book/git-according-to-shint.epub">Download the EPUB</a>
  <a class="btn" href="https://github.com/dmartsapp/shint/blob/book/git-according-to-shint.pdf">Read it on GitHub</a>
</div>
:::

## What it is

Working on shint taught me how to keep a clean history, how to check my work with one command, and how to let a robot publish a release. I wrote it down as a book, for myself and for anybody who walks the same road. I publish it myself, only online, and it is free.

Each section starts with one idea, then real situations: what to type, what happens to your files, commits, branches and `HEAD`, and other ways to do the same job. Pictures come before rules.

| Chapter | What you learn |
|---|---|
| 1. Git | save work in small steps, branches, undo almost anything, work with others, releases, bisect and blame, worktrees, hooks, and rescue recipes for when something went wrong |
| 2. Make | read and write a Makefile, variables, build for many systems, one `make check` for everything, checks that run by themselves |
| 3. GitHub Actions | workflows, events, jobs that wait for each other, `env` and secrets, `gh` and `gh api`, a daily robot, and what to do when a run is red |

It ends with a quick reference of every everyday command and a word list.

## Who it is for

- You are new to Git and want to start without fear.
- You use Git every day, but rebase or a detached `HEAD` still make you nervous.
- You are tired of doing the same work by hand, and want Make and GitHub to do it for you.

You do not have to read it all: sections 1.1 to 1.10 are the start, the rest is there when you need it.

## Good to know

- **First edition, December 2026**, about 120 pages. It follows shint as it was on 18 December 2026. shint's release steps have changed a little since then; [Releasing](tech-release.md) has them as they are now.
- **Formats:** PDF for screens and printing, EPUB for e-readers.
- **Licence:** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). You may share and adapt it, with credit, not for sale, under the same licence. shint itself stays under the MIT License.
- **Mistakes, or something not clear?** Write to me at farhansabbir@dmarts.app, or open a [discussion](https://github.com/dmartsapp/shint/discussions).

The files live on the [`book` branch](https://github.com/dmartsapp/shint/tree/book) of shint's repository.
