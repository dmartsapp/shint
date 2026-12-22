#!/bin/sh
# Install shint on macOS, Linux, the BSDs, Solaris, illumos, AIX or Android (Termux):
#
#     curl -fsSL https://shint.dmarts.app/install.sh | sh
#
# It looks at the system and installs shint the best way it has:
#
#   macOS with Homebrew          brew install dmartsapp/tap/shint
#   Linux with apt, dnf, zypper  the dmarts.app package repository, then the package manager
#                                (as root, or through sudo)
#   anything else                the release binary for this system, its SHA-256 checked,
#                                into a folder on PATH
#
# Every way puts shint where the shell finds it, so `shint` works at once, and keeps it there.
# A binary goes into a folder already on PATH when there is one it can write to; otherwise into
# ~/.local/bin, which is then added to the shell's startup file - and since no script can change
# the shell it was piped from, it prints the one line that makes `shint` work in this terminal.
#
# Options, after `sh -s --` when piped:  curl -fsSL https://shint.dmarts.app/install.sh | sh -s -- --binary
#
#   --method M        brew, apt, dnf, zypper or binary, instead of the best one found
#   --binary          the same as --method binary
#   --version vX.Y.Z  that release (a binary); the latest by default
#   --dir DIR         put the binary in DIR (implies --binary)
#   --no-modify-path  never change a shell startup file
#   --dry-run         print what it would do, and do nothing
#   -h, --help        this text
#
# The same as environment variables: SHINT_INSTALL_METHOD, SHINT_VERSION, SHINT_INSTALL_DIR,
# SHINT_NO_MODIFY_PATH=1, SHINT_DRY_RUN=1.
#
# Windows: see https://shint.dmarts.app/docs/install.html#windows
# What it does, step by step: https://shint.dmarts.app/docs/install.html#one-command

# Everything is inside main, called on the last line: a download cut short runs nothing.

set -eu

REPO="https://github.com/dmartsapp/shint"
DOCS="https://shint.dmarts.app/docs/install.html"
PKG="https://pkg.dmarts.app"
# Every release binary, as GOOS/GOARCH (.github/scripts/downloads.py's BINARIES; a test keeps them equal).
BINARIES="darwin/arm64 darwin/amd64 linux/amd64 linux/arm64 linux/arm linux/ppc64le freebsd/amd64 freebsd/arm64 openbsd/amd64 openbsd/arm64 netbsd/amd64 netbsd/arm64 solaris/amd64 illumos/amd64 aix/ppc64 android/arm64"

say() { printf 'shint-install: %s\n' "$*"; }
warn() { printf 'shint-install: %s\n' "$*" >&2; }
die() { printf 'shint-install: %s\n' "$*" >&2; exit 1; }
has() { command -v "$1" >/dev/null 2>&1; }

# run prints a command, then runs it - unless this is a dry run. stdin is never the script's:
# with `curl ... | sh` it is the rest of this file, and a package manager asking a question
# would read it.
run() {
  printf '  $ %s\n' "$*"
  [ -n "$DRY_RUN" ] && return 0
  "$@" </dev/null
}

# usage: this file's header - when there is a file; piped into sh there is none.
usage() {
  if [ -f "$0" ] && head -n 3 "$0" | grep -q 'shint.dmarts.app/install.sh'; then
    sed -n '2,32p' "$0" | sed 's/^# \{0,1\}//'
  else
    printf 'Installs shint. Options: --method brew|apt|dnf|zypper|binary, --binary, --version vX.Y.Z,\n--dir DIR, --no-modify-path, --dry-run. Details: %s#one-command\n' "$DOCS"
  fi
}

# --- the system -------------------------------------------------------------------------------

detect_os() {
  s=$(uname -s)
  case "$s" in
    Linux)
      if [ "$(uname -o 2>/dev/null)" = Android ]; then echo android; else echo linux; fi ;;
    Darwin) echo darwin ;;
    FreeBSD) echo freebsd ;;
    OpenBSD) echo openbsd ;;
    NetBSD) echo netbsd ;;
    SunOS)
      if [ "$(uname -o 2>/dev/null)" = illumos ]; then echo illumos; else echo solaris; fi ;;
    AIX) echo aix ;;
    MINGW*|MSYS*|CYGWIN*|Windows_NT) echo windows ;;
    *) echo "unknown:$s" ;;
  esac
}

