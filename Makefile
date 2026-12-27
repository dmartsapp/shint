BINARY=shint
COMMIT=$(shell git rev-list -1 HEAD)
VERSION=$(or $(shell git tag --contains $(COMMIT) 2>/dev/null | head -n1),dev)
VERSIONSTR="$(VERSION)-$(shell git show --no-patch --format="%cd" --date='format:%d%m%Y%H%M%S' $(COMMIT))"
LDFLAGS=-ldflags "-X main.Version=$(VERSIONSTR) -s -w"
BUILDFLAGS=-buildvcs=true -trimpath $(LDFLAGS)
MAKEFLAGS += --silent

.DEFAULT_GOAL := help
.PHONY: help build check release profile assurance clean \
	tools fmt-check vet test-go lint dockerfile-lint vuln docs-check workflows test-battery test-live

# The five commands. Everything after them is a step one of them, or a workflow, runs.
help:
	echo "make build       this machine's binary, bin/shint (PLATFORM=linux/arm64 for another, PLATFORM=all for every one)"
	echo "make check       every check a pull request gets, but the Go tests on Windows"
	echo "make release     release day, on a line: the rc, then the release (VERSION=X.Y.Z from any branch, DRY_RUN=1 rehearses);"
	echo "                 START=X.Y.Z opens a version"
	echo "make profile     how fast this tree's build is (AB=\"v4.5.2 HEAD\", COMPARE=\"v4.5.2 v4.6.0\", HISTORY=1, MACHINES=1)"
	echo "make assurance VERSION=X.Y.Z   check a published release from the outside"

# What the release builds, one GOOS/GOARCH each. linux/arm is GOARM=6: Raspberry Pi 1 and Zero,
# and everything newer. android/amd64 would need cgo, so only arm64; Go has solaris and illumos
# on amd64 only, and aix on ppc64 only.
PLATFORMS = linux/amd64 linux/arm64 linux/arm linux/ppc64le darwin/amd64 darwin/arm64 windows/amd64 windows/arm64 \
	freebsd/amd64 freebsd/arm64 openbsd/amd64 openbsd/arm64 netbsd/amd64 netbsd/arm64 \
	solaris/amd64 illumos/amd64 android/arm64 aix/ppc64
PLATFORM ?=
build:
	if [ -z "$(PLATFORM)" ]; then CGO_ENABLED=0 go build -o bin/$(BINARY) $(BUILDFLAGS) . && echo "bin/$(BINARY)"; exit; fi; \
	list="$(if $(filter all,$(PLATFORM)),$(PLATFORMS),$(PLATFORM))"; \
	for p in $$list; do \
	  case " $(PLATFORMS) " in *" $$p "*) ;; *) echo "PLATFORM is all, or one of: $(PLATFORMS)" >&2; exit 2;; esac; \
	  os=$${p%/*}; arch=$${p#*/}; ext=; [ $$os = windows ] && ext=.exe; \
	  CGO_ENABLED=0 GOOS=$$os GOARCH=$$arch GOARM=6 go build -o "bin/$(BINARY).$$os.$$arch$$ext" $(BUILDFLAGS) . || exit 1; \
	  echo "bin/$(BINARY).$$os.$$arch$$ext"; \
	done

