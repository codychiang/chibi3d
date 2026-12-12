@echo off
rem Chibi3D Direct: double-click to open. Runs web_app\main.py with the system Python (standard library only).
cd /d "%~dp0web_app"
where pyw >nul 2>nul && (start "" pyw -3 "%~dp0web_app\main.py" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0web_app\main.py" & exit /b)
where python >nul 2>nul && (start "" python "%~dp0web_app\main.py" & exit /b)
echo Python not found. Please install Python 3 from https://www.python.org/
pause
