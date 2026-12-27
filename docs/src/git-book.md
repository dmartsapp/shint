---
title: Git, according to shint
lead: A free book I wrote while building shint. Git, Make, GitHub Actions and the cloud in simple words and pictures, with 247 worked examples and 20 mock exams for CKA and CKS.
description: Git, according to shint - a free book by Farhan Sabbir Siddique that teaches Git, Make, GitHub Actions and the way to the cloud in simple words and pictures, with 247 worked examples and 20 mock exams for CKA and CKS. PDF, under CC BY-NC-SA 4.0.
section: Guides
order: 3
nav: Learn Git (free book)
---

:::html
<div class="hero-actions">
  <a class="btn primary" href="https://shint.dmarts.app/docs/book/git-according-to-shint.pdf">Download the PDF</a>
  <a class="btn" href="https://github.com/dmartsapp/shint/blob/main/docs/book/git-according-to-shint.pdf">Read it on GitHub</a>
</div>
:::

## What it is

Working on shint taught me how to keep a clean history, how to check my work with one command, and how to let a robot publish a release. I wrote it down as a book, for myself and for anybody who walks the same road. I publish it myself, only online, and it is free.

You build one small network tool in Go, from the first line to a published release and on to the cloud. Each section starts with one idea, then real situations: what to type, what happens to your files, commits, branches and `HEAD`, and other ways to do the same job. Every example has its own picture, with the hashes from the example. Pictures come before rules.

**Part 1. Git and its friends**

| Chapter | What you learn |
|---|---|
| 1. Git | save work in small steps, branches, undo almost anything, work with others, releases, bisect and blame, submodules, worktrees, hooks, and rescue recipes for when something went wrong |
| 2. Make | read and write a Makefile, variables, one `make check` for everything, checks that run by themselves, skipping work that is already done |
| 3. GitHub Actions | workflows, events, a release that builds itself, `env` and secrets, `gh` and `gh api`, a daily robot, attestations, and what to do when a run is red |
| 4. Moving history | turn a folder, some files or some commits into a new repo, and bring history in from another repo |
| 5. To the cloud | a Docker image, Google Cloud, Kubernetes and Cloudflare, and how to go back after a bad deploy |
| 6. Hack Git | the `.git` folder, branches and commits made by hand, the index, config tricks, and repairing a broken repo |

Part 1 closes with a big cheat sheet: every command again, and what it changes in the folder, the staging area, the commits and the remote.

**Part 2. Kubernetes** is only a plan in this edition: Architecture, Networking, CKA, Cilium and CKS. The second edition writes it out.

**Part 3. Mock exams** has 10 CKA and 10 CKS exams, 15 questions each and 300 in all, weighted like the real exams, with an answer for every question.

It ends with a quick reference of every everyday command and a word list.

## Who it is for

- You are new to Git and want to start without fear.
- You use Git every day, but rebase or a detached `HEAD` still make you nervous.
- You are tired of doing the same work by hand, and want Make and GitHub to do it for you.
- You prepare for the CKA or the CKS exam and want to practise.

Go in order: each section uses the files and commits of the sections before it.

## Good to know

- **First edition, revision 1, December 2026**, 436 pages. Tested with Git 2.43, Go 1.27, GNU Make 4.3 and Kubernetes 1.37 on Linux.
- **New in revision 1:** a picture for every example, the dangerous commands (`reset --hard`, merge, rebase, force push) tested in a safe place, the big cheat sheet, and the mock exams of Part 3.
- **Coming in January 2027: the second edition**, with Part 2 on Kubernetes written out.
- **Not the full shint.** The program in the book is a small example that borrows shint's name and idea, so you need nothing from outside the book. Facts about the real shint are from 18 December 2026; [Releasing](tech-release.md) has shint's own release steps as they are now.
- **Format:** PDF, for screens and printing.
- **Licence:** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). You may share and adapt it, with credit, not for sale, under the same licence. shint itself stays under the MIT License.
- **Mistakes, or something not clear?** Write to me at farhansabbir@dmarts.app, or open a [discussion](https://github.com/dmartsapp/shint/discussions).

The file is part of this site, kept with its licence in [`docs/book/`](https://github.com/dmartsapp/shint/tree/docs/docs/book) on shint's `docs` branch, where all of shint's documentation lives.

## New in revision 1

- Every example has its own picture now, with the hashes from the example.
- Dangerous commands, tested in a safe place: `reset --hard`, merge, rebase, force push.
- One big cheat sheet closes Part 1: every command again, and what it changes in the folder, the staging area, the commits and the remote.
- Part 3: 300 mock exam questions with answers, for CKA and CKS.
- A plan for Part 2, Kubernetes: only the chapter names for now.

## Coming in the second edition (January 2027)

Part 2, Kubernetes, told the same way as Part 1: how a cluster is built with one node, many nodes and many masters; how its parts talk to each other; the CKA exam; Cilium; and the CKS exam.

## The book and the real shint

The program in the book is a small example that borrows shint's name and idea, not the full shint. Facts about the real shint are from 18 December 2026. For shint's own release steps as they are now, see its [release documentation](https://shint.dmarts.app/docs/tech-release.html).

## Errata

None reported yet. Found a mistake, or something not clear? Write to me at farhansabbir@dmarts.app, or start a [discussion](https://github.com/dmartsapp/shint/discussions).
