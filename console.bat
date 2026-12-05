@echo off
rem Console de mise a jour de l observatoire : double-cliquer pour l ouvrir dans le navigateur.
rem Fermer cette fenetre arrete la console.
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
where python >nul 2>nul || (echo Python est introuvable : installer Python 3.12 puis relancer. & pause & exit /b 1)
python scripts\console.py %*
if errorlevel 1 pause
