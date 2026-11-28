; Curio Installer Script — Inno Setup 6
; Download Inno Setup from: https://jrsoftware.org/isdl.php
; After building with cx_Freeze, run this file in Inno Setup Compiler
; to produce a single CurioSetup.exe installer.

#define AppName "Curio"
#define AppVersion "1.0.0"
#define AppPublisher "Shreyas Rajshekar"
#define AppURL "https://github.com/shreyasrajshekar/Curio"
#define AppExeName "Curio.exe"
#define DistDir "..\build\exe.win-amd64-3.14"

[Setup]
AppId={{A7F3B2C1-9E4D-4A6F-B8C2-1D3E5F7A9B0C}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=yes
OutputDir=..\dist
OutputBaseFilename=CurioSetup
SetupIconFile=..\assets\curio.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExeName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startupicon"; Description: "Start Curio when Windows starts"; GroupDescription: "Other:"; Flags: unchecked

[Files]
; Copy everything from the cx_Freeze build/exe.win-amd64-3.14 folder
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\assets\curio.ico"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\assets\curio.ico"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
