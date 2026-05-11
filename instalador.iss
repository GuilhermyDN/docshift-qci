; Script gerado pelo Inno Setup Script Wizard.
; Veja o arquivo de ajuda para detalhes sobre a sintaxe do script!

#define MyAppName "DocShift"
#define MyAppVersion "2.0"
#define MyAppPublisher "SpiderSync Tech Solutions"
#define MyAppURL "https://www.spidersynctech.com/"
#define MyAppExeName "DocShift.exe"

[Setup]
; NOTA: O valor de AppId com GUID é necessário para distinguir sua aplicação de outras.
; Gere um novo GUID em https://www.guidgenerator.com/online-guid-generator.aspx
AppId={{C1A2B3D4-E5F6-7890-1234-567890ABCDEF}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
;AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=
InfoBeforeFile=
InfoAfterFile=
OutputBaseFilename=setup_docshift
SetupIconFile=app.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Esta é a linha mais importante: ela copia TUDO da sua pasta de distribuição para a pasta de instalação
Source: "dist\DocShift\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent