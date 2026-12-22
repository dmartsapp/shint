#!/bin/sh
# The stand-in for shint's binary: it prints its version and platform, stamped at build time,
# or says hello to the name it is given.
if [ -n "${1:-}" ]; then echo "hi, $1"; exit 0; fi
echo "toy @VERSION@ @PLATFORM@"
