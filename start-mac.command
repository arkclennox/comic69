#!/bin/bash
# Double-click to open comic69 in your browser (macOS). Also works on Linux: ./start-mac.command
# First run installs comic69 into a private folder (.venv) next to this file.
cd "$(dirname "$0")" || exit 1

need_python() {
  echo
  echo "Python 3 is needed. Install it from https://www.python.org/downloads/ (the big yellow button),"
  echo "then run this file again."
  open "https://www.python.org/downloads/" 2>/dev/null || xdg-open "https://www.python.org/downloads/" 2>/dev/null
  read -r -p "Press Enter to close."
  exit 1
}

# Prefer a real Python (python.org or Homebrew) over Apple's /usr/bin/python3 stub, which only
# works after the Xcode Command Line Tools are installed and otherwise waits on a hidden dialog.
PY=""
for c in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -z "$PY" ] && need_python
if [ "$(uname)" = "Darwin" ] && [ "$(command -v "$PY")" = "/usr/bin/python3" ] && ! xcode-select -p >/dev/null 2>&1; then
  echo "macOS has no real Python yet (only a placeholder that asks to install developer tools)."
  need_python
fi

if [ ! -x .venv/bin/python ]; then
  echo "Setting up comic69 for the first time (1-3 minutes)..."
  echo "Step 1/2: creating a private Python folder with $("$PY" --version 2>&1)"
  "$PY" -m venv .venv || { read -r -p "Setup failed. Press Enter to close."; exit 1; }
fi
echo "Step 2/2: installing or updating comic69 and its parts (Pillow, PyYAML, requests)..."
.venv/bin/python -m pip install --disable-pip-version-check -e . \
  || { read -r -p "Install failed (see above). Press Enter to close."; exit 1; }
echo "Starting comic69. Your browser will open; keep this window open while you work."
exec .venv/bin/python -m comic69 ui
