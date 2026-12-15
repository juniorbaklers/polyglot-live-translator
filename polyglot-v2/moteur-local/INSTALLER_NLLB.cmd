@echo off
rem Installe NLLB-200 (traduction 200 langues, environ 620 Mo). Internet necessaire une fois.
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_nllb.py
pause
