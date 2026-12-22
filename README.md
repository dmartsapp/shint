# shint in the official BSD channels

The ports of shint for FreeBSD, OpenBSD and NetBSD, as sent to each project, and what was sent. These channels build shint from source with their own Go; each project reviews a port before it is in. How they fit with shint's other channels, and the steps for each release: [Distribution channels](https://github.com/dmartsapp/shint/wiki/Distribution-channels).

**Next steps** for each are at the top of its submission file: [FreeBSD](freebsd/submit-4.5.2.md#next-steps) (submitted: [bug 302374](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=302374)), [NetBSD](netbsd/submit-4.5.2.md#next-steps) (ask for pkgsrc-wip access). OpenBSD waits for OpenBSD's Go (below).

| Folder | What | State |
|---|---|---|
| `freebsd/net/shint/` | The FreeBSD port: `Makefile`, `distinfo`, `pkg-descr` | v4.5.2: tested on FreeBSD 14.4, 2026-12-22; submitted 2026-12-22 as [302374](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=302374) |
| `freebsd/net-shint-4.5.2.patch` | The same, as `git format-patch` against the ports tree (adds `net/shint` and its line in `net/Makefile`) - what the Bugzilla report attaches | |
| `freebsd/submit-4.5.2.md` | Next steps; the account request; the Bugzilla report's fields and text; updating the port for a release | |
| `netbsd/net/shint/` | The pkgsrc package: `Makefile`, `DESCR`, `PLIST`, `distinfo`, `go-modules.mk`, and the `COMMIT_MSG` pkgsrc-wip asks for | v4.5.2: tested on NetBSD 11.1, 2026-12-22; not submitted |
| `netbsd/submit-4.5.2.md` | Next steps; how to send it, as the pkgsrc guide says - pkgsrc-wip access (the mail), adding it to wip, review and import on tech-pkg; updating the package for a release | |
| OpenBSD | Not yet: OpenBSD builds ports with its own Go, and has Go 1.27.1 in 8.0 and 1.27.3 in -current (2026-12-22), older than the 1.27.5 shint's `go.mod` asks for - which stays, for the security fixes in 1.27.4 and 1.27.5. The port is written and tested once OpenBSD's `lang/go` reaches 1.27.5. | waiting for OpenBSD's Go |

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

## Testing the pkgsrc package

On NetBSD with `go127`, `git-base`, `pkglint`, `digest`, `mktools` and `cwrappers` installed from binary packages (`pkgin`), as a normal user, in a shallow clone of pkgsrc (a sparse one is not enough: its make files read the whole tree):

```sh
git clone --depth 1 https://github.com/NetBSD/pkgsrc.git && cp -R /path/to/netbsd/net/shint pkgsrc/net/
cd pkgsrc/net/shint && A="WRKOBJDIR=$HOME/wrk DISTDIR=$HOME/distfiles PACKAGES=$HOME/packages"
make $A NO_CHECKSUM=yes fetch && make $A NO_CHECKSUM=yes show-go-modules   # the GO_MODULE_FILES lines go into go-modules.mk
make $A clean makesum && make $A package && pkglint -Wall
su root -c "pkg_add $HOME/packages/All/shint-*.tgz" && shint --version
```

For FreeBSD, `make makesum` writes `distinfo` (the module and its dependencies from the Go proxy). An update: change `DISTVERSION`, run `make makesum`, and test the same way.
