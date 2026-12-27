@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "VENV_PY=.venv\Scripts\python.exe"
set "CHECK=import sys; sys.exit(0 if sys.maxsize > 2**32 and (3,11) <= sys.version_info[:2] <= (3,14) else 1)"

if exist "%VENV_PY%" (
    "%VENV_PY%" -c "%CHECK%" >nul 2>&1
    if not errorlevel 1 goto dependencies
)

for %%V in (3.12 3.13 3.11 3.14) do (
    py -%%V -c "%CHECK%" >nul 2>&1
    if not errorlevel 1 (
        set "RUNTIME=py -%%V"
        goto create
    )
)
python -c "%CHECK%" >nul 2>&1
if not errorlevel 1 (
    set "RUNTIME=python"
    goto create
)

echo Deck-U needs 64-bit Python 3.11 through 3.14.
echo Run this in PowerShell:
echo   winget install --exact --id Python.Python.3.12 --scope user
echo Then reopen PowerShell in the Deck-U folder and run .\Start.bat
goto failed

:create
echo Creating the Deck-U environment using %RUNTIME% ...
%RUNTIME% -m venv .venv
if errorlevel 1 goto failed
if not exist "%VENV_PY%" goto failed

:dependencies
"%VENV_PY%" -m pip install websockets==16.0 mss==10.1.0 Pillow==12.2.0 cryptography==46.0.5
if errorlevel 1 goto failed
for %%A in (%*) do if /i "%%~A"=="--demo" goto legacy
"%VENV_PY%" -m pip install vgamepad==0.1.0
if errorlevel 1 goto failed

if "%~1"=="" (
    "%VENV_PY%" desktop.py
    if errorlevel 1 goto failed
    exit /b 0
)
echo Running legacy unencrypted display host for command-line options.
:legacy
"%VENV_PY%" host.py %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo Deck-U could not start. Check the message above.
pause
exit /b 1
