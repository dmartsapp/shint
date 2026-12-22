# awesome-go PR for shint

Open it after v4.6.0 is published. It adds one line to awesome-go's README, in Software Packages > DevOps Tools, between `sgh-cli` and `sigma`:

    - [shint](https://github.com/dmartsapp/shint) - Cross-platform CLI for everyday network and disk checks: ports, ping, HTTP, TLS, DNS, NTP, throughput and disk I/O.

Paste as-is (forks awesome-go to your account, clones it next to shint, opens the PR):

```sh
cd ~/Documents/programming/go
gh repo fork avelino/awesome-go --clone --default-branch-only
cd awesome-go
git switch -c add-shint
python3 ../shint-launch/awesome-go/add-entry.py README.md
git diff
git -c user.email=1799444+farhansabbir@users.noreply.github.com commit -am "Add shint to DevOps Tools"
git push -u origin add-shint
gh pr create --repo avelino/awesome-go --head farhansabbir:add-shint --title "Add shint to DevOps Tools" --body-file ../shint-launch/awesome-go/pr-body.md
```

`add-entry.py` stops if shint is already listed. The CI on the PR checks the links, the order and the format; a coverage-link warning (no Codecov or Coveralls) does not block it.

Afterwards: their review can take weeks. Answer review comments within a few days; their rule for listed projects is that issues and PRs get an answer within about 2 weeks.
