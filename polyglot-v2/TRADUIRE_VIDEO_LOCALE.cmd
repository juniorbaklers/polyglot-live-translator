@echo off
chcp 65001 >nul
title Polyglot - video locale
rem Glissez une video sur ce fichier, ou double-cliquez pour ouvrir le dossier Videos.
py -3.11 "%~dp0video_locale.py" %1
if errorlevel 1 pause
