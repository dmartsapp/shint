BINARY=shint
COMMIT=$(shell git rev-list -1 HEAD)
VERSION=$(or $(shell git tag --contains $(COMMIT) 2>/dev/null | head -n1),dev)
VERSIONSTR="$(VERSION)-$(shell git show --no-patch --format="%cd" --date='format:%d%m%Y%H%M%S' $(COMMIT))"
LDFLAGS=-ldflags "-X main.Version=$(VERSIONSTR) -s -w"
BUILDFLAGS=-buildvcs=true -trimpath $(LDFLAGS)
MAKEFLAGS += --silent

.PHONY: all all-platforms clean run \
	linux darwin windows freebsd openbsd netbsd solaris android aix illumos \
	linux-amd64 linux-arm64 linux-arm linux-ppc64le darwin-amd64 darwin-arm64 windows-amd64 windows-arm64 \
	freebsd-amd64 freebsd-arm64 openbsd-amd64 openbsd-arm64 netbsd-amd64 netbsd-arm64 \
	solaris-amd64 android-arm64 aix-ppc64 illumos-amd64 no-dirty

run:
	CGO_ENABLED=0 go build -trimpath -ldflags "-X main.Version=$(VERSIONSTR)" -o $(BINARY) .
	go run -ldflags "-X main.Version=$(VERSIONSTR)" .

# Common desktop triad for quick local builds.
all: linux darwin windows

# Every platform the CI release workflow builds.
all-platforms: all freebsd openbsd netbsd solaris android aix illumos

windows: windows-amd64 windows-arm64

# arm (32-bit, GOARM=6) covers the older boards a 64-bit-only build leaves out - Raspberry
# Pi 1/Zero and a lot of embedded/IoT Linux are still 32-bit userlands; GOARM=6 keeps it
# running on ARMv6 hardware too, forward-compatible with ARMv7. ppc64le is IBM Power Linux.
linux: linux-amd64 linux-arm64 linux-arm linux-ppc64le

darwin: darwin-amd64 darwin-arm64

freebsd: freebsd-amd64 freebsd-arm64

openbsd: openbsd-amd64 openbsd-arm64

netbsd: netbsd-amd64 netbsd-arm64

# Go only supports solaris/amd64.
solaris: solaris-amd64

# android/amd64 needs cgo (external linking) for its libc syscall shims,
# which would defeat the point of a small static CGO_ENABLED=0 binary.
# android/arm64 covers real devices (and Termux) and builds fine without it.
android: android-arm64

# Go only supports aix/ppc64 (IBM POWER); there is no aix/amd64 or aix/arm64 port.
aix: aix-ppc64

# illumos (OmniOS, SmartOS, ...) is its own GOOS, distinct from solaris - and, like solaris,
# Go only supports it on amd64.
illumos: illumos-amd64

windows-arm64:
	CGO_ENABLED=0 GOOS=windows GOARCH=arm64 go build -o bin/$(BINARY).windows.arm64.exe $(BUILDFLAGS) .

windows-amd64:
	CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -o bin/$(BINARY).windows.amd64.exe $(BUILDFLAGS) .

linux-arm64:
	CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o bin/$(BINARY).linux-arm64 $(BUILDFLAGS) .

linux-amd64:
	CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -o bin/$(BINARY).linux-amd64 $(BUILDFLAGS) .

linux-arm:
	CGO_ENABLED=0 GOOS=linux GOARCH=arm GOARM=6 go build -o bin/$(BINARY).linux-arm $(BUILDFLAGS) .

linux-ppc64le:
	CGO_ENABLED=0 GOOS=linux GOARCH=ppc64le go build -o bin/$(BINARY).linux-ppc64le $(BUILDFLAGS) .

darwin-arm64:
	CGO_ENABLED=0 GOOS=darwin GOARCH=arm64 go build -o bin/$(BINARY).darwin-arm64 $(BUILDFLAGS) .

darwin-amd64:
	CGO_ENABLED=0 GOOS=darwin GOARCH=amd64 go build -o bin/$(BINARY).darwin-amd64 $(BUILDFLAGS) .

