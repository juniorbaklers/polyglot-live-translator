@echo off
rem Phase 4 bis : Chatterbox Multilingual (licence MIT), voix d origine plus naturelle avec une carte NVIDIA.
rem Environnement separe .venv-chatterbox, environ 5 a 6 Go. Internet une fois.
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_chatterbox.py
pause
