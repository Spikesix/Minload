; Inno Setup 6 script. Run scripts/build.py first; it calls ISCC with /DAppVersion=<version> when Inno Setup is installed.
; Per-user install (no admin): Minload keeps its data folder beside the program, so it must live somewhere the user can write.
#ifndef AppVersion
  #define AppVersion "26.3.0"
#endif
#define AppName "Minload Studio"
#define AppExe "Minload Studio.exe"

[Setup]
AppId=MinloadStudio.26
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Minload Studio
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} installer
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..
OutputBaseFilename=Minload-Studio-{#AppVersion}-win64-Setup
SetupIconFile=..\minload\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; never ship a data folder (settings, history, engines) even if one was left in the build output
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Excludes: "data,data\*"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
#if AppVersion == "26.3.1" || AppVersion == "26.4.0"
  #include "Clean-Legacy-26.3.0.iss"
#endif

// Updates keep the data folder. Uninstalling asks before removing it, because it holds the user's history and downloaded engines.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Data := ExpandConstant('{app}\data');
    if DirExists(Data) and not UninstallSilent then
      if MsgBox('Also delete Minload''s settings, history and downloaded engines?' + #13#10 + #13#10 +
                'Your downloaded and converted media files are not affected: they are saved in the folder you chose, not here.' + #13#10 + #13#10 +
                Data, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(Data, True, True, True);
        RemoveDir(ExpandConstant('{app}'));
      end;
  end;
end;
