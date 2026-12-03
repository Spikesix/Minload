// Remove exact 26.3.0 installer files only after the new payload is in place.
const
  #include "Legacy-26.3.0-DLLs.iss"
  LegacyUninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\MinloadStudio.26_is1';
  InvalidHandle = $FFFFFFFF;
  GenericRead = $80000000;
  DeleteAccess = $00010000;
  ShareRead = 1;
  ShareWrite = 2;
  OpenExisting = 3;
  BackupSemantics = $02000000;
  OpenReparsePoint = $00200000;
  ReparsePoint = $400;
  DirectoryAttr = $10;
  VolumeNamedStreams = $00040000;
  FileDispositionInfo = 4;
  FileStreamInfo = 7;
  HexDigits = '0123456789abcdef';

type
  TFileIdentity = record
    Attributes, CreatedLow, CreatedHigh, AccessedLow, AccessedHigh: LongWord;
    WrittenLow, WrittenHigh, Volume, SizeHigh, SizeLow: LongWord;
    Links, IndexHigh, IndexLow: LongWord;
  end;

var
  LegacyInstallDir: String;

function OpenHandle(Path: String; Access, Share, Security, Disposition, Flags, Template: LongWord): LongWord;
  external 'CreateFileW@kernel32.dll stdcall';
function ReleaseHandle(Handle: LongWord): BOOL;
  external 'CloseHandle@kernel32.dll stdcall';
function FinalPath(Handle: LongWord; Path: String; Capacity, Flags: LongWord): LongWord;
  external 'GetFinalPathNameByHandleW@kernel32.dll stdcall';
function FileIdentity(Handle: LongWord; var Info: TFileIdentity): BOOL;
  external 'GetFileInformationByHandle@kernel32.dll stdcall';
function VolumeInfo(Handle, LabelBuffer, LabelLength, Serial, ComponentLength: LongWord;
  var Flags: LongWord; FileSystem, FileSystemLength: LongWord): BOOL;
  external 'GetVolumeInformationByHandleW@kernel32.dll stdcall';
function FileDetails(Handle, InfoClass: LongWord; var Info: Byte; InfoSize: LongWord): BOOL;
  external 'GetFileInformationByHandleEx@kernel32.dll stdcall';
function FileRead(Handle: LongWord; var Buffer: Byte; Count: LongWord; var Read: LongWord; Overlapped: LongWord): BOOL;
  external 'ReadFile@kernel32.dll stdcall';
function MarkForDeletion(Handle, InfoClass: LongWord; var DeleteFile: Byte; InfoSize: LongWord): BOOL;
  external 'SetFileInformationByHandle@kernel32.dll stdcall';
function OpenHashProvider(var Algorithm: LongWord; Name: String; Provider, Flags: LongWord): Integer;
  external 'BCryptOpenAlgorithmProvider@bcrypt.dll stdcall';
function CloseHashProvider(Algorithm, Flags: LongWord): Integer;
  external 'BCryptCloseAlgorithmProvider@bcrypt.dll stdcall';
function CreateHash(Algorithm: LongWord; var Hash: LongWord; ObjectBuffer, ObjectLength, Secret, SecretLength, Flags: LongWord): Integer;
  external 'BCryptCreateHash@bcrypt.dll stdcall';
function HashBytes(Hash: LongWord; var Buffer: Byte; Count, Flags: LongWord): Integer;
  external 'BCryptHashData@bcrypt.dll stdcall';
function FinishHash(Hash: LongWord; var Buffer: Byte; Count, Flags: LongWord): Integer;
  external 'BCryptFinishHash@bcrypt.dll stdcall';
function DestroyHash(Hash: LongWord): Integer;
  external 'BCryptDestroyHash@bcrypt.dll stdcall';

function HandlePath(Handle: LongWord): String;
var
  Count: LongWord;
begin
  SetLength(Result, 4096);
  Count := FinalPath(Handle, Result, Length(Result), 0);
  if (Count = 0) or (Count >= Length(Result)) then
    Result := ''
  else
    SetLength(Result, Count);
end;

function HandleSHA256(Handle, Algorithm: LongWord): String;
var
  Hash, Count: LongWord;
  I: Integer;
  Buffer: array[0..65535] of Byte;
  Digest: array[0..31] of Byte;
begin
  Result := '';
  if CreateHash(Algorithm, Hash, 0, 0, 0, 0, 0) <> 0 then
    Exit;
  try
    repeat
      if not FileRead(Handle, Buffer[0], SizeOf(Buffer), Count, 0) then
        Exit;
      if (Count > 0) and (HashBytes(Hash, Buffer[0], Count, 0) <> 0) then
        Exit;
    until Count = 0;
    if FinishHash(Hash, Digest[0], SizeOf(Digest), 0) <> 0 then
      Exit;
    for I := 0 to 31 do
      Result := Result + Copy(HexDigits, Digest[I] div 16 + 1, 1)
                       + Copy(HexDigits, Digest[I] mod 16 + 1, 1);
  finally
    DestroyHash(Hash);
  end;
end;

