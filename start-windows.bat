@echo off
rem comic69 launcher for Windows. Double-click it.
rem Every start it updates comic69 to the newest version from GitHub, so you never download it again.
rem Your comics and settings live in %USERPROFILE%\comic69 and are never touched by updates.
setlocal
set "SOURCE=https://github.com/arkclennox/comic69/archive/refs/heads/main.zip"
if defined COMIC69_SOURCE set "SOURCE=%COMIC69_SOURCE%"
set "HOMEDIR=%USERPROFILE%\comic69"
if defined COMIC69_HOME set "HOMEDIR=%COMIC69_HOME%"
set "APP=%HOMEDIR%\.app"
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
if not exist "%HOMEDIR%" mkdir "%HOMEDIR%"
if not exist "%APP%\Scripts\python.exe" (
  echo Setting up comic69 for the first time, 1-3 minutes...
  %PY% -m venv "%APP%" || goto fail
  "%APP%\Scripts\python.exe" -m pip install --no-cache-dir --disable-pip-version-check "comic69 @ %SOURCE%" || goto fail
) else (
  echo Checking for updates...
  "%APP%\Scripts\python.exe" -m pip install --no-cache-dir --disable-pip-version-check -q --force-reinstall --no-deps "comic69 @ %SOURCE%" && "%APP%\Scripts\python.exe" -m pip install --no-cache-dir --disable-pip-version-check -q "comic69 @ %SOURCE%" >nul 2>nul || echo Could not update (offline?). Starting the version you already have.
)
echo comic69 is starting. Your browser will open; keep this window open while you work.
"%APP%\Scripts\python.exe" -m comic69 ui --dir "%HOMEDIR%"
pause
exit /b 0
:fail
echo Something went wrong while installing comic69. See the messages above.
pause
exit /b 1
