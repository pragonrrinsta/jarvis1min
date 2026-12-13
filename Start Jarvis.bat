@echo off
setlocal
cd /d "%~dp0"
title Jarvis

rem ---- 1. Find Python ----
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto no_python

rem ---- 2. Ask for the Gemini API key (first run only) ----
if exist ".env" goto have_key
echo.
echo  Get a free key at: https://aistudio.google.com/apikey
echo.
set "KEY="
set /p "KEY=Paste your Gemini API key and press Enter: "
if "%KEY%"=="" goto no_key
>".env" echo GEMINI_API_KEY=%KEY%
echo  Key saved.
:have_key

rem ---- 3. One-time setup ----
if not exist ".venv\Scripts\python.exe" (
  echo  Setting up, please wait...
  %PY% -m venv .venv || goto fail
)
if exist ".venv\installed.flag" goto run
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto fail
echo ok>".venv\installed.flag"

rem ---- 4. Start Jarvis ----
:run
echo.
echo  Jarvis is running at http://127.0.0.1:8765  (close this window to stop)
echo.
".venv\Scripts\python.exe" run.py
pause
exit /b 0

:no_python
echo  Python was not found. Install it from https://python.org
echo  and tick "Add Python to PATH" during setup.
pause
exit /b 1

:no_key
echo  No key entered. Run this file again.
pause
exit /b 1

:fail
echo  Setup failed. Check your internet connection and try again.
pause
exit /b 1