function HasOnlyDefaultStream(Handle: LongWord): Boolean;
var
  // FILE_STREAM_INFO starts with NextEntryOffset and StreamNameLength.
  // On error (including a larger list that will not fit) leave the file alone.
  Buffer: array[0..127] of Byte;
begin
  Result := False;
  if not FileDetails(Handle, FileStreamInfo, Buffer[0], SizeOf(Buffer)) then
    Exit;
  Result := (Buffer[0] = 0) and (Buffer[1] = 0) and (Buffer[2] = 0) and (Buffer[3] = 0)
    and (Buffer[4] = 14) and (Buffer[5] = 0) and (Buffer[6] = 0) and (Buffer[7] = 0);
end;

function RemoveLegacyDLL(AppDir, CanonicalDir, RelativePath, ExpectedHash: String;
  ExpectedSize: Integer; Algorithm: LongWord; CheckNamedStreams: Boolean): Boolean;
var
  Handle: LongWord;
  Info: TFileIdentity;
  DeleteFlag: Byte;
begin
  Result := False;
  // A single handle denies competing writes and renames while checking and deleting.
  Handle := OpenHandle(AppDir + '\' + RelativePath, GenericRead or DeleteAccess,
    ShareRead, 0, OpenExisting, OpenReparsePoint, 0);
  if Handle = InvalidHandle then
    Exit;
  try
    if not FileIdentity(Handle, Info) then
      Exit;
    if (Info.Attributes and (ReparsePoint or DirectoryAttr) <> 0) or (Info.Links <> 1)
      or (Info.SizeHigh <> 0) or (Info.SizeLow <> ExpectedSize) then
      Exit;
    // The final path must stay under the selected installation, including after
    // resolution of any directory junctions. Keep the case for exact path matching.
    if HandlePath(Handle) <> CanonicalDir + '\' + RelativePath then
      Exit;
    if CheckNamedStreams and not HasOnlyDefaultStream(Handle) then
      Exit;
    if HandleSHA256(Handle, Algorithm) <> ExpectedHash then
      Exit;
    DeleteFlag := 1;
    if MarkForDeletion(Handle, FileDispositionInfo, DeleteFlag, SizeOf(DeleteFlag)) then
      Result := True;
  finally
    ReleaseHandle(Handle);
  end;
end;

function InitializeSetup(): Boolean;
var
  PriorVersion: String;
begin
  Result := True;
  if RegQueryStringValue(HKCU64, LegacyUninstallKey, 'DisplayVersion', PriorVersion)
    and (PriorVersion = '26.3.0') then
    RegQueryStringValue(HKCU64, LegacyUninstallKey, 'InstallLocation', LegacyInstallDir);
end;

procedure CleanLegacyDLLs(AppDir: String);
var
  Dir, Algorithm, VolumeFlags: LongWord;
  I, Delimiter, Size, Removed: Integer;
  CanonicalDir, Line, RelativePath: String;
  Files: TStringList;
  Info: TFileIdentity;
begin
  Dir := OpenHandle(AppDir, GenericRead, ShareRead or ShareWrite,
    0, OpenExisting, BackupSemantics or OpenReparsePoint, 0);
  if Dir = InvalidHandle then
    Exit;
  try
    if not FileIdentity(Dir, Info) then
      Exit;
    if Info.Attributes and ReparsePoint <> 0 then
      Exit;
    CanonicalDir := HandlePath(Dir);
    if CanonicalDir = '' then
      Exit;
    if not VolumeInfo(Dir, 0, 0, 0, 0, VolumeFlags, 0, 0) then
      Exit;
    Files := TStringList.Create;
    try
      Files.Text := LegacyManifest;
      if OpenHashProvider(Algorithm, 'SHA256', 0, 0) <> 0 then
        Exit;
      try
        Removed := 0;
        for I := 0 to Files.Count - 1 do
        begin
          Line := Files[I];
          Delimiter := Pos('|', Line);
          RelativePath := Copy(Line, 1, Delimiter - 1);
          Delete(Line, 1, Delimiter);
          Delimiter := Pos('|', Line);
          Size := StrToIntDef(Copy(Line, 1, Delimiter - 1), -1);
          if (Size > 0) and RemoveLegacyDLL(AppDir, CanonicalDir, RelativePath,
            Copy(Line, Delimiter + 1, 64), Size, Algorithm, VolumeFlags and VolumeNamedStreams <> 0) then
            Removed := Removed + 1
          else
            Log('Retained unverified or unavailable legacy DLL: ' + RelativePath);
        end;
        Log(Format('Removed %d of %d legacy 26.3.0 DLLs.', [Removed, Files.Count]));
      finally
        CloseHashProvider(Algorithm, 0);
      end;
    finally
      Files.Free;
    end;
  finally
    ReleaseHandle(Dir);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  AppDir: String;
begin
  if (CurStep <> ssPostInstall) or (LegacyInstallDir = '') then
    Exit;
  AppDir := RemoveBackslashUnlessRoot(ExpandConstant('{app}'));
  if CompareText(AppDir, RemoveBackslashUnlessRoot(LegacyInstallDir)) <> 0 then
    Exit;
  try
    CleanLegacyDLLs(AppDir);
  except
    Log('Legacy DLL cleanup stopped: ' + GetExceptionMessage);
  end;
end;
