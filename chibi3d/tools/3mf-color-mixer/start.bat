@echo off
rem Opens the "3MF color mixer" uploader app: app\uploader.pyw (system Python only, no packages).
rem In the app: see which web files changed vs. the online page, preview locally, upload to claude.ai.
rem NOTE: keep this file pure ASCII. cmd misreads UTF-8 batch files that contain Chinese text.
cd /d "%~dp0"

rem Find a windowless Python (pyw / pythonw): PATH first, then the usual install folders.
set "PYW="
where pyw >nul 2>nul && set "PYW=pyw"
if not defined PYW where pythonw >nul 2>nul && set "PYW=pythonw"
if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\Launcher\pyw.exe" set "PYW=%LOCALAPPDATA%\Programs\Python\Launcher\pyw.exe"
if not defined PYW for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\pythonw.exe" set "PYW=%%D\pythonw.exe"

if defined PYW (
    start "" "%PYW%" "%~dp0app\uploader.pyw"
    exit /b
)

echo Python was not found, so the app cannot start.
echo Install Python: https://www.python.org/downloads/
echo Opening the web page directly instead (web\index.html): color editing works, uploading does not.
start "" "%~dp0web\index.html"
pause
