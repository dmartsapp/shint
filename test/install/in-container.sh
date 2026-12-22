#!/bin/sh
# Runs inside a container: install.sh arrives on stdin. Prints one summary line per case.
set -u
img="$1"
cat > /tmp/install.sh; chmod 644 /tmp/install.sh
q() { "$@" >/dev/null 2>&1; }
if ! command -v curl >/dev/null 2>&1; then        # the user has curl: it fetched the script
  if command -v apt-get >/dev/null; then q apt-get update; q apt-get install -y curl ca-certificates
  elif command -v dnf >/dev/null; then q dnf install -y curl
  elif command -v zypper >/dev/null; then q zypper -n in curl
  elif command -v apk >/dev/null; then q apk add curl
  elif command -v pacman >/dev/null; then q pacman -Sy --noconfirm curl
  fi
fi
command -v useradd >/dev/null 2>&1 || { command -v dnf >/dev/null && q dnf install -y shadow-utils; command -v zypper >/dev/null && q zypper -n in shadow; }
command -v su >/dev/null 2>&1 || { command -v dnf >/dev/null && q dnf install -y util-linux; command -v zypper >/dev/null && q zypper -n in util-linux; }
out=$(sh /tmp/install.sh 2>&1); rc=$?
how=$(printf '%s\n' "$out" | sed -n 's/^shint-install: installing \(with [a-z]*\|the release binary\).*/\1/p' | head -1)
ver=$(shint --version 2>/dev/null | cut -d/ -f1)
echo "$img | root: rc=$rc ${how:-?} -> $(command -v shint) $ver"
[ $rc = 0 ] || printf '%s\n' "$out" | tail -4 | sed 's/^/    /'
if command -v useradd >/dev/null 2>&1; then useradd -m -s /bin/sh tester; else adduser -D -s /bin/sh tester; fi
# a normal user, not in sudoers: the binary, into the home folder
out=$(su - tester -c 'SHELL=/bin/sh sh /tmp/install.sh' 2>&1); rc=$?
how=$(printf '%s\n' "$out" | sed -n 's/^shint-install: installing \(with [a-z]*\|the release binary\).*/\1/p' | head -1)
found=$(su - tester -c 'command -v shint; shint --version | cut -d/ -f1' 2>&1 | tr '\n' ' ')
echo "$img | user: rc=$rc ${how:-?} -> new login shell finds: $found"
[ $rc = 0 ] || printf '%s\n' "$out" | tail -4 | sed 's/^/    /'
# a sudoer without a password: the package manager, through sudo
pm=""; command -v apt-get >/dev/null && pm=apt-get; command -v dnf >/dev/null && pm=dnf; command -v zypper >/dev/null && pm=zypper
if [ -n "$pm" ]; then
  command -v sudo >/dev/null 2>&1 || case $pm in apt-get) q apt-get install -y sudo;; dnf) q dnf install -y sudo;; zypper) q zypper -n in sudo;; esac
  useradd -m -s /bin/sh sudoer; mkdir -p /etc/sudoers.d; echo "sudoer ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/sudoer
  out=$(su - sudoer -c "sh /tmp/install.sh" 2>&1); rc=$?
  how=$(printf "%s\n" "$out" | sed -n "s/^shint-install: installing \(with [a-z]*\|the release binary\).*/\1/p" | head -1)
  echo "$img | sudoer: rc=$rc ${how:-?}"
  [ $rc = 0 ] || printf "%s\n" "$out" | tail -4 | sed "s/^/    /"
fi