clean:
	rm -f bin/*

# ---------------------------------------------------------------------------
# The steps. The tools are run from PATH; override a path with e.g.
#   make check GOLANGCI_LINT=/path/to/golangci-lint
# ---------------------------------------------------------------------------
GOLANGCI_LINT ?= golangci-lint
GOVULNCHECK ?= govulncheck
ACTIONLINT ?= actionlint
HADOLINT ?= hadolint
# Keep in step with the golangci-lint version pinned in .github/workflows/*.yaml.
GOLANGCI_LINT_VERSION = 2.15.0
# The versions CI installs (pull-request.yaml, vulncheck-daily.yaml); make tools only names them.
GOVULNCHECK_VERSION = 1.11.0
ACTIONLINT_VERSION = 1.7.12

# The stages run side by side (.github/scripts/parallel.py), their output printed whole and in
# this order, as if one after another - the signed report reads it (attest.sh, which make release runs). The battery
# then runs on its own: its timing cases want the machine to themselves. PARALLEL_JOBS=1 runs
# everything one at a time, the way make check ran until v4.6.0.
check: tools
	python3 .github/scripts/parallel.py -- "$(MAKE) -s fmt-check" "$(MAKE) -s vet" "$(MAKE) -s test-go" "$(MAKE) -s lint" "$(MAKE) -s dockerfile-lint" "$(MAKE) -s vuln" "$(MAKE) -s docs-check" "$(MAKE) -s workflows"
	$(MAKE) -s test-battery
	echo "==> all checks passed"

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
# Skipped, saying so, where hadolint is not installed - the pull request checks install it (pinned, in
# .github/scripts/install-tools.sh), and the release runs it.
dockerfile-lint:
	echo "==> hadolint"
	if command -v $(HADOLINT) >/dev/null 2>&1; then $(HADOLINT) --failure-threshold error Dockerfile; \
	else echo "hadolint is not installed: skipped here (the pull request checks and the release run it)"; fi

vuln:
	echo "==> govulncheck"
	$(GOVULNCHECK) ./...

# The documentation is on the branch `docs`; what a line can break in it is a flag with no page.
docs-check:
	echo "==> documentation"
	python3 .github/scripts/docs-flags.py
	python3 .github/scripts/test_readme_generate.py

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
	  "python3 .github/scripts/test_notify_gate.py" \
	  "python3 .github/scripts/test_vulncheck_daily.py" \
	  "python3 .github/scripts/test_readme_reconcile.py" \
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

# Runtime stats and profiles of this tree's build, kept as history (test/profile/profile.py): shint
# run against loopback servers - wall time, CPU time and peak memory per scenario - binary sizes,
# test and battery times, pprof profiles, and the machine it all ran on.
#   make profile                          .profiling/dev/<git describe>/<time>/ - git ignores it
#   make profile TAG=v4.3.0               .profiling/v4.3.0/<time>/ - make release runs this
#   make profile PROFILE_ARGS=--quick     the machine, the scenarios and the binary size only
#   make profile COMPARE="v4.2.3 v4.3.0"  two builds, on the same machine (MACHINE=<id> to pick it)
#   make profile AB="v4.2.3 HEAD"         head to head, now, interleaved (ONLY=startup,web)
#   make profile HISTORY=1                every scenario over time (METRIC=wall|cpu|rss, LAST=N, MACHINE=<id>)
#   make profile MACHINES=1               every machine that has runs
#   make profile IMPORT=<dir> TAG=vX.Y.Z  a run from another platform, filed under the release
PROFILE_ARGS ?=
PROFILE = python3 test/profile/profile.py
profile:
	$(if $(COMPARE),$(PROFILE) --compare $(COMPARE) $(if $(MACHINE),--machine $(MACHINE),),\
	$(if $(AB),$(PROFILE) --ab $(AB) $(if $(ONLY),--only $(ONLY),),\
	$(if $(HISTORY),$(PROFILE) --history $(if $(MACHINE),--machine $(MACHINE),) $(if $(METRIC),--metric $(METRIC),) $(if $(LAST),--last $(LAST),),\
	$(if $(MACHINES),$(PROFILE) --machines,\
	$(if $(IMPORT),$(PROFILE) --import "$(IMPORT)" --tag "$(TAG)",\
	$(PROFILE) $(if $(TAG),--tag $(TAG),) $(PROFILE_ARGS))))))

# Needs the internet and unprivileged ICMP; builds ./shint, runs one check per
# command against real hosts, and removes the binary again.
test-live:
	echo "==> live smoke test"
	bash test/live/basic_module_test.sh

# Release day, on the line or, with VERSION, from any branch. It stamps, checks, signs and asks
# twice: once for the rc, once for the release. Run it again after a failure, a "no" or Ctrl+C and
# it carries on. All of it: .github/scripts/release.py.
#   make release START=4.8.0    a new minor's line, from the last release's tag
#   make release START=4.7.1    a patch, on its line
release:
	python3 .github/scripts/release.py $(if $(START),start $(START),$(if $(DRY_RUN),--dry-run,) $(if $(filter command line,$(origin VERSION)),$(VERSION),))

# Check a published release the way someone outside the project would, and write down what
# was found: every checksum and attestation, every binary rebuilt from the tagged commit and
# compared byte for byte, the signed check report, the SBOMs, govulncheck then and now, and
# every linter suppression. Read-only.
assurance:
	python3 .github/scripts/assurance.py "$(VERSION)" $(if $(OUT),--out "$(OUT)",) $(ASSURANCE_ARGS)
