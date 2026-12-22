# The README's demo. Record it from the repository root with:
#   vhs docs/assets/demo.tape
# It types the commands itself. Needs vhs (brew install vhs), jq, the shint to
# show at bin/shint, and a host named freebsd on your network with a web server
# on port 8080 and nothing on port 9000. disk writes 64 MiB, then 256 MiB, in
# /tmp and removes them.

Output docs/assets/demo.gif

Require jq

Set Padding 2
Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 520
Set Framerate 60
Set TypingSpeed 65ms
Set WindowBar Colorful
Set Theme "Chalkboard"

Hide
Type `export PATH="$PWD/bin:$PATH" && clear`
Enter
Show

Type@25ms "# ping: round trips with loss and jitter, as any user, no root" Sleep 300ms Enter
Type "shint ping freebsd -4 --count 4 --payload 64" Sleep 1s Enter
Sleep 10s
Type "clear" Sleep 300ms Enter
Type@25ms "# web: an HTTP GET as JSON, the body picked out with jq" Sleep 300ms Enter
Type "shint web http://freebsd:8080 --json --withbody | jq '.stats[].response.body'" Sleep 500ms Enter
Sleep 5s
Type "clear" Sleep 300ms Enter
Type@25ms "# telnet: is the port open? The exit code says so too" Sleep 300ms Enter
Type "shint telnet freebsd 9000; echo $?" Sleep 500ms Enter
Sleep 5s
Type "clear" Sleep 300ms Enter
Type@25ms "# nmap: a TCP connect scan of ports 8000-8100" Sleep 300ms Enter
Type "shint nmap freebsd --from 8000 --to 8100" Sleep 500ms Enter
Sleep 7s
Type "clear" Sleep 300ms Enter
Type@25ms "# nmap: the same scan again" Sleep 300ms Enter
Type "shint nmap freebsd --from 8000 --to 8100" Sleep 500ms Enter
Sleep 7s
Type "clear" Sleep 300ms Enter
Type@25ms "# disk: random 4K writes, then reads - IOPS and latency percentiles" Sleep 300ms Enter
Type "shint disk /tmp --duration 3 --size 64M" Sleep 500ms Enter
Sleep 9s
Type "clear" Sleep 300ms Enter
Type@25ms "# disk --seq: 1M blocks, four in flight - throughput" Sleep 300ms Enter
Type "shint disk /tmp --seq --duration 3 --size 256M --jobs 4" Sleep 500ms Enter
Sleep 9s
Type "clear" Sleep 300ms Enter