detect_arch() {
  case "$1" in
    solaris|illumos)
      # uname -m says i86pc on every x86 machine; isainfo -k says whether the kernel is 64-bit.
      case "$(isainfo -k 2>/dev/null || uname -p)" in amd64) echo amd64 ;; *) echo "unknown:$(uname -p)" ;; esac
      return ;;
    aix)
      # uname -m is the machine's serial number on AIX; the processor is uname -p.
      case "$(uname -p)" in powerpc) echo ppc64 ;; *) echo "unknown:$(uname -p)" ;; esac
      return ;;
  esac
  m=$(uname -m)
  case "$m" in
    x86_64|amd64) echo amd64 ;;
    aarch64|arm64|aarch64_be) echo arm64 ;;
    evbarm) case "$(uname -p)" in aarch64) echo arm64 ;; *) echo "unknown:$(uname -p)" ;; esac ;;
    armv6*|armv7*|armv8l|arm|armhf) echo arm ;;
    ppc64le) echo ppc64le ;;
    *) echo "unknown:$m" ;;
  esac
}

is_root() { [ "$(id -u)" = 0 ]; }

# sudo_prefix is what runs a command as root: nothing for root, sudo when it is there.
sudo_prefix() {
  if is_root; then echo ""; elif has sudo; then echo sudo; else return 1; fi
}

# can_sudo says whether the package manager can be used without root: sudo that needs no
# password, or one that asks on the terminal and gets it. Anything else (no terminal, not in
# sudoers, a wrong password) means the binary goes into the home folder instead.
can_sudo() {
  is_root && return 0
  has sudo || return 1
  sudo -n true 2>/dev/null && return 0
  (: </dev/tty) 2>/dev/null || return 1
  say "sudo asks for your password, to install with $1 (or press Ctrl-C and add --binary to install into your home folder)"
  # shellcheck disable=SC2024 # the redirect is for sudo itself: it reads the password there
  sudo -v </dev/tty && return 0
  warn "no sudo: installing into your home folder instead"
  return 1
}

# --- downloading and checking ---------------------------------------------------------------------

fetch() { # url file
  if has curl; then
    curl -fsSL --proto '=https' --tlsv1.2 -o "$2" "$1"
  elif has wget; then
    wget -q -O "$2" "$1"
  else
    die "needs curl or wget to download"
  fi
}

# has_text says whether a line of the file holds this text (no grep: see hex64).
has_text() {
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in *"$2"*) return 0 ;; esac
  done < "$1"
  return 1
}

