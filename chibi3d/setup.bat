@echo off
rem Chibi3D Studio first-time setup: make sure Python 3 is installed, then start the app.
rem The app itself then creates the AI environment (venv) and downloads models on first use
rem (first-run wizard; "Environment" -> "Create / Repair").
rem If Python is missing, offers to install Python 3.12 for the current user with winget (no admin needed).
rem NOTE: keep this file pure ASCII. cmd misreads UTF-8 batch files that contain Chinese text.
setlocal
cd /d "%~dp0"

call :findpy
if defined PY goto ready

echo Python 3 was not found on this computer.
where winget >nul 2>nul
if errorlevel 1 goto manual
echo.
choice /c YN /m "Install Python 3.12 now with winget (about 30 MB, current user only)"
if errorlevel 2 goto manual
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
rem winget updates PATH for new windows only: look in the default install folder directly.
call :findpy
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
if not defined PY goto manual

:ready
echo Python found: %PY%
%PY% -c "import sys; assert sys.version_info >= (3, 10)" 2>nul
if errorlevel 1 (
    echo This Python is too old. Chibi3D Studio needs Python 3.10 or newer.
    goto manual
)
%PY% -c "import tkinter" 2>nul
if errorlevel 1 (
    echo Note: this Python has no tkinter, so folder pickers will not open.
    echo Reinstall Python from python.org with "tcl/tk and IDLE" ticked if you need them.
)
echo Starting Chibi3D Studio...
call "%~dp0start.bat"
exit /b 0

:manual
echo.
echo Please install Python 3.12 from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH"), then run setup.bat again.
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:findpy
set "PY="
where py >nul 2>nul && py -3 -c "pass" >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && python -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>nul && set "PY=python"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""
exit /b 0
