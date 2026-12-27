; Kitsune - build via build_kitsune.py (version supplied by compiler).
; A single installer executable, installed files in the chosen directory.
#define MyAppName "Kitsune"
#ifndef MyAppVersion
  #error "Run build_kitsune.py to supply the release version"
#endif
#define MyAppExeName "Kitsune.exe"
#ifndef ExternalEngineOnly
#define EngineWinwsHash GetSHA256OfFile("engine\bin\winws2.exe")
#define EngineWinDivertHash GetSHA256OfFile("engine\bin\WinDivert.dll")
#define EngineDriverHash GetSHA256OfFile("engine\bin\WinDivert64.sys")
#define EngineCygwinHash GetSHA256OfFile("engine\bin\cygwin1.dll")
#endif

[Setup]
AppId={{99AF6CA8-505E-460B-8C70-36EA8E5BC2B1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Kitsune
DefaultDirName={autopf}\Kitsune
DisableDirPage=no
DisableProgramGroupPage=yes
DisableWelcomePage=yes
DisableReadyPage=yes
AppMutex=Local\Kitsune.Launcher.99AF6CA8-505E-460B-8C70-36EA8E5BC2B1.Instance
UsePreviousAppDir=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=release
#ifdef ExternalEngineOnly
OutputBaseFilename=Kitsune_Setup_v{#MyAppVersion}_ExternalEngine
#else
OutputBaseFilename=Kitsune_Setup_v{#MyAppVersion}
#endif
SetupIconFile=Kitsune.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
VersionInfoVersion={#MyAppFileVersion}
VersionInfoCompany=Kitsune
VersionInfoDescription=Kitsune setup
VersionInfoProductName=Kitsune

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "release\Kitsune\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Engine is installed only when the user selects the bundled copy.
#ifndef ExternalEngineOnly
; Only replace a native binary when its packaged SHA-256 differs.
Source: "engine\bin\*"; Excludes: "winws2.exe,WinDivert.dll,WinDivert64.sys,cygwin1.dll"; DestDir: "{app}\engine\bin"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: UseBundledEngine
Source: "engine\bin\winws2.exe"; DestDir: "{app}\engine\bin"; Flags: ignoreversion; Check: NeedEngineBinary('winws2.exe', '{#EngineWinwsHash}')
Source: "engine\bin\WinDivert.dll"; DestDir: "{app}\engine\bin"; Flags: ignoreversion; Check: NeedEngineBinary('WinDivert.dll', '{#EngineWinDivertHash}')
Source: "engine\bin\WinDivert64.sys"; DestDir: "{app}\engine\bin"; Flags: ignoreversion; Check: NeedEngineBinary('WinDivert64.sys', '{#EngineDriverHash}')
Source: "engine\bin\cygwin1.dll"; DestDir: "{app}\engine\bin"; Flags: ignoreversion; Check: NeedEngineBinary('cygwin1.dll', '{#EngineCygwinHash}')
Source: "engine\lua\*"; DestDir: "{app}\engine\lua"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: UseBundledEngine
Source: "engine\lists\*"; DestDir: "{app}\engine\lists"; Flags: onlyifdoesntexist uninsneveruninstall recursesubdirs createallsubdirs; Check: UseBundledEngine
Source: "engine\utils\*"; DestDir: "{app}\engine\utils"; Flags: onlyifdoesntexist uninsneveruninstall recursesubdirs createallsubdirs; Check: UseBundledEngine

#endif

[INI]
Filename: "{app}\Kitsune.ini"; Section: "Kitsune"; Key: "EngineDir"; String: "{code:GetEngineDir}"; Flags: uninsdeleteentry uninsdeletesectionifempty

[Icons]
Name: "{userdesktop}\Kitsune"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{commonprograms}\Kitsune"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{commonprograms}\Удалить Kitsune"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить Kitsune от имени установщика"; Flags: nowait postinstall skipifsilent unchecked runascurrentuser

#ifndef ExternalEngineOnly
[InstallDelete]
; Remove only the obsolete bundled copies, never the chosen external folder.
Type: files; Name: "{app}\engine\service.bat"
Type: files; Name: "{app}\engine\utils\test zapret.ps1"

#endif

[UninstallDelete]
Type: files; Name: "{app}\Kitsune.ini"
Type: filesandordirs; Name: "{app}\.kitsune-run-*"

[Code]
var
  EngineChoice: TInputOptionWizardPage;
  EnginePage: TInputDirWizardPage;
  AutoEngineDir, AutoLabel: String;
  AutoBundled: Boolean;

function InstalledAppDir: String;
var
  UninstallKey: String;
begin
  UninstallKey := 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{99AF6CA8-505E-460B-8C70-36EA8E5BC2B1}_is1';
  Result := '';
  if not RegQueryStringValue(HKLM64, UninstallKey, 'Inno Setup: App Path', Result) then
    if not RegQueryStringValue(HKLM64, UninstallKey, 'InstallLocation', Result) then
      Result := '';
end;

function DirectoryChangeError: String;
var
  PreviousDir: String;
begin
  Result := '';
  PreviousDir := InstalledAppDir;
  if PreviousDir = '' then exit;
  if CompareText(AddBackslash(ExpandFileName(PreviousDir)), AddBackslash(ExpandFileName(WizardDirValue))) <> 0 then
    Result := 'Kitsune уже установлен в ' + PreviousDir + '. Для переноса сначала сохраните пользовательские списки и настройки движка, удалите старую установку (не удаляя локальные настройки), затем запустите установщик и выберите новый путь.';
end;

function HasEngine(const Dir: String): Boolean;
var
  Root: String;
begin
  Result := False;
  if Dir = '' then exit;
  Root := AddBackslash(Dir);
  Result :=
    FileExists(Root + 'bin\winws2.exe') and
    FileExists(Root + 'bin\WinDivert.dll') and
    FileExists(Root + 'bin\WinDivert64.sys') and
    FileExists(Root + 'bin\cygwin1.dll') and
    FileExists(Root + 'lua\blobs.lua') and
    FileExists(Root + 'lua\zapret-lib.lua') and
    FileExists(Root + 'lua\zapret-antidpi.lua') and
    FileExists(Root + 'lua\wssize-compensate.lua') and
    FileExists(Root + 'lua\wssize-retry.lua') and
    FileExists(Root + 'lists\list-general.txt') and
    FileExists(Root + 'lists\list-google.txt') and
    FileExists(Root + 'lists\list-exclude.txt') and
    FileExists(Root + 'lists\ipset-all.txt') and
    FileExists(Root + 'lists\ipset-exclude.txt') and
    DirExists(Root + 'utils');
end;

function UseBundledEngine: Boolean;
begin
#ifdef ExternalEngineOnly
  Result := False;
#else
  Result := True;
#endif
end;

#ifndef ExternalEngineOnly
function EngineBinaryPath(const Name: String): String;
begin
  Result := AddBackslash(WizardDirValue) + 'engine\bin\' + Name;
end;

function NeedEngineBinary(const Name, ExpectedHash: String): Boolean;
var
  Target: String;
begin
  Result := True;
  Target := EngineBinaryPath(Name);
  if not FileExists(Target) then exit;
  try
    Result := CompareText(GetSHA256OfFile(Target), ExpectedHash) <> 0;
    if not Result then
      Log('Kitsune: identical native file retained: ' + Name);
  except
    { Never silently trust a file that cannot be read. }
    Log('Kitsune: unable to hash existing native file: ' + Name);
  end;
end;

function EngineBinaryError(const Name, ExpectedHash: String): String;
var
  Target: String;
  Stream: TFileStream;
begin
  Result := '';
  Target := EngineBinaryPath(Name);
  if not FileExists(Target) then exit;
  try
    if CompareText(GetSHA256OfFile(Target), ExpectedHash) = 0 then exit;
    { Read/write exclusive open is a non-destructive preflight. }
    Stream := TFileStream.Create(Target, fmOpenReadWrite or fmShareExclusive);
    Stream.Free;
  except
    Log('Kitsune: existing native file cannot be safely replaced: ' + Target);
    Result := 'Файл движка ' + Name + ' занят или недоступен. Закройте Kitsune и перезагрузите Windows перед обновлением. Установщик не останавливает внешние службы WinDivert.';
  end;
end;

function CheckEngineUpgrade: String;
begin
  Result := EngineBinaryError('WinDivert64.sys', '{#EngineDriverHash}');
  if Result <> '' then exit;
  Result := EngineBinaryError('WinDivert.dll', '{#EngineWinDivertHash}');
  if Result <> '' then exit;
  Result := EngineBinaryError('winws2.exe', '{#EngineWinwsHash}');
  if Result <> '' then exit;
  Result := EngineBinaryError('cygwin1.dll', '{#EngineCygwinHash}');
end;
#endif

function SelectedEngineDir: String;
begin
  if EngineChoice.SelectedValueIndex = 0 then
    Result := AutoEngineDir
  else if EngineChoice.SelectedValueIndex = 1 then
    Result := EnginePage.Values[0]
  else
    Result := '';
end;

procedure UpdateInstallCaption;
begin
  if EngineChoice.SelectedValueIndex <> 1 then
    WizardForm.NextButton.Caption := SetupMessage(msgButtonInstall)
  else
    WizardForm.NextButton.Caption := SetupMessage(msgButtonNext);
end;

procedure EngineChoiceChanged(Sender: TObject);
begin
  UpdateInstallCaption;
end;

procedure InitializeWizard;
var
  Previous, PreviousMode, Initial: String;
begin
#ifdef ExternalEngineOnly
  Previous := GetPreviousData('EngineDir', '');
  PreviousMode := GetPreviousData('EngineMode', '');
  Initial := GetIniString('Kitsune', 'EngineDir', '', AddBackslash(WizardDirValue) + 'Kitsune.ini');
  if HasEngine(Initial) then
  begin
    Previous := Initial;
    PreviousMode := 'external';
  end;
  AutoEngineDir := '';
  AutoBundled := False;
  if HasEngine(Previous) then
    AutoEngineDir := Previous
  else if HasEngine(AddBackslash(WizardDirValue) + 'engine') then
    AutoEngineDir := ExpandConstant('{autopf}\Kitsune\engine');
  if (AutoEngineDir = '') then
  begin
    if HasEngine(Previous) then
      AutoEngineDir := Previous
    else if HasEngine('D:\zapret') then
      AutoEngineDir := 'D:\zapret'
    else if HasEngine(ExpandConstant('{sd}\zapret')) then
      AutoEngineDir := ExpandConstant('{sd}\zapret');
  end;
  if AutoEngineDir <> '' then
  begin
    AutoBundled := False;
    AutoLabel := 'Обнаружен Zapret: ' + AutoEngineDir + '. Исходные файлы и списки не будут перезаписаны.';
  end
  else
    AutoLabel := 'Внешний движок не найден. Можно установить только Kitsune и подключить Zapret 2.0.0 позже.';
#else
  AutoBundled := True;
  AutoEngineDir := '';
  AutoLabel := 'Kitsune установит собственный комплект Zapret в папку engine. Внешние установки не будут использоваться.';
#endif
  EngineChoice := CreateInputOptionPage(wpSelectDir,
    'Установка Kitsune', 'Рекомендуемая настройка',
    AutoLabel + ' Если нужно, можно выбрать другую существующую папку.',
    True, False);
  EngineChoice.Add('Автоматически (рекомендуется)');
  EngineChoice.Add('Указать папку Zapret вручную');
  EngineChoice.Add('Только Kitsune — подключить движок позже');
  EngineChoice.SelectedValueIndex := 0;
#ifdef ExternalEngineOnly
  if AutoEngineDir = '' then
    EngineChoice.SelectedValueIndex := 2;
#endif
  EngineChoice.CheckListBox.OnClickCheck := @EngineChoiceChanged;
  EnginePage := CreateInputDirPage(EngineChoice.ID,
    'Папка Zapret', 'Выберите существующую установку Flowseal',
    'Укажите папку с bin, lua, lists и utils. Исходные файлы останутся нетронутыми.',
    False, '');
  EnginePage.Add('Папка Zapret:');
  Initial := AutoEngineDir;
  if Initial = '' then
    Initial := ExpandConstant('{autopf}\Kitsune\engine');
  EnginePage.Values[0] := Initial;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = EngineChoice.ID then
    UpdateInstallCaption
  else if (CurPageID = EnginePage.ID) or (CurPageID = wpReady) then
    WizardForm.NextButton.Caption := SetupMessage(msgButtonInstall);
end;

function ShouldSkipPage(CurPageID: Integer): Boolean;
begin
#ifdef ExternalEngineOnly
  Result := (CurPageID = EnginePage.ID) and (EngineChoice.SelectedValueIndex <> 1);
#else
  Result := (CurPageID = EngineChoice.ID) or (CurPageID = EnginePage.ID);
#endif
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  ErrorText: String;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and not WizardSilent then
  begin
    ErrorText := DirectoryChangeError;
    if ErrorText <> '' then
    begin
      MsgBox(ErrorText, mbError, MB_OK);
      Result := False;
      exit;
    end;
  end;
  if (CurPageID = EngineChoice.ID) and (EngineChoice.SelectedValueIndex = 0) and not UseBundledEngine and not HasEngine(AutoEngineDir) then
  begin
    MsgBox('Выберите папку установленного Zapret 2.0.0.', mbError, MB_OK);
    Result := False;
  end;
  if (CurPageID = EnginePage.ID) and not HasEngine(EnginePage.Values[0]) then
  begin
    MsgBox('В выбранной папке не найдены файлы Zapret 2.0.0. Укажите правильный путь или вернитесь к выбору способа установки.', mbError, MB_OK);
    Result := False;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := DirectoryChangeError;
  if Result <> '' then exit;
#ifndef ExternalEngineOnly
  Result := CheckEngineUpgrade;
  if Result <> '' then exit;
#endif
  if (EngineChoice.SelectedValueIndex = 2) or UseBundledEngine or HasEngine(SelectedEngineDir) then
    Result := ''
  else
    Result := 'Папка Zapret недоступна или не содержит необходимых файлов.';
end;

function GetEngineDir(Param: String): String;
begin
  if UseBundledEngine then
    Result := ExpandConstant('{app}\engine')
  else
    Result := SelectedEngineDir;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'EngineDir', GetEngineDir(''));
  if UseBundledEngine then
    SetPreviousData(PreviousDataKey, 'EngineMode', 'bundled')
  else if EngineChoice.SelectedValueIndex = 2 then
    SetPreviousData(PreviousDataKey, 'EngineMode', 'none')
  else
    SetPreviousData(PreviousDataKey, 'EngineMode', 'external');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  SettingsDir: String;
  Failed: Boolean;
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
  begin
    SettingsDir := ExpandConstant('{localappdata}\Kitsune');
    if DirExists(SettingsDir) then
    begin
      if SuppressibleMsgBox('Удалить также локальные настройки, корзину стратегий, пользовательские адреса, историю и журналы Kitsune текущей учётной записи? Если выбрать «Нет», они сохранятся для следующей установки. Внешний Zapret не будет удалён.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      begin
        Failed := False;
        if FileExists(SettingsDir + '\user-rules.txt') then
          if not DeleteFile(SettingsDir + '\user-rules.txt') then Failed := True;
        if FileExists(SettingsDir + '\user-strategy-rules.json') then
          if not DeleteFile(SettingsDir + '\user-strategy-rules.json') then Failed := True;
        if FileExists(SettingsDir + '\user-domains.txt') then
          if not DeleteFile(SettingsDir + '\user-domains.txt') then Failed := True;
        if FileExists(SettingsDir + '\user-ips.txt') then
          if not DeleteFile(SettingsDir + '\user-ips.txt') then Failed := True;
        if FileExists(SettingsDir + '\preferences.json') then
          if not DeleteFile(SettingsDir + '\preferences.json') then Failed := True;
        if FileExists(SettingsDir + '\profiles.json') then
          if not DeleteFile(SettingsDir + '\profiles.json') then Failed := True;
        if FileExists(SettingsDir + '\service-history.json') then
          if not DeleteFile(SettingsDir + '\service-history.json') then Failed := True;
        if FileExists(SettingsDir + '\launcher.log') then
          if not DeleteFile(SettingsDir + '\launcher.log') then Failed := True;
        if FileExists(SettingsDir + '\launcher.log.1') then
          if not DeleteFile(SettingsDir + '\launcher.log.1') then Failed := True;
        if FileExists(SettingsDir + '\launcher.log.2') then
          if not DeleteFile(SettingsDir + '\launcher.log.2') then Failed := True;
        if FileExists(SettingsDir + '\engine.log') then
          if not DeleteFile(SettingsDir + '\engine.log') then Failed := True;
        if FileExists(SettingsDir + '\engine.log.1') then
          if not DeleteFile(SettingsDir + '\engine.log.1') then Failed := True;
        if Failed then
          MsgBox('Не удалось удалить некоторые локальные файлы Kitsune. Их можно удалить вручную после закрытия приложения.', mbInformation, MB_OK);
      end;
    end;
  end;
end;
