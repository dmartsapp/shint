# shint v4.6.0 - release assurance report

**Result: PASS** - every check below passed.

Made 2026-12-18 16:53:28 UTC by `make assurance VERSION=4.6.0` (shint `3dce3d84d0ab`) on darwin/arm64 with go1.27.5 darwin/arm64 and gh version 2.108.0. Anyone can make it again: see [Reproduce](#reproduce).

## Summary

| Check | Result |
|---|---|
| Release commit | [`5718f6b5620d`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/commit/5718f6b5620d9351c581bdf8184a480ddbac30e4) (v4.6.0, committed 2026-12-18 15:42:24 UTC): 18 of 18 binaries say they were built from it, unmodified |
| Checksums | 26 of 26 files match their `.sha256`, `SHA256SUMS` and the SHA-256 GitHub recorded at upload |
| Attestations | 62 of 62 verified against `shint.intoto.jsonl`: made by `release.yaml` in farhansabbir/shint-rehearsal-4.6.0, from this commit, on GitHub-hosted runners |
| Rebuilt from source | 18 of 18 binaries identical, byte for byte |
| Signed check report | valid: signed by `farhansabbir` (key `SHA256:/+ZvbWVbSsvJpxx+ULFlmo6RE7LsQZOhFzIT19a8kvg`, **not** among github.com/farhansabbir's SSH signing keys) at 2026-12-18 15:45:53 UTC; all 9 stages passed; black-box battery: 713 cases: 713 passed, 0 known issues, 0 skipped, 0 failed; its log kept |
| SBOMs | 36 of 36 are the SBOMs their attestations carry |
| Vulnerabilities | at release: No vulnerabilities found; now (2026-12-18, `shint.linux.amd64`): nothing called |
| Exceptions | 0 checks failed, 0 not checked; 55 suppressions in the code, listed below |

## Artifacts

| File | SHA-256 | Checksum | Attestations | Rebuilt |
|---|---|---|---|---|
| `shint.darwin.arm64` | `aa110dc15199a456c049463aa13f7bfd26777ff2506759d55b96a3829dfa84de` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.darwin.amd64` | `d5b3bf7032dee28d800af30a2d05525dfbd844de1ef7f40fde78d4557eebcfe7` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.linux.amd64` | `f0575d5999fc858de9f07ced3b2bdb6f6a1d8f2aec9237b84a0d09f07c6f5bc1` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.linux.arm64` | `a092dac0b5274e80e57e756107fc02438ee8f3adccd6ff9456c7282fc19160eb` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.linux.arm` | `f5a4299952c6f10ebc1de4b3e00d55dccd76c6b1fb64f0a758b9b43638de1c3d` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.linux.ppc64le` | `995b3156fb64635ae43681395f88ac433b2f00ef6ba616fe096a392f25bcb501` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.windows.amd64.exe` | `0f61a7ea9027999cde149da55f0f60095c9e8384f5b58c716f73eb1eec4db600` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.windows.arm64.exe` | `3ab480acc5ce0bb78cbc3672307fc7570c755447c22fdb79154e67e39a4fbeb8` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.freebsd.amd64` | `29adf2af101b74f567967577b4fc60261267d12cf5734589c76f5b6982295b13` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.freebsd.arm64` | `3fc6f73207c3376a87213ea0e790bc3a49800246ad3174233ee807bee447e824` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.openbsd.amd64` | `f783a06331deb7898e85483ad5af4bcf87389528f4080e357a7e6790556b40c5` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.openbsd.arm64` | `b9e5edf9b58991d8eed0c7eb1e86b56e87f13913ed4323c331caafb7ed83f059` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.netbsd.amd64` | `e8158654b9f6c19dd6f708aca169cb4f087ee4051c6096f54d0127e2f458cfa2` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.netbsd.arm64` | `2d5daa01d77623deed0523b6202699b232423da5bd6c6561330891adb914535b` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.solaris.amd64` | `64235f61129af02a2f7f67d57a27e5ea524cc730729223103fb0794a3d4e2008` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.illumos.amd64` | `91e3e6cf780b56267348b08986edabe8a0e3be7289c284f97f1ab1d049219970` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.aix.ppc64` | `12a30eabe618ac8327dd612264838504f3c08005fe7d5d009c719a3a6a2523da` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint.android.arm64` | `126ad2b29bee263ad9d454e087b7d8c9a33aeb1cf240813e51ebfe24271bdf99` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |
| `shint_4.6.0_amd64.deb` | `2e9925ff4d4f656666f3ee2082def02a5dc03ecebed82b5fac7d719af557d5d4` | ok | provenance ok | - |
| `shint_4.6.0_arm64.deb` | `713baf5a4b2903a9f6224bcfe8f5f63d18234fa2ee548bd6d44585b57933c3d8` | ok | provenance ok | - |
| `shint_4.6.0_armhf.deb` | `3c31d73d9bd6111b6c813fd25c6203f24b280e7fa1fe10ad611b2c63dcb8eeac` | ok | provenance ok | - |
| `shint_4.6.0_ppc64el.deb` | `e8049d37eb3e8fcda68d5b07e9e7b417629d8cff70568a99cab204846d34a4db` | ok | provenance ok | - |
| `shint-4.6.0-1.x86_64.rpm` | `83b5d99bd4c815438f7709f7ed471226e54c860bf2a9f21eddfae6fbcf6a1f54` | ok | provenance ok | - |
| `shint-4.6.0-1.aarch64.rpm` | `dcb0e941b6f4c0aa5f3c34849d92f0c294300eff27f0d4385135dbd5003cf96b` | ok | provenance ok | - |
| `shint-4.6.0-1.armv7hl.rpm` | `99faf92afac891330ae683dec2d81adbd7c7986b7412ddedaedf03e6adcf5d3b` | ok | provenance ok | - |
| `shint-4.6.0-1.ppc64le.rpm` | `a2d662015b511c817de717fd975359af684a4ef074a2f95df9973c12cdd62fe5` | ok | provenance ok | - |
| `SHA256SUMS` | `2938db39bbea150302a229fbea66fa1c71e4c876e9da1dde47ea8f322803be54` | ok | - | - |
| `shint.intoto.jsonl` | `1253cf3a16e9c8981d0ec0b47ba479c87d3872f06e10fa47040e60fc3fe6248c` | ok | - | - |
| `shint.sboms.zip` | `87ef8fdd8b36974dd13f31e19934bf9aa8b813c8c2dfbcd503c692973acd711a` | ok | - | - |
| `shint.reports.zip` | `ae02a8f26d24a84bd610abd5aefbd37e778240c0d19365d03f8a9dcb6a35543f` | ok | - | - |

## Signed check report

`make attest` ran `make check` on the maintainer's machine (darwin/arm64), signed a report of it with an SSH key and attached it to the commit (`refs/notes/checks`). Checked against `.github/allowed_signers` on main: signed by farhansabbir on darwin/arm64 at 2026-12-18T15:45:53Z, tree 7d342be49c28, with its log.

| Stage | Passed | Detail |
|---|---|---|
| gofmt | yes |  |
| go vet | yes |  |
| go test -race | yes | 22 packages ok |
| golangci-lint | yes |  |
| hadolint | yes |  |
| govulncheck | yes | No vulnerabilities found |
| documentation | yes |  |
| workflows | yes |  |
| black-box battery | yes | 713 cases: 713 passed, 0 known issues, 0 skipped, 0 failed |

Tools: actionlint `v1.7.12`; go `go version go1.27.5 darwin/arm64`; golangci-lint `golangci-lint has version 2.15.0 built with go1.27.3 from (unknown, modified: ?, mod sum: "h1:w94zf8`; govulncheck `Go: go1.27.5`; python `python 3.9.6`.

The log in `shint.reports.zip` (`logs/make-check.log.gz`) is the one the signed report was made from.

## SBOMs

Each binary's SBOMs, compared with the SBOM its attestation carries:

| SBOM | SHA-256 | Attested |
|---|---|---|
| `shint-v4.6.0-sboms/binaries/shint.darwin.arm64.cdx.json` | `7502e40dba56b4c8c59267c926c914ecbf2186191aaad02582422083bd57557f` | yes |
| `shint-v4.6.0-sboms/binaries/shint.darwin.arm64.spdx.json` | `16fbe6541c881c9c72dfcd0bd665d9f6da09b76fef7e7f3c9544677f4d3fc7c6` | yes |
| `shint-v4.6.0-sboms/binaries/shint.darwin.amd64.cdx.json` | `4706b14b73fa9204941b5643848bac57eb963f4be5ee90eb2784475fd0c1d52a` | yes |
| `shint-v4.6.0-sboms/binaries/shint.darwin.amd64.spdx.json` | `049613bc0a043c4749026b94186b8fbb49dc666b397302baa2ea92e5ceb6221f` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.amd64.cdx.json` | `ce1f65bb5ae2fc5d79cfa0c87fe72b355af47701a70b2822bf55dbb1c94b95fe` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.amd64.spdx.json` | `a03b703ee3ce4a00df7f4c8a9d34c169245001ac91e36d4918c1288429707dcb` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.arm64.cdx.json` | `be86d4129cca8ac8c22d517d56e8185cd2cf247ee069ceff8fb68209fae001c6` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.arm64.spdx.json` | `fa1271834ab857ac583a36781d9f64421f68147fb6afa17e42968093ad74ecda` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.arm.cdx.json` | `2ac0a3f80e628d36c4d2d9a138ca6d17bb6b182e502211d5f457c072ea31ac2c` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.arm.spdx.json` | `738fd5221970efbfb4c0ceecda6fdde95ef36d2a02132fb2b0e7c8544614d105` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.ppc64le.cdx.json` | `91a13f40a95a1d12659852d329b3052baaa639194b34086c0c73b0a33faa0b00` | yes |
| `shint-v4.6.0-sboms/binaries/shint.linux.ppc64le.spdx.json` | `8fb3a7a09617ce9aed2901879f5eb8fcf78314cd320d62ed4190ba577a680e3e` | yes |
| `shint-v4.6.0-sboms/binaries/shint.windows.amd64.exe.cdx.json` | `0a88e66befec8ab5d8322a98503b0fb060b5d491fce25cbef8f1ca8167eba2ab` | yes |
| `shint-v4.6.0-sboms/binaries/shint.windows.amd64.exe.spdx.json` | `cd831fc32b45a2b373a86db20432424bbc1e64df17ab19d5897177ce2239cea6` | yes |
| `shint-v4.6.0-sboms/binaries/shint.windows.arm64.exe.cdx.json` | `62a65c29e284cdd0f71923b8b9f12e8130fd2e28497d2cb0d23b7557b0e3dad8` | yes |
| `shint-v4.6.0-sboms/binaries/shint.windows.arm64.exe.spdx.json` | `ee9475615c6f54d782e91d285b1c5e184ad75fd6c40eb6a837782bb2f78b856c` | yes |
| `shint-v4.6.0-sboms/binaries/shint.freebsd.amd64.cdx.json` | `7fc5fee7095e124bb1f5281ef135e2ec129910807ec3b28f665a3658177d0cbe` | yes |
| `shint-v4.6.0-sboms/binaries/shint.freebsd.amd64.spdx.json` | `7656ac68bacf4c618bb6953ea9cb1a59214f06d1429b2d692f3c9dc6021f7ad5` | yes |
| `shint-v4.6.0-sboms/binaries/shint.freebsd.arm64.cdx.json` | `bfc9e66fb859804679161daf2069bf0a45b1249be03f29981af270b2fda62803` | yes |
| `shint-v4.6.0-sboms/binaries/shint.freebsd.arm64.spdx.json` | `14568fb76df92d44e4cbd4cee877ed1fef3920d2e130b698a54eaddf5cfa95d3` | yes |
| `shint-v4.6.0-sboms/binaries/shint.openbsd.amd64.cdx.json` | `20ecd58fb8908687466abb5c5c5650e919236bf39fc27f7b25657d76070adad9` | yes |
| `shint-v4.6.0-sboms/binaries/shint.openbsd.amd64.spdx.json` | `d61bb40c0da5ce533c085cefba61b18fc81595e537822923897aecc3099ea5ab` | yes |
| `shint-v4.6.0-sboms/binaries/shint.openbsd.arm64.cdx.json` | `330b2bda8668c43bbf15bbd3f87b8918084a3d19be7de3c28059c9d36304e637` | yes |
| `shint-v4.6.0-sboms/binaries/shint.openbsd.arm64.spdx.json` | `74b0cd3abaa13c8f64da0b2a49120ca2aeb6a80ffb5a24d15f5de7cf9e451441` | yes |
| `shint-v4.6.0-sboms/binaries/shint.netbsd.amd64.cdx.json` | `292ca38ad771b6be5c9d2505c5f7b0dbf010d57348c2bf237f3c95bd555921a2` | yes |
| `shint-v4.6.0-sboms/binaries/shint.netbsd.amd64.spdx.json` | `d765d04908bab66e585f7409904e8bf12083cacb586a78d7f4c8652add35d773` | yes |
| `shint-v4.6.0-sboms/binaries/shint.netbsd.arm64.cdx.json` | `2637813e599c90e1ab393d640003e08c19ecbde6bff3fcbc4a79333fbe116dcf` | yes |
| `shint-v4.6.0-sboms/binaries/shint.netbsd.arm64.spdx.json` | `6ff2f78f16676c9a788ec892d85bfde1837be5ba00a7dcb066063685edfe12b7` | yes |
| `shint-v4.6.0-sboms/binaries/shint.solaris.amd64.cdx.json` | `054238e9c118d54b5873fd128e44ac0192d6da44e17323cca60d62385fd0b032` | yes |
| `shint-v4.6.0-sboms/binaries/shint.solaris.amd64.spdx.json` | `e78f8a32055067039bc76cfd40699a3123ec5d19ece1e1ac5826574fc74021b7` | yes |
| `shint-v4.6.0-sboms/binaries/shint.illumos.amd64.cdx.json` | `326861cf60cf1bcfb23504f439e4a07b722f958d7c319e3c7038e122472c4b90` | yes |
| `shint-v4.6.0-sboms/binaries/shint.illumos.amd64.spdx.json` | `4625bdd44fb72f1f4166fb40284c7605dbc574236f46b2e2e6f6bd63aaffe547` | yes |
| `shint-v4.6.0-sboms/binaries/shint.aix.ppc64.cdx.json` | `68a7c8179a2f769dabd20515995d6696eedd5206568f2063e3b2429fd6aac615` | yes |
| `shint-v4.6.0-sboms/binaries/shint.aix.ppc64.spdx.json` | `c53fd84d9c5514b89b344e3ae5a1b9cfe409e6a2b6c102ac9af72234423ef878` | yes |
| `shint-v4.6.0-sboms/binaries/shint.android.arm64.cdx.json` | `2536e8af6280f7642777975776a46273f038360dbd25711ce462ca94cc414e1e` | yes |
| `shint-v4.6.0-sboms/binaries/shint.android.arm64.spdx.json` | `ba0418427125a36d8761b4f78a479718a6796650f1e048a95c3bf9329c112eca` | yes |

The container images' SBOMs are in `shint.sboms.zip` too; their attestations are in the registries and not checked here:

- `shint-v4.6.0-sboms/images/image.ghcr.linux.amd64.cdx.json` `1f6dd6ba4ac93645bf39dbd838dec4b6622063ea69e8ac33fb238ab8076f2662`
- `shint-v4.6.0-sboms/images/image.ghcr.linux.amd64.spdx.json` `fdee003455139093a4e0346ea630aba80eed3ffb471dd343d4b5b9fcfef1ba88`
- `shint-v4.6.0-sboms/images/image.ghcr.linux.arm64.cdx.json` `1553779f5cd6c8d97f0c723890ee563d1d39d7bb5501c864e4e07d0c9baa7703`
- `shint-v4.6.0-sboms/images/image.ghcr.linux.arm64.spdx.json` `f53c9a3227c5e9354f8658f9335660f851c7c6b49e55b78eb426d993094c67f5`

## Vulnerabilities

- **At release:** the govulncheck report that gated the release says: No vulnerabilities found.
- **In the signed check report:** govulncheck: No vulnerabilities found.
- **Now** (2026-12-18, govulncheck@v1.11.0, `-mode=binary` on `shint.linux.amd64`): no vulnerable function called.

## Exceptions

### Checks that did not pass

None.

### Suppressions in the code

Where a linter's finding was looked at and left, with the reason written next to it. By gosec rule: G115 x30, G103 x11, G304 x9, G402 x2, G404 x2, G112 x1, G602 x1; 1 in tests.

| Where | Suppression |
|---|---|
| [`lib/descriptors_unix.go:16`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/descriptors_unix.go#L16) | `//nolint:unconvert,gosec // Rlimit.Cur is an int64 on some platforms; G115: never negative (RLIM_INFINITY is the largest)` |
| [`lib/lib.go:286`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/lib.go#L286) | `//nolint:gosec // G115: max is a positive count` |
| [`lib/output.go:775`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/output.go#L775) | `//nolint:gosec // G602: len(kv) is even, checked above` |
| [`lib/output_test.go:114`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/output_test.go#L114) | `//nolint:staticcheck // SA5012: deliberately odd arity, this test exercises the panic on it` |
| [`lib/clock/clock_windows.go:26`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/clock/clock_windows.go#L26) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/clock/clock_windows.go:39`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/clock/clock_windows.go#L39) | `//nolint:gosec // G103: a pointer to a local, for the call to fill c*1e9 would overflow after about 15 minutes of a 10 MHz counter.` |
| [`lib/handlers/disk/data.go:36`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/data.go#L36) | `//nolint:gosec // G115: less than len(p), so an int` |
| [`lib/handlers/disk/data.go:43`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/data.go#L43) | `//nolint:gosec // G115: an offset in the file, not negative` |
| [`lib/handlers/disk/data.go:53`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/data.go#L53) | `//nolint:gosec // G103: only the address, to align the buffer` |
| [`lib/handlers/disk/fstype_linux.go:24`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/fstype_linux.go#L24) | `//nolint:gosec // G115: f_type is a 32-bit magic number, signed on some systems` |
| [`lib/handlers/disk/fstype_linux.go:46`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/fstype_linux.go#L46) | `//nolint:gosec // G304: /proc/self/mountinfo` |
| [`lib/handlers/disk/fstype_solaris.go:17`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/fstype_solaris.go#L17) | `//nolint:gosec // G115: a C char, read back as a byte` |
| [`lib/handlers/disk/fstype_windows.go:21`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/fstype_windows.go#L21) | `//nolint:gosec // G115: MAX_PATH+1` |
| [`lib/handlers/disk/fstype_windows.go:26`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/fstype_windows.go#L26) | `//nolint:gosec // G115: MAX_PATH+1` |
| [`lib/handlers/disk/measure.go:264`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/measure.go#L264) | `//nolint:gosec // G404, G115: where the next I/O goes, not a secret` |
| [`lib/handlers/disk/small.go:80`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/small.go#L80) | `//nolint:gosec // G304: a file of the run's own, in the target the user named` |
| [`lib/handlers/disk/small.go:88`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/small.go#L88) | `//nolint:gosec // G304: a file of the run's own, in the target the user named` |
| [`lib/handlers/disk/small.go:98`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/small.go#L98) | `//nolint:gosec // G404, G115: which file is next, not a secret` |
| [`lib/handlers/disk/small.go:173`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/small.go#L173) | `//nolint:gosec // G115: counters, not negative` |
| [`lib/handlers/disk/space_statfs.go:13`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/space_statfs.go#L13) | `//nolint:gosec // G115: block counts and sizes, signed on some systems, far below 2^63` |
| [`lib/handlers/disk/sys_darwin.go:36`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_darwin.go#L36) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/handlers/disk/sys_darwin.go:39`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_darwin.go#L39) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/handlers/disk/sys_freebsd.go:20`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_freebsd.go#L20) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/handlers/disk/sys_openbsd.go:70`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_openbsd.go#L70) | `//nolint:gosec // G115: checked above to fit` |
| [`lib/handlers/disk/sys_openbsd.go:77`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_openbsd.go#L77) | `//nolint:gosec // G103: the label's buffer, for the kernel to fill` |
| [`lib/handlers/disk/sys_unix.go:26`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_unix.go#L26) | `//nolint:gosec // G304: the target the user named` |
| [`lib/handlers/disk/sys_unix.go:37`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_unix.go#L37) | `//nolint:gosec // G304: the target the user named` |
| [`lib/handlers/disk/sys_windows.go:57`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_windows.go#L57) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/handlers/disk/sys_windows.go:67`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/sys_windows.go#L67) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/handlers/disk/target.go:96`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/target.go#L96) | `//nolint:gosec // G115: bytes of a filesystem, far below 2^63` |
| [`lib/handlers/disk/target.go:99`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/disk/target.go#L99) | `//nolint:gosec // G115: bytes of a filesystem, far below 2^63` |
| [`lib/handlers/dns/dns.go:292`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/dns/dns.go#L292) | `//nolint:gosec // G304: the system's hosts file` |
| [`lib/handlers/listen/httplisten.go:285`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/listen/httplisten.go#L285) | `//nolint:gosec // G112: --timeout (5 s unless the user says 0, none) sets ReadTimeout below, which bounds the headers too` |
| [`lib/handlers/ntp/ntp.go:39`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ntp/ntp.go#L39) | `//nolint:gosec // G115: NTP seconds wrap in 2036, on purpose (see fromNTP)` |
| [`lib/handlers/ntp/ntp.go:40`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ntp/ntp.go#L40) | `//nolint:gosec // G115: 0 to 999999999` |
| [`lib/handlers/speed/speed.go:266`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/speed/speed.go#L266) | `//nolint:gosec // G115: a port, checked 1 to 65535 by the command` |
| [`lib/handlers/ss/ss_windows.go:72`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ss_windows.go#L72) | `//nolint:gosec // G103: the buffer, for the call to fill` |
| [`lib/handlers/ss/ss_windows.go:74`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ss_windows.go#L74) | `//nolint:gosec // G103: a pointer to a local, for the call to fill` |
| [`lib/handlers/ss/ssbsd.go:280`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssbsd.go#L280) | `//nolint:gosec // G115: f_type, a C short; 2 is DTYPE_SOCKET` |
| [`lib/handlers/ss/ssbsd.go:284`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssbsd.go#L284) | `//nolint:gosec // G115: C ints, read back as ones` |
| [`lib/handlers/ss/ssbsd.go:370`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssbsd.go#L370) | `//nolint:gosec // G115: C ints, read back as ones` |
| [`lib/handlers/ss/ssbsd.go:385`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssbsd.go#L385) | `//nolint:gosec // G115: C ints, read back as ones` |
| [`lib/handlers/ss/ssbsd.go:459`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssbsd.go#L459) | `//nolint:gosec // G115: C ints, read back as ones` |
| [`lib/handlers/ss/ssbsd.go:545`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssbsd.go#L545) | `//nolint:gosec // G115: the low 16 bits, as the comment says` |
| [`lib/handlers/ss/ssproc.go:69`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssproc.go#L69) | `//nolint:gosec // G304: under /proc` |
| [`lib/handlers/ss/ssproc.go:329`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/ssproc.go#L329) | `//nolint:gosec // G304: under /proc` |
| [`lib/handlers/ss/sswin.go:47`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/sswin.go#L47) | `//nolint:gosec // G115: not negative: len(b) is at least 4` |
| [`lib/handlers/ss/sswin.go:51`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/ss/sswin.go#L51) | `//nolint:gosec // G115: n rows fit in len(b), checked above` |
| [`lib/handlers/telnet/telnet.go:127`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/telnet/telnet.go#L127) | `//nolint:gosec // G115: a port, checked 1 to 65535 by the command` |
| [`lib/handlers/tlscheck/tlscheck.go:80`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/tlscheck/tlscheck.go#L80) | `#nosec G402 -- verification is done by verifyChain, against the name asked for: skipping it here is what lets an untrusted or expired certificate be shown.` |
| [`lib/handlers/udp/udp.go:59`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/udp/udp.go#L59) | `//nolint:gosec // G115: an ASCII hex digit, checked above` |
| [`lib/handlers/udp/udp.go:165`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/udp/udp.go#L165) | `//nolint:gosec // G115: a port, checked 1 to 65535 by the command` |
| [`lib/handlers/wol/wol.go:100`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/handlers/wol/wol.go#L100) | `//nolint:gosec // G115: a port, checked 1 to 65535 by the command` |
| [`lib/tlsconf/tls.go:21`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/tlsconf/tls.go#L21) | `//nolint:gosec // G402: --insecure, asked for by name, as curl's -k` |
| [`lib/tlsconf/tls.go:49`](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/lib/tlsconf/tls.go#L49) | `//nolint:gosec // G304: the file --cacert names` |

### Not covered by this report

- The Linux packages (`.deb`, `.rpm`) are checked by checksum and attestation, not rebuilt.
- The container images (Docker Hub, GHCR) are not checked here: `gh attestation verify oci://<image> --repo farhansabbir/shint-rehearsal-4.6.0` checks them.
- What shint does not do, or does differently on some systems: [LIMITATIONS.md](https://github.com/farhansabbir/shint-rehearsal-4.6.0/blob/5718f6b5620d9351c581bdf8184a480ddbac30e4/LIMITATIONS.md) at this commit; the [Known issues](https://github.com/farhansabbir/shint-rehearsal-4.6.0/wiki/Known-issues) page.

## Reproduce

All of it (needs git, go, gh signed in, ssh-keygen and govulncheck):

```sh
git clone https://github.com/farhansabbir/shint-rehearsal-4.6.0 && cd shint
make assurance VERSION=4.6.0
```

One binary by hand (`shasum -a 256` on macOS):

```sh
curl -fsSLO https://github.com/farhansabbir/shint-rehearsal-4.6.0/releases/download/v4.6.0/shint.linux.amd64
curl -fsSLO https://github.com/farhansabbir/shint-rehearsal-4.6.0/releases/download/v4.6.0/shint.linux.amd64.sha256 && sha256sum -c shint.linux.amd64.sha256
gh attestation verify shint.linux.amd64 --repo farhansabbir/shint-rehearsal-4.6.0 --signer-workflow farhansabbir/shint-rehearsal-4.6.0/.github/workflows/release.yaml --source-digest 5718f6b5620d9351c581bdf8184a480ddbac30e4 --deny-self-hosted-runners
git clone --no-tags https://github.com/farhansabbir/shint-rehearsal-4.6.0 src && cd src && git checkout 5718f6b5620d9351c581bdf8184a480ddbac30e4 && git tag v4.6.0-rc.6
CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=linux GOTOOLCHAIN=go1.27.5 GOFLAGS= GOENV=off go build -buildvcs=true -trimpath -ldflags='-s -w -X main.Version=v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:30+0000' -o ../rebuilt.shint.linux.amd64 .
cd .. && sha256sum shint.linux.amd64 rebuilt.shint.linux.amd64    # both f0575d5999fc858de9f07ced3b2bdb6f6a1d8f2aec9237b84a0d09f07c6f5bc1
```

The clone has no tags but `v4.6.0-rc.6`: Go (1.24 and later) writes the module version from the tags it finds, and the release's build saw only that one - the release was built as its release candidate, and its files are that candidate's. A clone with every tag would write another.

Every binary is built the same way; what differs is its environment and the version string it carries (the build time is part of it, so it is read from the released binary):

| Binary | Environment | Version string |
|---|---|---|
| `shint.darwin.arm64` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=darwin GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:15+0000` |
| `shint.darwin.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=darwin GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:15+0000` |
| `shint.linux.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=linux GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:30+0000` |
| `shint.linux.arm64` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=linux GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:18+0000` |
| `shint.linux.arm` | `CGO_ENABLED=0 GOARCH=arm GOARM=6 GOOS=linux GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:09+0000` |
| `shint.linux.ppc64le` | `CGO_ENABLED=0 GOARCH=ppc64le GOOS=linux GOPPC64=power8 GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:12+0000` |
| `shint.windows.amd64.exe` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=windows GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:20+0000` |
| `shint.windows.arm64.exe` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=windows GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:12+0000` |
| `shint.freebsd.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=freebsd GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:19+0000` |
| `shint.freebsd.arm64` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=freebsd GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:19+0000` |
| `shint.openbsd.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=openbsd GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:31+0000` |
| `shint.openbsd.arm64` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=openbsd GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:11+0000` |
| `shint.netbsd.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=netbsd GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:09+0000` |
| `shint.netbsd.arm64` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=netbsd GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:22+0000` |
| `shint.solaris.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=solaris GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:29+0000` |
| `shint.illumos.amd64` | `CGO_ENABLED=0 GOAMD64=v1 GOARCH=amd64 GOOS=illumos GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:24+0000` |
| `shint.aix.ppc64` | `CGO_ENABLED=0 GOARCH=ppc64 GOOS=aix GOPPC64=power8 GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:15+0000` |
| `shint.android.arm64` | `CGO_ENABLED=0 GOARCH=arm64 GOARM64=v8.0 GOOS=android GOTOOLCHAIN=go1.27.5` | `v4.6.0/5718f6b5620d9351c581bdf8184a480ddbac30e4/2026-12-18T16:29:12+0000` |

