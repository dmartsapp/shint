# Git, according to shint

*Git, Make, GitHub Actions and the cloud in simple words and pictures* - a free book I wrote while building shint. You build one small network tool in Go, from the first line to a published release and on to the cloud, in 247 worked examples: what to type, what happens to your files, commits, branches and `HEAD`, and other ways to do the same job. Every example has its own picture. At the back are 20 mock exams for CKA and CKS. I publish it myself, only online.

| | |
|---|---|
| **Read** | [PDF on GitHub](https://github.com/dmartsapp/shint/blob/main/docs/book/git-according-to-shint.pdf) |
| **Download** | [PDF](https://shint.dmarts.app/docs/book/git-according-to-shint.pdf), 436 pages, for screens and printing |
| **Edition** | First edition, revision 1, December 2026. Tested with Git 2.43, Go 1.27, GNU Make 4.3 and Kubernetes 1.37 on Linux |
| **Next** | The second edition, January 2027, writes out Part 2 on Kubernetes |
| **Part 1** | 1. Git · 2. Make · 3. GitHub Actions · 4. Moving history · 5. To the cloud · 6. Hack Git, then the big cheat sheet |
| **Part 2** | Kubernetes: 7. Architecture · 8. Networking · 9. CKA · 10. Cilium · 11. CKS - only a plan in this edition |
| **Part 3** | Mock exams: 10 for CKA and 10 for CKS, 300 questions, each with an answer |
| **At the back** | A quick reference and a word list |
| **Licence** | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): share and adapt it, with credit, not for sale, under the same licence |
| **File** | [`docs/book/`](https://github.com/dmartsapp/shint/tree/docs/docs/book) on shint's `docs` branch, with the rest of the documentation |
| **In the docs** | [Learn Git (free book)](https://shint.dmarts.app/docs/git-book.html) |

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
