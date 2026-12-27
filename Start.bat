@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install websockets==16.0 mss==10.1.0 Pillow==12.2.0 vgamepad==0.1.0
if errorlevel 1 goto end
.venv\Scripts\python.exe host.py %*
:end
pause
