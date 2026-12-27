@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "APP=%LOCALAPPDATA%\Deck-U"
if not exist "%APP%" mkdir "%APP%"
for %%F in (host.py pairing.py desktop.py) do copy /Y "%%F" "%APP%\%%F" || exit /b 1
copy /Y Start.bat "%APP%\Start.bat" || exit /b 1
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut(($w.SpecialFolders.Item('Desktop')+'\Deck-U Host.lnk')); $s.TargetPath=$env:APP+'\Start.bat'; $s.WorkingDirectory=$env:APP; $s.Save()"
call "%APP%\Start.bat"
