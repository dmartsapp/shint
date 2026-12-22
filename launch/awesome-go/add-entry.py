#!/usr/bin/env python3
"""Add shint to awesome-go's README, in DevOps Tools, in alphabetical order."""
import sys

ENTRY = ("- [shint](https://github.com/dmartsapp/shint) - Cross-platform CLI for everyday "
         "network and disk checks: ports, ping, HTTP, TLS, DNS, NTP, throughput and disk I/O.\n")
path = sys.argv[1] if len(sys.argv) > 1 else "README.md"
lines = open(path).readlines()
if any("](https://github.com/dmartsapp/shint)" in l for l in lines):
    sys.exit("shint is already in the list")
start = next(i for i, l in enumerate(lines) if l.strip() == "### DevOps Tools")
end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("#"))
items = [i for i in range(start, end) if lines[i].startswith("- [")]
name = lambda l: l[3:l.index("]")].lower()
at = next((i for i in items if name(lines[i]) > "shint"), items[-1] + 1)
lines.insert(at, ENTRY)
open(path, "w").writelines(lines)
print(f"added at line {at + 1}, between [{lines[at-1][3:lines[at-1].index(']')]}] and [{lines[at+1][3:lines[at+1].index(']')]}]")
