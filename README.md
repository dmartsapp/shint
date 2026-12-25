# Git, according to shint

*Git, Make, GitHub Actions and the cloud in simple words and pictures*

A free book I wrote while building [shint](https://github.com/dmartsapp/shint). You build one small network tool in Go, from the first line to a published release and on to the cloud, in 247 worked examples: what to type, what happens to your files, commits, branches and `HEAD`, and other ways to do the same job. Every example has its own picture, with the hashes from the example. At the back are 20 mock exams for CKA and CKS. I publish it myself, only online.

| Format | | |
|---|---|---|
| PDF, 436 pages | for screens and printing | [read on GitHub](git-according-to-shint.pdf) · [download](https://github.com/dmartsapp/shint/raw/book/git-according-to-shint.pdf) |

**First edition, revision 1, December 2026.** Tested with Git 2.43, Go 1.27, GNU Make 4.3 and Kubernetes 1.37 on Linux. The program in the book is a small example that borrows shint's name and idea, not the full shint. Facts about the real shint are from 18 December 2026.

**Coming in January 2027: the second edition**, with Part 2 written out.

## New in revision 1

- Every example has its own picture now, with the hashes from the example.
- Dangerous commands, tested in a safe place: `reset --hard`, merge, rebase, force push.
- One big cheat sheet closes Part 1: every command again, and what it changes.
- Part 3: 300 mock exam questions with answers, for CKA and CKS.
- A plan for Part 2, Kubernetes: only the chapter names for now.

## What is inside

**Part 1. Git and its friends**

1. **Git** - save work in small steps, branches, undo almost anything, work with others, releases, bisect and blame, submodules, worktrees, hooks, rescue recipes
2. **Make** - Makefiles, variables, one `make check` for everything, checks that run by themselves, skipping work that is already done
3. **GitHub Actions** - workflows, events, a release that builds itself, `env` and secrets, `gh` and `gh api`, a daily robot, attestations, red runs
4. **Moving history** - split a folder, files or commits into a new repo, and bring history in from another one
5. **To the cloud** - a Docker image, Google Cloud, Kubernetes, Cloudflare, and how to go back after a bad deploy
6. **Hack Git** - the `.git` folder, branches and commits made by hand, the index, config tricks, repairing a broken repo

Then the big cheat sheet.

**Part 2. Kubernetes** - only a plan in this edition; the second edition writes it out: Architecture, Networking, CKA, Cilium and CKS.

**Part 3. Mock exams** - 10 CKA and 10 CKS exams of 15 questions each, with an answer for every question.

At the back: a quick reference and a word list. Go in order: each section uses the files and commits of the sections before it.

## Licence

© 2026 Farhan Sabbir Siddique. The book is licensed under [CC BY-NC-SA 4.0](LICENSE.md): you may share and adapt it, with credit, not for sale, under the same licence. shint itself is under the MIT License, on its `main` branch.

## Mistakes and questions

Write to me at farhansabbir@dmarts.app, or open a [discussion](https://github.com/dmartsapp/shint/discussions) in shint's repository.

This branch holds only the book: the PDF of the current edition. Earlier editions are in this branch's history.
