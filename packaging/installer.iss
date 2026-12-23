#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7E8E6A4C-2B79-4E12-B1E9-8F30A5F8D101}
AppName=AeroLAB
AppVersion={#AppVersion}
AppPublisher=AeroLAB Contributors
AppPublisherURL=https://github.com/theSenf3i/AeroLAB
DefaultDirName={autopf}\AeroLAB
DefaultGroupName=AeroLAB
UninstallDisplayIcon={app}\AeroLAB.exe
SetupIconFile=..\assets\aerolab.ico
Compression=lzma2
SolidCompression=yes
LicenseFile=..\LICENSE
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
DisableDirPage=no
AllowNoIcons=yes
OutputDir=..\release
OutputBaseFilename=AeroLAB-Installer-v{#AppVersion}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\AeroLAB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\AeroLAB"; Filename: "{app}\AeroLAB.exe"
Name: "{group}\AeroLAB (Demo Mode)"; Filename: "{app}\AeroLAB.exe"; Parameters: "--demo"
Name: "{autodesktop}\AeroLAB"; Filename: "{app}\AeroLAB.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AeroLAB.exe"; Description: "{cm:LaunchProgram,AeroLAB}"; Flags: nowait postinstall skipifsilent
