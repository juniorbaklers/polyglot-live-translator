@echo off
rem Phase 3 : reconnaissance des personnes qui parlent (sherpa-onnx Apache-2.0, pyannote MIT, WeSpeaker CC BY 4.0, environ 40 Mo). Internet une fois.
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_locuteurs.py
pause
