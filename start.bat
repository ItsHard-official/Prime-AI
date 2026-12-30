@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" prime_ai.pyw
    exit /b 0
)
set "PY=py"
py -3.13 --version >nul 2>nul
if not errorlevel 1 set "PY=py -3.13"
%PY% --version >nul 2>nul
if errorlevel 1 goto missing
set "PYW=%PY:py=pyw%"
start "" %PYW% prime_ai.pyw
exit /b 0
:missing
echo Python was not found.
echo Install Python 3.13 from https://www.python.org/downloads/windows/ and try again.
pause
exit /b 1