# hex64 prints the first 64-digit hex word of its arguments, in lower case. Plain sh, as the
# smallest images (openSUSE Tumbleweed's) have no awk.
hex64() (
  set -f # split into words, never expanded as file names (sha256sum writes "*file")
  # shellcheck disable=SC2048 # split on purpose
  for w in $*; do
    [ ${#w} -eq 64 ] || continue
    case "$w" in *[!0-9a-fA-F]*) continue ;; esac
    printf '%s\n' "$w" | tr 'A-F' 'a-f'
    return 0
  done
  return 1
)

# sha256_of prints a file's SHA-256 in lower case, with whichever tool the system has: each
# writes it differently, so the one 64-digit hex word in its output is taken.
sha256_of() {
  for tool in "sha256sum" "shasum -a 256" "sha256 -q" "digest -a sha256" "cksum -a sha256" "openssl dgst -sha256 -r"; do
    # shellcheck disable=SC2086 # the tool's name and its options, split on purpose
    set -- $tool
    has "$1" || continue
    out=$("$@" "$f_sum" 2>/dev/null) || continue
    hex64 "$out"
    return
  done
  return 1
}

# --- the ways in -----------------------------------------------------------------------------------

via_brew() {
  say "installing with Homebrew"
  if brew list --formula dmartsapp/tap/shint >/dev/null 2>&1; then
    run brew upgrade dmartsapp/tap/shint || true
  else
    run brew install dmartsapp/tap/shint
  fi
}

via_apt() {
  say "installing with apt, from the dmarts.app package repository"
  run $SUDO install -d -m 0755 /etc/apt/keyrings
  fetch_to_root "$PKG/dmarts.gpg" /etc/apt/keyrings/dmarts.gpg
  printf '  $ %s\n' "echo 'deb [signed-by=/etc/apt/keyrings/dmarts.gpg] $PKG/apt stable main' | ${SUDO:+$SUDO }tee /etc/apt/sources.list.d/dmarts.list"
  [ -n "$DRY_RUN" ] || echo "deb [signed-by=/etc/apt/keyrings/dmarts.gpg] $PKG/apt stable main" | $SUDO tee /etc/apt/sources.list.d/dmarts.list >/dev/null
  run $SUDO apt-get update -q
  run $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -q shint
}

via_dnf() {
  say "installing with dnf, from the dmarts.app package repository"
  fetch_to_root "$PKG/rpm/dmarts.repo" /etc/yum.repos.d/dmarts.repo
  # -y also trusts the repository's key, which dnf would otherwise ask about: its fingerprint is
  # on https://pkg.dmarts.app.
  run $SUDO dnf install -y -q shint
}

via_zypper() {
  say "installing with zypper, from the dmarts.app package repository"
  if ! $SUDO zypper --non-interactive lr dmarts >/dev/null 2>&1 </dev/null; then
    run $SUDO zypper --non-interactive --gpg-auto-import-keys addrepo --refresh "$PKG/rpm/dmarts.repo"
  fi
  run $SUDO zypper --non-interactive --gpg-auto-import-keys install shint
}

# fetch_to_root downloads a file to a place only root can write: into a temporary file, then
# moved there as root.
fetch_to_root() { # url destination
  printf '  $ %s\n' "download $1 to $2"
  [ -n "$DRY_RUN" ] && return 0
  fetch "$1" "$TMP/fetched" || die "could not download $1"
  $SUDO install -m 0644 "$TMP/fetched" "$2"
}

# pick_dir chooses where a binary goes: the folder asked for; for root /usr/local/bin; otherwise
# a folder on PATH this user can write to, in their home first (so shint works at once), then
# ~/.local/bin, put on PATH below. Termux has one, $PREFIX/bin.
pick_dir() {
  if [ -n "$DIR" ]; then echo "$DIR"; return; fi
  if [ "$GOOS" = android ] && [ -n "${PREFIX:-}" ] && [ -w "$PREFIX/bin" ]; then echo "$PREFIX/bin"; return; fi
  if is_root; then echo /usr/local/bin; return; fi
  for d in "$HOME/.local/bin" "$HOME/bin"; do
    case ":$PATH:" in *":$d:"*) [ -d "$d" ] && [ -w "$d" ] && { echo "$d"; return; } ;; esac
  done
  echo "$HOME/.local/bin"
}

via_binary() {
  file="shint.$GOOS.$GOARCH"
  if [ -n "$VERSION" ]; then base="$REPO/releases/download/$VERSION"; else base="$REPO/releases/latest/download"; fi
  dir=$(pick_dir)
  say "installing the release binary $file ($([ -n "$VERSION" ] && echo "$VERSION" || echo latest)) into $dir"
  printf '  $ %s\n' "download $base/$file and $file.sha256, and check its SHA-256"
  if [ -z "$DRY_RUN" ]; then
    fetch "$base/$file" "$TMP/$file" || die "could not download $base/$file"
    fetch "$base/$file.sha256" "$TMP/$file.sha256" || die "could not download $base/$file.sha256"
    want=$(hex64 "$(cat "$TMP/$file.sha256")")
    f_sum="$TMP/$file"
    got=$(sha256_of) || die "found no tool to compute a SHA-256 (sha256sum, shasum, sha256, digest, cksum or openssl)"
    [ -n "$want" ] && [ "$got" = "$want" ] || die "the SHA-256 of $file is $got, not $want as $file.sha256 says: not installed"
    say "SHA-256 checked: $got"
  fi
  if [ -w "$dir" ] || { [ ! -e "$dir" ] && mkdir -p "$dir" 2>/dev/null; } || [ -n "$DRY_RUN" ]; then
    run mkdir -p "$dir"
    run cp "$TMP/$file" "$dir/shint.new"
    run chmod 755 "$dir/shint.new"
    run mv -f "$dir/shint.new" "$dir/shint"
  else
    die "cannot write to $dir; choose another folder with --dir, or run as root"
  fi
  INSTALLED="$dir/shint"
  put_on_path "$dir"
  completions
}

# --- PATH and completions --------------------------------------------------------------------------

