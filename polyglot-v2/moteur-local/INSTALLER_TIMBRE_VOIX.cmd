@echo off
rem Phase 4 : garder la voix d origine au doublage (OpenVoice V2, licence MIT, environ 35 Mo). Internet une fois.
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_timbre_voix.py
pause
