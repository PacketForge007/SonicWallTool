#define MyAppName "SonicWallTool"
#define MyAppVersion "2.1.0"
#define MyAppPublisher "Packet Forge"
#define MyAppExeName "SonicWallTool_v210.exe"
#define MyAppMutex "SonicWallToolMutex"

[Setup]
; Exact same AppId from v2.0.1 so Windows upgrades the existing entry cleanly
AppId={{2FA8FC86-DC6A-4A8B-B187-FA5EF15EB91F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
UninstallDisplayIcon={app}\SonicWallTool.exe
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequiredOverridesAllowed=dialog
VersionInfoVersion={#MyAppVersion}
VersionInfoTextVersion={#MyAppVersion}
OutputDir={#SourcePath}\Output
OutputBaseFilename=SonicInstaller
SetupIconFile=C:\Users\Sakir\Downloads\installer.ico
SolidCompression=yes
WizardStyle=modern polar
CloseApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; DestName: "SonicWallTool.exe"; Flags: ignoreversion
Source: "..\assets\Sonic.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\Sonic.png"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\SonicWallTool.exe"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\SonicWallTool.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SonicWallTool.exe"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
var
  WasAppRunning: Boolean;

function IsAppRunning(): Boolean;
var
  WbemLocator: Variant;
  WMIService: Variant;
  WbemObjectSet: Variant;
begin
  Result := CheckForMutexes('{#MyAppMutex}');
  if Result then
    Exit;

  try
    WbemLocator := CreateOleObject('WbemScripting.SWbemLocator');
    WMIService := WbemLocator.ConnectServer('', 'root\CIMV2');
    WbemObjectSet := WMIService.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name="SonicWallTool.exe"');
    Result := (WbemObjectSet.Count > 0);
  except
    Result := False;
  end;
end;

function WaitForAppExit(MaxWaitMs: Integer): Boolean;
var
  Elapsed: Integer;
begin
  Elapsed := 0;
  while IsAppRunning() and (Elapsed < MaxWaitMs) do
  begin
    Sleep(250);
    Elapsed := Elapsed + 250;
  end;
  Result := not IsAppRunning();
end;

function InitializeSetup(): Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  WasAppRunning := False;

  if IsAppRunning() then
  begin
    WasAppRunning := True;

    if WizardSilent then
    begin
      if not WaitForAppExit(3000) then
      begin
        Exec('taskkill.exe', '/F /T /IM SonicWallTool.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
        WaitForAppExit(5000);
      end;
    end
    else
    begin
      if MsgBox(
        'SonicWallTool is currently running.' + #13#10 + #13#10 +
        'Do you want to close it now and continue with the installation?',
        mbConfirmation,
        MB_YESNO
      ) = IDNO then
      begin
        Result := False;
        Exit;
      end;

      Exec('taskkill.exe', '/F /T /IM SonicWallTool.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      if not WaitForAppExit(5000) then
      begin
        MsgBox(
          'SonicWallTool could not be closed automatically. Please close it manually and run the installer again.',
          mbError,
          MB_OK
        );
        Result := False;
        Exit;
      end;
    end;
  end;
end;

procedure UninstallPreviousVersion();
var
  UninstallKey: String;
  UninstallExe: String;
  ResultCode: Integer;
begin
  UninstallKey := 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{2FA8FC86-DC6A-4A8B-B187-FA5EF15EB91F}_is1';

  if not RegQueryStringValue(HKLM, UninstallKey, 'UninstallString', UninstallExe) then
    RegQueryStringValue(HKCU, UninstallKey, 'UninstallString', UninstallExe);

  if UninstallExe <> '' then
  begin
    UninstallExe := RemoveQuotes(UninstallExe);
    if FileExists(UninstallExe) then
    begin
      Exec(UninstallExe, '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Sleep(500);
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssInstall then
  begin
    UninstallPreviousVersion();
  end
  else if (CurStep = ssDone) and WizardSilent and WasAppRunning then
  begin
    Exec(ExpandConstant('{app}\SonicWallTool.exe'), '', ExpandConstant('{app}'), SW_SHOWNORMAL, ewNoWait, ResultCode);
  end;
end;