freebsd-amd64:
	CGO_ENABLED=0 GOOS=freebsd GOARCH=amd64 go build -o bin/$(BINARY).freebsd-amd64 $(BUILDFLAGS) .

freebsd-arm64:
	CGO_ENABLED=0 GOOS=freebsd GOARCH=arm64 go build -o bin/$(BINARY).freebsd-arm64 $(BUILDFLAGS) .

openbsd-amd64:
	CGO_ENABLED=0 GOOS=openbsd GOARCH=amd64 go build -o bin/$(BINARY).openbsd-amd64 $(BUILDFLAGS) .

openbsd-arm64:
	CGO_ENABLED=0 GOOS=openbsd GOARCH=arm64 go build -o bin/$(BINARY).openbsd-arm64 $(BUILDFLAGS) .

netbsd-amd64:
	CGO_ENABLED=0 GOOS=netbsd GOARCH=amd64 go build -o bin/$(BINARY).netbsd-amd64 $(BUILDFLAGS) .

netbsd-arm64:
	CGO_ENABLED=0 GOOS=netbsd GOARCH=arm64 go build -o bin/$(BINARY).netbsd-arm64 $(BUILDFLAGS) .

solaris-amd64:
	CGO_ENABLED=0 GOOS=solaris GOARCH=amd64 go build -o bin/$(BINARY).solaris-amd64 $(BUILDFLAGS) .

android-arm64:
	CGO_ENABLED=0 GOOS=android GOARCH=arm64 go build -o bin/$(BINARY).android-arm64 $(BUILDFLAGS) .

aix-ppc64:
	CGO_ENABLED=0 GOOS=aix GOARCH=ppc64 go build -o bin/$(BINARY).aix-ppc64 $(BUILDFLAGS) .

illumos-amd64:
	CGO_ENABLED=0 GOOS=illumos GOARCH=amd64 go build -o bin/$(BINARY).illumos-amd64 $(BUILDFLAGS) .

