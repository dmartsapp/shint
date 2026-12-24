#!/bin/sh
# The stand-in for shint's tests: the built toy must print its version, and no file may say BREAK.
set -e
out=$(sh toy.sh)
case "$out" in "toy "*) ;; *) echo "FAIL: toy printed '$out'"; exit 1;; esac
if grep -rl --exclude-dir=.git --exclude=basic.sh BREAK . >/dev/null 2>&1; then echo "FAIL: a file says BREAK: $(grep -rl --exclude-dir=.git --exclude=basic.sh BREAK . | tr '\n' ' ')"; exit 1; fi
[ "$(sh toy.sh Ada)" = "hi, Ada" ] || { echo "FAIL: toy Ada did not say hi to Ada"; exit 1; }
echo "PASS basic"
