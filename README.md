# shint in the official BSD channels

The ports of shint for FreeBSD, OpenBSD and NetBSD, as sent to each project, and what was sent. These channels build shint from source with their own Go; each project reviews a port before it is in. How they fit with shint's other channels, and the steps for each release: [Distribution channels](https://github.com/dmartsapp/shint/wiki/Distribution-channels).

| Folder | What | State |
|---|---|---|
| `freebsd/net/shint/` | The FreeBSD port: `Makefile`, `distinfo`, `pkg-descr` | v4.5.2: tested on FreeBSD 14.4, 2026-12-22; not submitted |
| `freebsd/net-shint-4.5.2.patch` | The same, as `git format-patch` against the ports tree (adds `net/shint` and its line in `net/Makefile`) - what the Bugzilla report attaches | |
| `freebsd/submit-4.5.2.md` | The Bugzilla report's text | |

## Testing a FreeBSD port

On FreeBSD with `go127`, `git` and `portlint` installed, as a normal user, in a sparse clone of the ports tree:

```sh
git clone --depth 1 --filter=blob:none --sparse https://git.freebsd.org/ports.git ports
cd ports && git sparse-checkout set Mk Templates Keywords Tools lang/go lang/go127 net
cp -R /path/to/freebsd/net/shint net/ && git add net/shint
export PORTSDIR=$PWD DISTDIR=$HOME/distfiles WRKDIRPREFIX=$HOME/wrk PACKAGES=$HOME/packages DEVELOPER=yes
cd net/shint && make makesum && make stage stage-qa check-plist package && portlint -AC
sudo pkg add ~/packages/All/shint-*.pkg && shint --version
```

`make makesum` writes `distinfo` (the module and its dependencies from the Go proxy). An update: change `DISTVERSION`, run `make makesum`, and test the same way.
