@echo off
rem Start Chibi3D Studio from Antigravity, so the app can use Antigravity's built-in
rem Nano Banana image engine (no API key needed).
rem
rem How to use: open this folder in Antigravity and ask its agent:
rem     run chibi3d\antigravity_start.bat
rem (or run it in Antigravity's own terminal).
rem
rem Antigravity gives the commands it runs two environment variables,
rem ANTIGRAVITY_LS_ADDRESS and ANTIGRAVITY_CSRF_TOKEN. start.bat passes them on to the app.
rem If the app is already running in the background, the new values are handed to it,
rem so the running app gets connected too.
rem NOTE: keep this file pure ASCII. cmd misreads UTF-8 batch files that contain Chinese text.
setlocal
cd /d "%~dp0"

if not defined ANTIGRAVITY_LS_ADDRESS goto notag
if not defined ANTIGRAVITY_CSRF_TOKEN goto notag

rem The app keeps running after this script ends. Started with "start" it would inherit
rem Antigravity's output pipe and the agent would wait forever for the command to end, so it is
rem started through PowerShell Start-Process instead, which does not pass that pipe on.
rem The environment (with the Antigravity values) is still passed to the app.
rem Minimized, not hidden: if start.bat cannot find Python it shows a message and waits.
set "CHIBI_START=%~dp0start.bat"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:ComSpec -ArgumentList '/c', ('\"' + $env:CHIBI_START + '\"') -WindowStyle Minimized" <nul >nul 2>&1
if errorlevel 1 (
    echo Chibi3D Studio could not start. Run "start.bat debug" in this folder to see why.
    exit /b 1
)
echo Chibi3D Studio started with the Antigravity connection.
echo The app window opens in a few seconds. In the app, pick the Antigravity engine card.
exit /b 0

:notag
echo This was not started from Antigravity, so the Antigravity connection is missing.
echo.
echo To connect: open this folder in Antigravity and ask its agent:
echo     run chibi3d\antigravity_start.bat
echo.
echo Without Antigravity the app still works with the other engines
echo (local, Gemini key, FLUX / TRELLIS with a Hugging Face token).
echo.
choice /c YN /m "Start Chibi3D Studio without Antigravity now"
if errorlevel 2 exit /b 1
call "%~dp0start.bat" %*
exit /b %errorlevel%
