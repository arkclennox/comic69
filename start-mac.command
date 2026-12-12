#!/bin/bash
# comic69 launcher for macOS (also works on Linux). Double-click it, or run: bash start-mac.command
# Every start it updates comic69 to the newest version from GitHub, so you never download it again.
# Your comics and settings live in ~/comic69 and are never touched by updates.
SOURCE="${COMIC69_SOURCE:-https://github.com/arkclennox/comic69/archive/refs/heads/main.zip}"
HOME_DIR="${COMIC69_HOME:-$HOME/comic69}"
APP="$HOME_DIR/.app"

need_python() {
  echo
  echo "Python 3 is needed. Install it from https://www.python.org/downloads/ (the big yellow button),"
  echo "then run this again."
  open "https://www.python.org/downloads/" 2>/dev/null || xdg-open "https://www.python.org/downloads/" 2>/dev/null
  read -r -p "Press Enter to close."
  exit 1
}

# Prefer a real Python (python.org or Homebrew) over Apple's /usr/bin/python3 placeholder,
# which only works after the Xcode developer tools are installed and otherwise waits on a hidden dialog.
PY=""
for c in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -z "$PY" ] && need_python
if [ "$(uname)" = "Darwin" ] && [ "$(command -v "$PY")" = "/usr/bin/python3" ] && ! xcode-select -p >/dev/null 2>&1; then
  echo "macOS has no real Python yet (only a placeholder that asks to install developer tools)."
  need_python
fi

mkdir -p "$HOME_DIR"
if [ ! -x "$APP/bin/python" ]; then
  echo "Setting up comic69 for the first time (1-3 minutes)..."
  "$PY" -m venv "$APP" || { read -r -p "Setup failed. Press Enter to close."; exit 1; }
  "$APP/bin/python" -m pip install --no-cache-dir --disable-pip-version-check "comic69 @ $SOURCE" \
    || { read -r -p "Install failed (see above). Press Enter to close."; exit 1; }
else
  echo "Checking for updates..."
  if "$APP/bin/python" -m pip install --no-cache-dir --disable-pip-version-check -q --force-reinstall --no-deps "comic69 @ $SOURCE"; then
    "$APP/bin/python" -m pip install --no-cache-dir --disable-pip-version-check -q "comic69 @ $SOURCE" >/dev/null 2>&1
  else
    echo "Could not update (offline?). Starting the version you already have."
  fi
fi
echo "comic69 $("$APP/bin/python" -m comic69 --version 2>/dev/null | cut -d' ' -f2) is starting. Your browser will open; keep this window open while you work."
exec "$APP/bin/python" -m comic69 ui --dir "$HOME_DIR"
