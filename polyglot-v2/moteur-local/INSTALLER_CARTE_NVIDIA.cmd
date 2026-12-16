@echo off
rem Utilise la carte NVIDIA pour Meta MMS (torch CUDA, environ 2,5 Go). Internet necessaire une fois.
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_torch_cuda.py
pause
