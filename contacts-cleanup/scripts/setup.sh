#!/usr/bin/env bash
# setup.sh - create the contacts-cleanup workspace, its Python venv, initial state, and check Contacts access. Safe to re-run.
#
#   setup.sh [--workspace DIR] [--with-telegram [--telegram-accounts main,work]] [--skip-permission-check]
#
# Workspace default: ~/ContactsCleanup. Venv: <workspace>/.venv with `phonenumbers` (+ `telethon qrcode` with --with-telegram).
# --with-telegram also writes "<workspace>/Telegram login.command", a double-clickable file that logs in the listed accounts
# (default: main) so the user never pastes a command (re-create it with telegram/make_login_command.py when the account list changes).
set -u
WS="$HOME/ContactsCleanup"; WITH_TG=0; CHECK_PERM=1; TG_ACCTS="main"
while [ $# -gt 0 ]; do
  case "$1" in
    --workspace) WS="$2"; shift 2 ;;
    --workspace=*) WS="${1#*=}"; shift ;;
    --with-telegram) WITH_TG=1; shift ;;
    --telegram-accounts) TG_ACCTS="$2"; shift 2 ;;
    --telegram-accounts=*) TG_ACCTS="${1#*=}"; shift ;;
    --skip-permission-check) CHECK_PERM=0; shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
case "$WS" in "~"*) WS="$HOME${WS#\~}" ;; esac
HERE="$(cd "$(dirname "$0")" && pwd)"
ok()   { printf '  [ok]   %s\n' "$*"; }
warn() { printf '  [warn] %s\n' "$*"; }
bad()  { printf '  [FAIL] %s\n' "$*"; }
echo "contacts-cleanup setup"
FAIL=0

# 1. macOS
if [ "$(uname -s)" = "Darwin" ]; then ok "macOS $(sw_vers -productVersion 2>/dev/null)"; else bad "this skill drives macOS Contacts.app - it needs a Mac"; exit 1; fi

# 2. python
PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then bad "python3 not found (install with: brew install python)"; exit 1; fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)'; then bad "python3 $("$PY" -V 2>&1) is too old (need 3.9+)"; exit 1; fi
ok "python $("$PY" -V 2>&1 | awk '{print $2}')"

# 3. workspace
mkdir -p "$WS"/{snapshot,backup,decks,reviews,galleries,decisions,events,ops,journal,media,sources}
mkdir -p "$WS/telegram" && chmod 700 "$WS/telegram"
chmod 700 "$WS"   # the whole address book (backup, snapshots, journal) lives here: owner only
ok "workspace $WS"

# 4. venv + packages (idempotent)
if [ ! -x "$WS/.venv/bin/python" ]; then
  if "$PY" -m venv "$WS/.venv" >/dev/null 2>&1; then ok "created venv"; else bad "could not create the venv"; exit 1; fi
else ok "venv exists"; fi
VPY="$WS/.venv/bin/python"
PKGS="phonenumbers"; [ "$WITH_TG" = 1 ] && PKGS="$PKGS telethon qrcode"
if "$VPY" - <<PYEOF >/dev/null 2>&1
import importlib, sys
for m in "$PKGS".split():
    importlib.import_module({"qrcode": "qrcode"}.get(m, m))
PYEOF
then ok "packages already installed ($PKGS)"
else
  if "$VPY" -m pip install --quiet --disable-pip-version-check $PKGS >"$WS/.setup-pip.log" 2>&1; then ok "installed $PKGS"
  else bad "pip install failed (offline?) - see $WS/.setup-pip.log"; FAIL=1; fi
fi

# 4b. Telegram: the double-clickable login file (only when the packages are there)
if [ "$WITH_TG" = 1 ] && [ $FAIL -eq 0 ]; then
  if CMD_OUT="$("$VPY" "$HERE/telegram/make_login_command.py" --workspace "$WS" --accounts "$TG_ACCTS" --python "$VPY" 2>&1)"; then
    ok "Telegram login file: $WS/Telegram login.command (accounts: $TG_ACCTS)"
  else warn "could not write the Telegram login file: $CMD_OUT"; fi
fi

# 5. state.json
if [ -f "$WS/state.json" ]; then ok "state.json exists"; else "$VPY" "$HERE/state.py" init --workspace "$WS" && ok "state.json created"; fi

# 6. Contacts automation permission (harmless count; the first run shows a macOS prompt - click OK)
if [ "$CHECK_PERM" = 1 ]; then
  echo "  ...checking access to Contacts (a macOS permission prompt may appear - click OK)"
  OUT="$(osascript -l JavaScript -e 'Application("Contacts").people.length' 2>&1)"; RC=$?
  if [ $RC -eq 0 ] && printf '%s' "$OUT" | grep -qE '^[0-9]+$'; then
    ok "Contacts reachable: $OUT people"
  elif printf '%s' "$OUT" | grep -qE -- '-1743|Not authorized'; then
    TERM_NAME="the app you are running this from (Terminal, iTerm, Claude, ...)"
    case "${__CFBundleIdentifier:-}" in com.apple.Terminal) TERM_NAME="Terminal";; com.googlecode.iterm2) TERM_NAME="iTerm";; esac
    bad "macOS blocked access to Contacts"
    echo "         Fix: System Settings -> Privacy & Security -> Automation -> allow $TERM_NAME to control Contacts"
    echo "         then re-run setup.sh"
    FAIL=1
  else
    bad "could not talk to Contacts: $OUT"; FAIL=1
  fi
fi

echo
if [ $FAIL -eq 0 ]; then
  echo "Ready. Workspace: $WS"
  echo "Run the engine with: $VPY $HERE/contacts/backup.py --workspace $WS"
  exit 0
else
  echo "Setup finished with problems (see above). Fix them and re-run: $0 --workspace $WS"
  exit 1
fi
