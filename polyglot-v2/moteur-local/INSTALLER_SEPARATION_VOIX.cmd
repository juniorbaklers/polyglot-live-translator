@echo off
rem Installe la separation voix / musique (Demucs de Meta, licence MIT, environ 80 Mo). Internet une fois.
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_separation_voix.py
pause
