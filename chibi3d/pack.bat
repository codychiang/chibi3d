@echo off
rem Opens the Chibi3D packaging tool (developer only, not included in releases). Pure ASCII.
where pyw >nul 2>nul && (start "" pyw -3 "%~dp0tools\packager.pyw" & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0tools\packager.pyw" & exit /b 0)
echo Python 3 was not found.
pause
