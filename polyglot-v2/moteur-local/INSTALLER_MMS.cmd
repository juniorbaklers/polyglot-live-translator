@echo off
rem Installe Meta MMS (reconnaissance de 11 langues africaines, environ 4 Go). Internet necessaire une fois.
cd /d "%~dp0"
".venv\Scripts\python.exe" installer_mms.py
pause
