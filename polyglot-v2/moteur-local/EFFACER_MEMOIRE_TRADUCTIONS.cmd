@echo off
rem Vide la memoire des traductions (les pages seront retraduites).
cd /d "%~dp0"
".venv\Scripts\python.exe" memoire_traductions.py --effacer
pause
