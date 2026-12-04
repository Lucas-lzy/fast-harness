; installer.iss —— fast-harness 安装程序脚本（Inno Setup 6）
; 用法：ISCC.exe installer.iss   （需先运行 build.ps1 产出 dist\fast-harness）
; 产物：dist\fast-harness-setup.exe

#define MyAppName "fast-harness"
#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif
#define MyAppPublisher "zhongyao"
#define MyAppExeName "fast-harness.exe"

[Setup]
AppId={{7B2C1D3E-4F5A-4B6C-8D9E-0A1B2C3D4E5F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
SetupIconFile=fast-harness.ico
CloseApplications=yes
CloseApplicationsFilter=fast-harness.exe
OutputDir=dist
OutputBaseFilename=fast-harness-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; 用户级安装（无需管理员/UAC）；如需装到 Program Files，改为 admin 并把 DefaultDirName 用 {commonpf}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\fast-harness\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autoprograms}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
