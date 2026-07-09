@echo off
REM ============================================================
REM  ImageGenPrompt launcher
REM ============================================================
setlocal

REM Run from the folder this .bat lives in (so models/ etc. resolve).
cd /d "%~dp0"

REM Python interpreter that has the app's dependencies installed.
set "PY=C:\Users\eddy\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo Starting ImageGenPrompt...
"%PY%" main.py

REM Keep the window open if the app exits with an error so you can read it.
if errorlevel 1 (
    echo.
    echo The program exited with an error ^(code %errorlevel%^).
    pause
)

endlocal
