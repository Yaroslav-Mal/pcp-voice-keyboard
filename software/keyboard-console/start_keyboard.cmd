@echo off
setlocal
python --version >nul 2>&1
if errorlevel 1 (
    py -3 "%~dp0keyboard_console.py" %*
) else (
    python "%~dp0keyboard_console.py" %*
)
set "keyboard_status=%errorlevel%"
if not "%keyboard_status%"=="0" pause
exit /b %keyboard_status%
