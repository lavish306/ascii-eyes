#define Name "ASCII EYES"
#define MyExe "ASCII EYES.exe"
#define ProductVersion GetVersionNumbersString("..\runtime\desktop-dist\ASCII EYES\ASCII EYES.exe")
[Setup]
AppId={{436F349B-5AF6-49EE-A68F-AF95E4F10F56}
AppName={#Name}
AppVersion={#ProductVersion}
AppPublisher=Lavish Sharma
AppPublisherURL=https://github.com/lavish306/ascii-eyes
VersionInfoVersion={#ProductVersion}
VersionInfoDescription=ASCII EYES Setup
DefaultDirName={localappdata}\Programs\ASCII EYES
DefaultGroupName={#Name}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableProgramGroupPage=yes
DisableDirPage=no
UninstallDisplayIcon={app}\{#MyExe}
SetupIconFile=..\frontend\public\favicon.ico
OutputDir=..\runtime\release
OutputBaseFilename=ASCII-EYES-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ChangesAssociations=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\runtime\desktop-dist\ASCII EYES\*"; Excludes: "sample_data\*,plot_directive\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#Name}"; Filename: "{app}\{#MyExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#Name}"; Filename: "{app}\{#MyExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyExe}"; Description: "Launch ASCII EYES"; Flags: nowait postinstall skipifsilent
