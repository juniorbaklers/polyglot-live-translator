@echo off
rem GUELAGLOU : refait documentation\06-REFERENCE-CODE.md a partir du code (aucun fichier de code n est modifie).
chcp 65001 >nul
cd /d "%~dp0"
if exist "..\moteur-local\.venv\Scripts\python.exe" (
  "..\moteur-local\.venv\Scripts\python.exe" generer_reference.py
) else (
  py -3.11 generer_reference.py
)
pause
