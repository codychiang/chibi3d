@echo off
rem Chibi3D Direct. Runs with the system Python (standard library only).
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 "%~dp0main.py" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0main.py" & exit /b)
echo Python not found. Please install Python 3 from https://www.python.org/
pause
