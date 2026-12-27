[Setup]
AppName=Deck-U
AppVersion=0.3.0
AppPublisher=Deck-U
DefaultDirName={localappdata}\Programs\Deck-U
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=yes
DisableReadyPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=out
OutputBaseFilename=Deck-U-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Files]
Source: "dist\Deck-U\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "Native-Setup.md"; DestDir: "{app}"
Source: "driver.ps1"; DestDir: "{app}"

[Icons]
Name: "{userdesktop}\Deck-U Host"; Filename: "{app}\Deck-U.exe"
Name: "{userprograms}\Deck-U Host"; Filename: "{app}\Deck-U.exe"

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -File ""{app}\driver.ps1"""; Description: "Download and open the signed ViGEmBus driver installer (retired, required for gamepad input)"; Flags: postinstall skipifsilent waituntilterminated; Check: NeedDriver
Filename: "{app}\Deck-U.exe"; Description: "Launch Deck-U"; Flags: nowait postinstall skipifsilent

[Code]
function NeedDriver: Boolean;
begin
  Result := not RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;
