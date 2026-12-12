@echo off
rem Double-click to open comic69 in your browser.
rem First run installs comic69 into a private folder (.venv) next to this file.
setlocal
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (where python >nul 2>nul && set PY=python)
if not defined PY (
  echo Python is not installed. Install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during setup, then double-click this file again.
  start https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Setting up comic69 for the first time, this takes a minute...
  %PY% -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip >nul 2>nul
".venv\Scripts\python.exe" -m pip install --quiet -e . || goto fail
".venv\Scripts\python.exe" -m comic69 ui
pause
exit /b 0
:fail
echo Something went wrong while installing comic69. See the messages above.
pause
exit /b 1
