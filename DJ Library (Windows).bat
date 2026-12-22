@echo off
rem DJ Library on Windows: double-click this file.
rem Needs Python 3.11+ from python.org (tick "Add python.exe to PATH" when installing).
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)
%PY% -c "import pyrekordbox, mutagen" >nul 2>nul || %PY% -m pip install --user -r requirements.txt
start "DJ Library" /min %PY% app.py
