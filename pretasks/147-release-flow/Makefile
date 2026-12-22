# Each command does one thing. Release commands never guess what they are for: they take
# VERSION, or refuse; the branch you are on never changes what they do.
.PHONY: build test test-full release-start release-pr release-rc release-promote assurance
build:           ; @bash scripts/build.sh
test:            ; @bash scripts/test.sh
test-full:       ; @FULL=1 bash scripts/test.sh
release-start:   ; @bash scripts/release.sh start
release-pr:      ; @bash scripts/release.sh pr
release-rc:      ; @bash scripts/release.sh rc
release-promote: ; @bash scripts/release.sh promote
assurance:       ; @echo "make assurance: shint's, unchanged - not part of this rehearsal"
