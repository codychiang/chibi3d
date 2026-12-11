@echo off
rem Chibi3D Studio launcher: text / random -> chibi concept images -> 3D print model (STL / 3MF).
rem Runs web_app\main.py with the system Python (standard library only); the AI work runs in the venv
rem chosen inside the app (shared with imgTo3d).
rem   start.bat          open the app (no console window)
rem   start.bat debug    run with a console window to see errors
rem NOTE: keep this file pure ASCII. cmd misreads UTF-8 batch files that contain Chinese text.
setlocal
cd /d "%~dp0"

if not exist "%~dp0web_app\main.py" (
    echo web_app\main.py not found. Is this the chibi3d folder?
    pause
    exit /b 1
)
rem The 3D step uses imgTo3d\core\img2print.py: the imgTo3d folder must sit next to chibi3d.
if not exist "%~dp0..\imgTo3d\core\img2print.py" (
    echo imgTo3d was not found next to this folder:
    echo   expected %~dp0..\imgTo3d\core\img2print.py
    echo Put the chibi3d and imgTo3d folders in the same parent folder.
    pause
    exit /b 1
)

rem Find Python: PATH first, then the usual install folders.
set "PY="
set "PYW="
where py >nul 2>nul && set "PY=py -3"
where pyw >nul 2>nul && set "PYW=pyw -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PYW where pythonw >nul 2>nul && set "PYW=pythonw"
if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\Launcher\pyw.exe" set "PYW="%LOCALAPPDATA%\Programs\Python\Launcher\pyw.exe" -3"
if not defined PYW for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\pythonw.exe" set "PYW="%%D\pythonw.exe""
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""

if /i "%~1"=="debug" goto debug

if defined PYW (
    start "" %PYW% "%~dp0web_app\main.py"
    exit /b 0
)
if defined PY (
    start "" /min %PY% "%~dp0web_app\main.py"
    exit /b 0
)
goto nopython

:debug
if not defined PY goto nopython
echo Chibi3D Studio (debug): close this window to stop the app.
%PY% "%~dp0web_app\main.py"
echo.
echo The app exited with code %errorlevel%.
pause
exit /b %errorlevel%

:nopython
echo Python was not found, so Chibi3D Studio cannot start.
echo Install Python 3 (tick "Add python.exe to PATH"): https://www.python.org/downloads/
pause
exit /b 1
