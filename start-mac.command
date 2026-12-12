#!/bin/bash
# Double-click to open comic69 in your browser (macOS). Also works on Linux: ./start-mac.command
# First run installs comic69 into a private folder (.venv) next to this file.
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Get it from https://www.python.org/downloads/ and run this again."
  open "https://www.python.org/downloads/" 2>/dev/null || xdg-open "https://www.python.org/downloads/" 2>/dev/null
  read -r -p "Press Enter to close."
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "Setting up comic69 for the first time, this takes a minute..."
  python3 -m venv .venv || { read -r -p "Setup failed. Press Enter to close."; exit 1; }
fi
.venv/bin/python -m pip install --quiet --upgrade pip >/dev/null 2>&1
.venv/bin/python -m pip install --quiet -e . || { read -r -p "Install failed. Press Enter to close."; exit 1; }
exec .venv/bin/python -m comic69 ui