clean:
	rm -f bin/*

no-dirty:
	git diff --exit-code

# ---------------------------------------------------------------------------
# Checks. The Makefile is the one place to build and test from: nothing in CI
# or the release checklist should run these commands any other way.
#
#   make check       everything that needs no network - run before every push
#   make test-live   the smoke test against real hosts (internet + ICMP)
#   make test-full   check + test-live - run before a release
#
# The tools are run from PATH; override a path with e.g.
#   make check GOLANGCI_LINT=/path/to/golangci-lint
# ---------------------------------------------------------------------------
GOLANGCI_LINT ?= golangci-lint
GOVULNCHECK ?= govulncheck
ACTIONLINT ?= actionlint
HADOLINT ?= hadolint
# Keep in step with the golangci-lint version pinned in .github/workflows/*.yaml.
GOLANGCI_LINT_VERSION = 2.15.0
# The versions CI installs (check.yaml, vulncheck-daily.yaml); make tools only names them.
GOVULNCHECK_VERSION = 1.11.0
ACTIONLINT_VERSION = 1.7.12

.PHONY: help check check-quick attest hooks fuzz test-full test-live tools tools-quick fmt-check vet vet-host test test-go test-quick test-battery lint vuln docs-check workflows release-start release release-check assurance readme-reconcile readme coverage profile profile-compare profile-history profile-machines profile-ab profile-import platform-tests platform-summary vulncheck-daily

help:
	echo "make check       fmt, vet, race tests, black-box battery, lint, vulncheck, docs and workflow checks (no network)"
	echo "make attest      make check, then sign a report of it and attach it to the commit as a git note, so CI on main runs a short subset instead of everything"
	echo "make hooks       install the pre-push hook, which runs make attest when you push main or a release tag without a signed report"
	echo "make check-quick the short subset CI runs when that status exists: fmt, vet, quick tests, CLI battery groups, vulncheck, docs"
	echo "make test-live   smoke test against real hosts (needs the internet and ICMP)"
	echo "make test-full   check + test-live"
	echo "make platform-tests     write test/platforms/<os>-<arch>.sh|.ps1 from the templates, and a blank results file for any platform without one"
	echo "make platform-summary   every platform's results: release, passed/failed/skipped, when (VERIFY=1 checks each binary against its release's SHA-256)"
	echo "make vulncheck-daily  the daily vulnerability check here: main, release branches, the latest release binary and a newer rc's, go-net's report - prints the report, changes nothing on GitHub"
	echo "make release-start VERSION=X.Y.Z   start release/vX.Y.Z from main: its changelog heading and its working page releases/vX.Y.Z.md"
	echo "make release VERSION=X.Y.Z   release day, from any branch (it switches to release/vX.Y.Z; on it, VERSION may be left out): stamp, check, commit, then (after one yes) push the rc tag, follow the run through both gates, push main, verify (DRY_RUN=1 rehearses)"
	echo "make release-check   on a release branch, after the release commit: is it ready for its rc tag - on top of main, stamped, profiled, the tag free?"
	echo "make assurance VERSION=X.Y.Z   check a published release yourself, read-only: checksums, attestations, every binary rebuilt and compared, the signed check report, SBOMs, govulncheck - and write shint-vX.Y.Z-assurance.md and .json (OUT=dir; ASSURANCE_ARGS=\"--only shint.linux.amd64\")"
	echo "make profile     runtime stats and profiles of this tree's build, and the machine they ran on, in .profiling/ (TAG=vX.Y.Z for a release's; PROFILE_ARGS=--quick for the scenarios only)"
	echo "make profile-compare A=v4.2.3 B=v4.3.0   two builds side by side, on the same machine (MACHINE=<id> to pick one)"
	echo "make profile-history   every scenario across this machine's builds, with a trend (METRIC=wall|cpu|rss, LAST=N, MACHINE=<id>)"
	echo "make profile-machines  every machine that has profiling runs, and what it is"
	echo "make profile-ab A=v4.2.3 B=HEAD   two builds head to head, now, interleaved on this machine - the fairest comparison (ONLY=startup,web to pick scenarios)"
	echo "make profile-import RUN=<dir> TAG=vX.Y.Z   file a run made on another platform (profile.py --binary) under the release, for the Performance page"
	echo "make readme             the generated parts of LIMITATIONS.md, ROADMAP.md and the Limitations page: platform results, open bugs, planned rows (#134)"
	echo "make coverage           measure the Go tests' coverage: the Test coverage page and the README's coverage badge"
	echo "make readme-reconcile   after a release: a branch readme/main-<tag> with main's README and ROADMAP.md brought up to date (TAG=vX.Y.Z, PUSH=1 to push and open the pull request)"
	echo "make test        the Go tests (race detector), then the black-box battery in test/battery"
	echo "make test-go     just the Go tests, with the race detector"
	echo "make test-battery  just the black-box battery (BATTERY_ARGS=\"--group F\" to pick, --list to see the cases)"
	echo "make fuzz        every fuzz test on generated input, FUZZTIME each (default 30s; make check runs them over their seeds only)"
	echo "make <platform>  build for one platform (linux-amd64, darwin-arm64, ...); all-platforms builds every one"

# The stages run side by side (.github/scripts/parallel.py), their output printed whole and in
# this order, as if one after another - the signed report reads it (make attest). The battery
# then runs on its own: its timing cases want the machine to themselves. PARALLEL_JOBS=1 runs
# everything one at a time, the way make check ran until v4.6.0.
check: tools
	python3 .github/scripts/parallel.py -- "$(MAKE) -s fmt-check" "$(MAKE) -s vet" "$(MAKE) -s test-go" "$(MAKE) -s lint" "$(MAKE) -s dockerfile-lint" "$(MAKE) -s vuln" "$(MAKE) -s docs-check" "$(MAKE) -s workflows"
	$(MAKE) -s test-battery
	echo "==> all checks passed"

test-full: check test-live
	echo "==> full test run passed"

# Run the whole of make check on this machine, sign a report of it with your SSH key and attach
# it to the commit as a git note (refs/notes/checks), which it pushes. The Check workflow, on a
# push to main, verifies the signature (against .github/allowed_signers), that the report is for
# the tree pushed, complete and recent - and only then runs check-quick instead of check. Run it
# on a clean tree at the commit that will be merged: a fast-forward merge keeps commit ids, so
# the note on the branch tip is the note on main's tip. See .github/scripts/check-report.py.
attest:
	bash .github/scripts/attest.sh

# The pre-push hook: pushing main or a release tag with no valid signed report runs make attest
# first. A convenience on this machine; the gate is CI, which runs everything without a report.
hooks:
	git config core.hooksPath .githooks
	echo "pre-push hook installed (git config core.hooksPath .githooks). Skip it once with SHINT_SKIP_ATTEST=1."

# What CI runs when the whole suite has already passed here (a valid local check receipt):
# what is cheap, what can differ on Linux, and what goes stale - a vulnerability database
# gets new entries every day, so govulncheck always runs fresh. Left to the receipt: the
# race detector, the lib/handlers tests, the full battery, golangci-lint (also run again by
# the release's own Lint workflow and gate), the other operating systems' vet and the
# workflow tests. About a minute, against three and a half for make check.
QUICK_BATTERY_ARGS = --group A --group B --group C --group D
check-quick: tools-quick fmt-check vet-host test-quick dockerfile-lint vuln docs-check
	$(MAKE) --no-print-directory test-battery BATTERY_ARGS="$(QUICK_BATTERY_ARGS)"
	echo "==> quick checks passed"

tools-quick:
	missing=0; \
	command -v $(GOVULNCHECK) >/dev/null 2>&1 || { echo "missing govulncheck: go install golang.org/x/vuln/cmd/govulncheck@v$(GOVULNCHECK_VERSION)"; missing=1; }; \
	command -v python3 >/dev/null 2>&1 || { echo "missing python3"; missing=1; }; \
	[ $$missing -eq 0 ] || exit 1

vet-host:
	echo "==> go vet"
	go vet ./...

test-quick:
	echo "==> go test (the CLI tests and lib)"
	go test -count=1 . ./lib

# Fail early, with the install command, rather than half-way through a run.
tools:
	missing=0; \
	command -v $(GOLANGCI_LINT) >/dev/null 2>&1 || { echo "missing golangci-lint $(GOLANGCI_LINT_VERSION): go install github.com/golangci/golangci-lint/v2/cmd/golangci-lint@v$(GOLANGCI_LINT_VERSION)"; missing=1; }; \
	command -v $(GOVULNCHECK) >/dev/null 2>&1 || { echo "missing govulncheck: go install golang.org/x/vuln/cmd/govulncheck@v$(GOVULNCHECK_VERSION)"; missing=1; }; \
	command -v $(ACTIONLINT) >/dev/null 2>&1 || { echo "missing actionlint: go install github.com/rhysd/actionlint/cmd/actionlint@v$(ACTIONLINT_VERSION)"; missing=1; }; \
	command -v shellcheck >/dev/null 2>&1 || { echo "missing shellcheck (actionlint runs it over the workflows' scripts): brew install shellcheck, or apt install shellcheck"; missing=1; }; \
	command -v python3 >/dev/null 2>&1 || { echo "missing python3 (the documentation generator and workflow checks use it)"; missing=1; }; \
	[ $$missing -eq 0 ] || exit 1; \
	$(GOLANGCI_LINT) --version | grep -q "version $(GOLANGCI_LINT_VERSION) " || { echo "golangci-lint must be v$(GOLANGCI_LINT_VERSION), as CI uses; found: $$($(GOLANGCI_LINT) --version | head -n1)"; exit 1; }

fmt-check:
	echo "==> gofmt"
	unformatted="$$(gofmt -l .)"; [ -z "$$unformatted" ] || { echo "not gofmt-formatted (run gofmt -w):"; echo "$$unformatted"; exit 1; }

# Also vets for the other operating systems, which compiles their test files
# too: a test that only builds on Unix (issue #13) fails here, not in a user's
# hands.
vet:
	echo "==> go vet"
	go vet ./...
	for os in windows freebsd solaris; do echo "    go vet (GOOS=$$os)"; GOOS=$$os GOARCH=amd64 go vet ./... || exit 1; done
	# Go's int is 32 bits here, unlike every other platform above (and unlike every other
	# shint target except linux/arm itself): a boundary-test sentinel like math.MaxInt64
	# does not even compile as an int on this one. Adding it once (issue: none yet filed;
	# found by vetting a real release target for the first time) is what catches the next one.
	echo "    go vet (GOOS=linux GOARCH=arm)"; GOOS=linux GOARCH=arm GOARM=6 go vet ./... || exit 1

# Every fuzz test on generated input, FUZZTIME each; make check runs them over their seeds
# (they are Go tests). A failing input lands in the package's testdata/fuzz/ (docs: Testing).
FUZZTIME ?= 30s
fuzz:
	bash .github/scripts/fuzz.sh $(FUZZTIME)

test: test-go test-battery

test-go:
	echo "==> go test -race"
	go test -race ./...

# About 700 black-box cases: the real binary, run as a user runs it, against loopback servers that
# misbehave in every way the tests can think of (test/battery, and docs: Testing). A case for a bug
# that is still open must keep failing and is listed in test/battery/known_issues.py; the run fails
# on anything else, and when a listed bug is fixed. Needs python3; ping cases need unprivileged ICMP
# and are skipped without it. BATTERY_ARGS passes options through (--group, --only, --list, --verbose).
BATTERY_ARGS ?=
test-battery:
	echo "==> black-box battery"
	tmp="$$(mktemp -d)"; trap 'rm -rf "$$tmp"' EXIT; \
	CGO_ENABLED=0 go build -o "$$tmp/shint" . && python3 test/battery/run.py --bin "$$tmp/shint" $(BATTERY_ARGS)

# golangci-lint, gosec included (.golangci.yml), for every system shint is built for: a file
# built for one system only is linted only when GOOS is that system. Solaris and AIX by their
# own architectures - Go has neither on arm64. The release's Lint job runs this target too.
LINT_SYSTEMS = linux/amd64 darwin/arm64 windows/amd64 freebsd/amd64 openbsd/amd64 netbsd/amd64 solaris/amd64 aix/ppc64
lint:
	echo "==> golangci-lint"
	echo "gosec included, for each of: $(LINT_SYSTEMS)"
	for p in $(LINT_SYSTEMS); do GOOS=$$(dirname $$p) GOARCH=$$(basename $$p) $(GOLANGCI_LINT) run ./... || { echo "golangci-lint: $$p"; exit 1; }; done

# The Dockerfile, through Hadolint: an error-level finding fails; warnings and notes are printed.
# Skipped, saying so, where hadolint is not installed - Check on main installs it (pinned, in
# .github/scripts/install-tools.sh) and runs this on both its paths, and every release gate runs it.
dockerfile-lint:
	echo "==> hadolint"
	if command -v $(HADOLINT) >/dev/null 2>&1; then $(HADOLINT) --failure-threshold error Dockerfile; \
	else echo "hadolint is not installed: skipped here (Check on main and the release gates run it)"; fi

vuln:
	echo "==> govulncheck"
	$(GOVULNCHECK) ./...

# The documentation site: generator tests, then "the committed pages are
# current and every link resolves".
docs-check:
	echo "==> documentation"
	python3 docs/test_build.py
	python3 docs/build.py --check
	python3 .github/scripts/test_readme_generate.py
	python3 .github/scripts/readme-generate.py --offline --check

# The release pipeline. Its two runs only start on a tag - release.yaml on an rc tag,
# final.yaml on the final tag (#171) - so they cannot be tried out any other way: the trigger rule, the scripts they call (against a
# fake gh, and so on) and actionlint, with shellcheck over every `run:` script
# (#51). `make tools` requires shellcheck, so the result is the same on every
# machine; CI installs it by name.
workflows:
	echo "==> workflows"
	python3 .github/scripts/parallel.py -- \
	  "python3 .github/scripts/test_check_workflow_triggers.py" \
	  "python3 .github/scripts/check-workflow-triggers.py" \
	  "python3 .github/scripts/test_pr_guard.py" \
	  "python3 .github/scripts/test_check_pins.py" \
	  "python3 .github/scripts/check-pins.py" \
	  "python3 .github/scripts/test_job_outputs.py" \
	  "python3 .github/scripts/job-outputs.py check" \
	  "bash .github/scripts/test-verify-release.sh" \
	  "python3 .github/scripts/test_tag_rules.py" \
	  "python3 .github/scripts/test_verify_final.py" \
	  "python3 .github/scripts/test_readme_row.py" \
	  "bash .github/scripts/test-image-tags.sh" \
	  "bash .github/scripts/test-write-ci-failure-issue.sh" \
	  "bash .github/scripts/test-write-checksums.sh" \
	  "bash .github/scripts/test-image-binaries.sh" \
	  "python3 .github/scripts/test_homebrew_formula.py" \
	  "bash .github/scripts/test-homebrew-tap.sh" \
	  "bash .github/scripts/test-linux-packages.sh" \
	  "bash .github/scripts/test-package-repo.sh" \
	  "bash .github/scripts/test-winget-submit.sh" \
	  "bash .github/scripts/test-release-check.sh" \
	  "python3 .github/scripts/test_release.py" \
	  "python3 .github/scripts/test_sbom.py" \
	  "python3 .github/scripts/test_image_sboms.py" \
	  "bash .github/scripts/test-install-tools.sh" \
	  "bash .github/scripts/test-upload-release-assets.sh" \
	  "bash .github/scripts/test-assure-release.sh" \
	  "bash .github/scripts/test-build-logs.sh" \
	  "python3 .github/scripts/test_notify_slack.py" \
	  "python3 .github/scripts/test_vulncheck_daily.py" \
	  "python3 .github/scripts/test_readme_reconcile.py" \
	  "bash .github/scripts/test-readme-release.sh" \
	  "python3 .github/scripts/test_check_report.py" \
	  "bash .github/scripts/test-attest.sh" \
	  "bash .github/scripts/test-changelog-section.sh" \
	  "python3 .github/scripts/test_rc_notes.py" \
	  "python3 .github/scripts/test_downloads.py" \
	  "python3 .github/scripts/test_install_script.py" \
	  "shellcheck -s sh install.sh" \
	  "python3 .github/scripts/test_release_files.py" \
	  "python3 .github/scripts/test_assurance.py" \
	  "bash .github/scripts/test-changelog-minor.sh" \
	  "python3 .github/scripts/test_coverage.py" \
	  "python3 test/profile/test_profile.py" \
	  "python3 test/platforms/test_platforms.py" \
	  "python3 test/platforms/platforms.py check" \
	  "$(ACTIONLINT) .github/workflows/*.yaml"

# Runtime stats and profiles of this tree's build, kept as history (test/profile/profile.py, and
# docs: Testing, "Profiling"): shint run against loopback servers - wall time, CPU time and peak
# memory per scenario - binary sizes for every platform, test and battery times, pprof profiles,
# and the machine it all ran on.
#   make profile                    .profiling/dev/<git describe>/<time>/ - yours; git ignores it
#   make profile TAG=v4.3.0         .profiling/v4.3.0/<time>/ - make release runs this and commits it
#   make profile PROFILE_ARGS=--quick     the machine, the scenarios and the binary size only
#   make profile-compare A=v4.2.3 B=v4.3.0    two builds, on the same machine (MACHINE=<id> to pick it)
#   make profile-history [METRIC=wall|cpu|rss] [LAST=N] [MACHINE=<id>]
#   make profile-machines
#   make profile-ab A=v4.2.3 B=HEAD [ONLY=startup,web]   head to head, now, interleaved on this machine
#   make profile-import RUN=<dir> TAG=vX.Y.Z       a run from another platform, filed under the release
# The docs site's Performance page draws the same history (docs/build.py reads .profiling/).
PROFILE_ARGS ?=
profile:
	python3 test/profile/profile.py $(if $(TAG),--tag $(TAG),) $(PROFILE_ARGS)

profile-compare:
	python3 test/profile/profile.py --compare "$(A)" "$(B)" $(if $(MACHINE),--machine $(MACHINE),)

profile-history:
	python3 test/profile/profile.py --history $(if $(MACHINE),--machine $(MACHINE),) $(if $(METRIC),--metric $(METRIC),) $(if $(LAST),--last $(LAST),)

profile-machines:
	python3 test/profile/profile.py --machines

profile-ab:
	python3 test/profile/profile.py --ab "$(A)" "$(B)" $(if $(ONLY),--only $(ONLY),)

profile-import:
	python3 test/profile/profile.py --import "$(RUN)" --tag "$(TAG)"

# After a release: a branch off main with its README and ROADMAP.md reconciled with the release tags,
# the changelog, the milestones and the binary's --help (see docs: Releases and tagging).
# Nothing is merged. No workflow does it since v4.6.0: make release writes the roadmap row in the release commit.
#   make readme-reconcile TAG=v4.2.0            branch + commit, for you to read and push
#   make readme-reconcile TAG=v4.2.0 PUSH=1     ... and push it and open the pull request
# The daily vulnerability check (.github/workflows/vulncheck-daily.yaml), run here: no issues,
# no Discussion, no Slack - the report is printed.
vulncheck-daily:
	DRY_RUN=1 SLACK_WEBHOOK_URL= python3 -B .github/scripts/vulncheck-daily.py

readme-reconcile:
	TAG="$(TAG)" PUSH="$(PUSH)" bash .github/scripts/readme-release.sh

# The generated parts of LIMITATIONS.md, ROADMAP.md and the Limitations page, from their
# sources (#134): the platform grid (LIMITATIONS.md) and "Last run" column from
# test/platforms/results/, the open bugs labelled bug, ROADMAP.md's planned rows from the open
# milestones; the README is checked for every install channel. make check (docs-check) fails
# when the offline parts drift; make release writes all of it into the release commit.
readme:
	python3 .github/scripts/readme-generate.py

# The Test coverage page and the README's coverage badge (docs/coverage.json); make release runs it too.
coverage:
	python3 .github/scripts/coverage.py
	python3 docs/build.py

# Needs the internet and unprivileged ICMP; builds ./shint, runs one check per
# command against real hosts, and removes the binary again.
test-live:
	echo "==> live smoke test"
	bash test/live/basic_module_test.sh

# Platform tests (test/platforms, and docs: Testing, "Platform tests"): one script per release
# binary, made from template.sh / template.ps1, run by a tester on that platform; each writes
# test/platforms/results/<os>-<arch>.txt. make check checks the scripts are current and the
# results files add up.
platform-tests:
	python3 test/platforms/platforms.py generate

platform-summary:
	python3 test/platforms/platforms.py summary $(if $(VERIFY),--verify)

# Start a release: release/vX.Y.Z from origin/main, with "## vX.Y.Z - unreleased" in
# CHANGELOG.md and the branch's working page releases/vX.Y.Z.md, committed and pushed.
#   make release-start VERSION=4.4.0
release-start:
	python3 .github/scripts/release.py start "$(VERSION)"

# Release day: make release VERSION=X.Y.Z from any branch (it switches to release/vX.Y.Z
# and brings it up to date with origin's), or make release on that branch. Merge main if it moved; stamp the version and today's
# date; main's README roadmap row from releases/vX.Y.Z.md's Summary; the release commit;
# make attest, make test-live, release-check. Then, after one "yes": push the next rc tag,
# vX.Y.Z-rc.N, which starts the Release run; follow it through Gate 1 (the rc's pre-release)
# and Gate 2 (the release); once vX.Y.Z is out, move main to the release commit, verify a
# binary, close the milestone. Re-run it after any failure and it carries on. DRY_RUN=1 rehearses the local part in a throw-away clone.
# See docs/src/tech-release.md.
release:
	python3 .github/scripts/release.py $(if $(DRY_RUN),--dry-run,) $(if $(filter command line,$(origin VERSION)),$(VERSION),)

# Release day preflight, run by make release after the release commit: the branch is
# on top of main, ROADMAP.md says this release is Released, releases/vX.Y.Z.md exists, the version, changelog and release commit agree,
# and the tag is free. See docs/src/tech-release.md.
release-check:
	bash .github/scripts/release-check.sh

# Check a published release the way someone outside the project would, and write down what
# was found: every checksum and attestation, every binary rebuilt from the tagged commit and
# compared byte for byte, the signed check report, the SBOMs, govulncheck then and now, and
# every linter suppression. Read-only. See docs/src/tech-release.md#release-assurance.
assurance:
	python3 .github/scripts/assurance.py "$(VERSION)" $(if $(OUT),--out "$(OUT)",) $(ASSURANCE_ARGS)
