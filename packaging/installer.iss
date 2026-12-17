; Inno Setup script for HomePod Link. Build with packaging\build.ps1.
; Per-user install: no admin rights needed (settings and autostart are per-user anyway).

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppName "HomePod Link"
#define AppExe "HomePodLink.exe"

[Setup]
AppId={{7E3B5C2A-9F41-4D6B-A8E2-3C1D5F0B9A47}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=autonuk
AppPublisherURL=https://github.com/manoonpan/homepod-link
AppSupportURL=https://github.com/manoonpan/homepod-link/issues
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=HomePodLink-Setup-{#AppVersion}
SetupIconFile=build\homepod-link.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Same mutex the tray app holds: setup asks the user to quit it instead of
; killing it (a kill would leave the PC speakers muted).
AppMutex=HomePodLinkTray
CloseApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "Start {#AppName} when I sign in to Windows"; GroupDescription: "Startup:"

[InstallDelete]
; Clear old bundled libraries on upgrade so removed files do not pile up.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\HomePodLink\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; Same value the tray menu's "start with Windows" option writes, so the two stay in sync.
; uninsdeletevalue also removes it on uninstall if the user turned it on from the menu later.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "HomePodLink"; ValueData: """{app}\{#AppExe}"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { Also covers the case where autostart was turned on from the tray menu only. }
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'HomePodLink');
end;
