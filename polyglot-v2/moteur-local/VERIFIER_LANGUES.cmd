@echo off
rem GUELAGLOU : verifie que NLLB-200 traduit chacune des 202 langues (rapport : verification-langues.txt)
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" verifier_langues.py
) else (
  py -3.11 verifier_langues.py
)
pause
