@echo off
setlocal
cd /d "%~dp0"
set "POLYGLOT_PYTHON="
if exist ".venv-leger\Scripts\python.exe" set "POLYGLOT_PYTHON=.venv-leger\Scripts\python.exe"
if not defined POLYGLOT_PYTHON if exist ".venv\Scripts\python.exe" set "POLYGLOT_PYTHON=.venv\Scripts\python.exe"
if not defined POLYGLOT_PYTHON (
  echo Ouvrez INSTALLER_POLYGLOT.vbs pour installer ou reparer ce dossier.
  pause
  exit /b 1
)
"%POLYGLOT_PYTHON%" runtime_tools.py run --precision
pause
