@echo off
rem Installe les voix Kokoro (doublage tres naturel : en fr es it pt hi ja zh). Internet une fois.
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_kokoro.py
pause
