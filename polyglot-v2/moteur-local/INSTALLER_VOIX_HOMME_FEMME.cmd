@echo off
rem Ajoute les voix d'homme / de femme manquantes (voix Piper). Internet une fois.
rem Francais, voix d'homme : fr_FR-upmc-medium, locuteur Pierre, licence CC BY-SA 4.0 (environ 75 Mo).
cd /d "%~dp0"
echo Voix d'homme francaise : Piper fr_FR-upmc-medium (Pierre), licence CC BY-SA 4.0.
".venv\Scripts\python.exe" installer_voix_homme_femme.py
pause
