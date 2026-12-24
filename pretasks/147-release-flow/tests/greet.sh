#!/bin/sh
# The greeting, word for word.
set -e
[ "$(sh toy.sh Ada)" = "hi, Ada" ] || { echo "FAIL: toy Ada said '$(sh toy.sh Ada)', not hi, Ada"; exit 1; }
echo "PASS greet"