MARK="# shint: put on PATH by https://shint.dmarts.app/install.sh"

# put_on_path makes a folder that is not on PATH part of it for every new shell: one marked line
# in the startup file of the user's shell, written once. This shell's PATH cannot be changed from
# here, so the line to type is printed at the end.
put_on_path() {
  d="$1"
  case ":$PATH:" in *":$d:"*) return ;; esac
  case "$d" in "$HOME"/*) shown="\$HOME${d#"$HOME"}" ;; *) shown="$d" ;; esac
  NOW_LINE="export PATH=\"$shown:\$PATH\""
  posix_line="case \":\$PATH:\" in *\":$shown:\"*) ;; *) export PATH=\"$shown:\$PATH\" ;; esac $MARK"
  if [ -n "$NO_MODIFY_PATH" ]; then
    say "$d is not on PATH, and --no-modify-path leaves the startup files alone"
    return
  fi
  sh_name=$(basename "${SHELL:-sh}")
  case "$sh_name" in
    zsh) files="${ZDOTDIR:-$HOME}/.zshrc" ;;
    bash)
      if [ -f "$HOME/.bash_profile" ]; then files="$HOME/.bashrc $HOME/.bash_profile"; else files="$HOME/.bashrc $HOME/.profile"; fi ;;
    fish)
      f="${XDG_CONFIG_HOME:-$HOME/.config}/fish/conf.d/shint.fish"
      NOW_LINE="fish_add_path $d"
      say "adding $d to PATH for fish: $f"
      if [ -z "$DRY_RUN" ]; then
        mkdir -p "$(dirname "$f")"
        # shellcheck disable=SC2016 # $PATH is fish's, written literally
        printf '%s\ncontains %s $PATH; or set -gx PATH %s $PATH\n' "$MARK" "$d" "$d" > "$f"
      fi
      return ;;
    *) files="$HOME/.profile" ;;
  esac
  for f in $files; do
    if [ -f "$f" ] && has_text "$f" "$MARK"; then continue; fi
    say "adding $shown to PATH in $f"
    [ -n "$DRY_RUN" ] || printf '\n%s\n' "$posix_line" >> "$f"
  done
}

# completions: a package or Homebrew installs them; for a binary, the user's own bash and fish
# folders, which both load without any setup. zsh needs a line in .zshrc, which is only printed.
completions() {
  [ -z "$DRY_RUN" ] || return 0
  is_root && return 0
  [ "$GOOS" = android ] && return 0
  data="${XDG_DATA_HOME:-$HOME/.local/share}"
  conf="${XDG_CONFIG_HOME:-$HOME/.config}"
  if has bash && mkdir -p "$data/bash-completion/completions" 2>/dev/null; then
    "$INSTALLED" completion bash > "$data/bash-completion/completions/shint" 2>/dev/null || true
  fi
  if has fish && mkdir -p "$conf/fish/completions" 2>/dev/null; then
    "$INSTALLED" completion fish > "$conf/fish/completions/shint.fish" 2>/dev/null || true
  fi
}

# --- main -------------------------------------------------------------------------------------------

main() {
  METHOD="${SHINT_INSTALL_METHOD:-}"; VERSION="${SHINT_VERSION:-}"; DIR="${SHINT_INSTALL_DIR:-}"
  NO_MODIFY_PATH="${SHINT_NO_MODIFY_PATH:-}"; DRY_RUN="${SHINT_DRY_RUN:-}"
  [ "$NO_MODIFY_PATH" = 0 ] && NO_MODIFY_PATH=""
  [ "$DRY_RUN" = 0 ] && DRY_RUN=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --method) [ $# -ge 2 ] || die "--method needs brew, apt, dnf, zypper or binary"; METHOD="$2"; shift ;;
      --method=*) METHOD="${1#*=}" ;;
      --binary) METHOD=binary ;;
      --version) [ $# -ge 2 ] || die "--version needs a release, such as v4.6.0"; VERSION="$2"; shift ;;
      --version=*) VERSION="${1#*=}" ;;
      --dir) [ $# -ge 2 ] || die "--dir needs a folder"; DIR="$2"; shift ;;
      --dir=*) DIR="${1#*=}" ;;
      --no-modify-path) NO_MODIFY_PATH=1 ;;
      --dry-run) DRY_RUN=1 ;;
      -h|--help) usage; exit 0 ;;
      *) die "unknown option $1 (see --help)" ;;
    esac
    shift
  done
  case "$VERSION" in "") ;; v[0-9]*.[0-9]*.[0-9]*) ;; [0-9]*.[0-9]*.[0-9]*) VERSION="v$VERSION" ;; *) die "--version is a release such as v4.6.0, not $VERSION" ;; esac
  case "$METHOD" in ""|auto) METHOD="" ;; brew|apt|dnf|zypper|binary) ;; *) die "--method is brew, apt, dnf, zypper or binary, not $METHOD" ;; esac
  if [ -n "$DIR" ] || [ -n "$VERSION" ]; then
    [ -z "$METHOD" ] || [ "$METHOD" = binary ] || die "--dir and --version install the binary; leave out --method $METHOD"
    METHOD=binary
  fi
  case "$DIR" in ""|/*) ;; *) DIR="$(pwd)/$DIR" ;; esac

  GOOS=$(detect_os)
  case "$GOOS" in
    windows) die "this is Windows: download shint.windows.amd64.exe or shint.windows.arm64.exe instead - $DOCS#windows" ;;
    unknown:*) die "${GOOS#unknown:} is not a system shint is built for; see $DOCS" ;;
  esac
  GOARCH=$(detect_arch "$GOOS")
  case " $BINARIES " in
    *" $GOOS/$GOARCH "*) ;;
    *) die "there is no shint for $GOOS on ${GOARCH#unknown:}; the systems and processors it is built for are at $DOCS#download" ;;
  esac
  say "this is $GOOS/$GOARCH"

  SUDO=""
  if [ -z "$METHOD" ]; then
    METHOD=binary
    case "$GOOS" in
      darwin) has brew && METHOD=brew ;;
      linux)
        if has apt-get; then pm=apt-get; elif has dnf; then pm=dnf; elif has zypper; then pm=zypper; else pm=""; fi
        if [ -n "$pm" ] && can_sudo "$pm"; then
          METHOD=$pm; [ "$pm" = apt-get ] && METHOD=apt
        elif has brew && ! is_root; then METHOD=brew
        fi ;;
    esac
  fi
  case "$METHOD" in
    apt|dnf|zypper)
      [ "$GOOS" = linux ] || die "--method $METHOD is for Linux"
      SUDO=$(sudo_prefix) || die "--method $METHOD needs root, or sudo; --binary installs into your home instead"
      has "$([ "$METHOD" = apt ] && echo apt-get || echo "$METHOD")" || die "this system has no $METHOD" ;;
    brew)
      has brew || die "this system has no Homebrew (brew)"
      is_root && die "Homebrew does not run as root; run this as yourself" ;;
  esac

  TMP=$(mktemp -d 2>/dev/null || mktemp -d -t shint 2>/dev/null) || {
    TMP="${TMPDIR:-/tmp}/shint-install.$$"; (umask 077 && mkdir "$TMP") || die "could not make a temporary folder"; }
  trap 'rm -rf "$TMP"' EXIT
  trap 'rm -rf "$TMP"; exit 130' INT TERM
  INSTALLED=""; NOW_LINE=""

  case "$METHOD" in
    brew) via_brew ;;
    apt) via_apt ;;
    dnf) via_dnf ;;
    zypper) via_zypper ;;
    binary) via_binary ;;
  esac

  if [ -n "$DRY_RUN" ]; then say "dry run: nothing was changed"; return 0; fi
  [ -n "$INSTALLED" ] || INSTALLED=$(command -v shint 2>/dev/null) || die "shint was installed, but is not on PATH"
  say "installed: $("$INSTALLED" --version 2>&1 | head -n 1)"

  # Another shint earlier on PATH would be the one that runs.
  first=$(command -v shint 2>/dev/null || true)
  if [ -n "$first" ] && [ "$first" != "$INSTALLED" ] && [ -z "$NOW_LINE" ]; then
    warn "another shint comes first on PATH: $first - remove it, or put $(dirname "$INSTALLED") before it"
  fi
  if [ -n "$NOW_LINE" ]; then
    say "new terminals find shint; in this one, first run:"
    printf '\n    %s\n\n' "$NOW_LINE"
  else
    say "run: shint --help"
  fi
}

main "$@"
