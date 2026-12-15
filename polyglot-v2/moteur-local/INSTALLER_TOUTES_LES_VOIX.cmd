@echo off
rem Installe une voix locale pour chaque langue (Piper + Meta MMS). Internet necessaire une fois.
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_voix_toutes.py
pause
