; Chibi3D Studio 安裝程式 (Inno Setup 6)。由 build_release.py 呼叫, 它會給 AppVer / Src / Pycache。
; 只裝給目前使用者, 不需要系統管理員。設定和作品在 %APPDATA%\chibi3d 等處, 解除安裝不會動到。

[Setup]
; AppId 不能改: 靠它認出已安裝的舊版並直接升級
AppId={{6E0B4C1B-5B0E-4B57-9D0A-3D1C3A7F52C8}
AppName=Chibi3D Studio
AppVersion={#AppVer}
AppVerName=Chibi3D Studio {#AppVer}
VersionInfoVersion={#AppVer}
DefaultDirName={localappdata}\Programs\Chibi3D
DefaultGroupName=Chibi3D Studio
DisableProgramGroupPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
SetupIconFile=..\chibi3d.ico
UninstallDisplayIcon={app}\Chibi3D.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "cht"; MessagesFile: "ChineseTraditional.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[Files]
Source: "{#Src}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Chibi3D Studio"; Filename: "{app}\Chibi3D.exe"
Name: "{group}\讀我"; Filename: "{app}\讀我.txt"
Name: "{userdesktop}\Chibi3D Studio"; Filename: "{app}\Chibi3D.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Chibi3D.exe"; Description: "{cm:LaunchProgram,Chibi3D Studio}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
#include Pycache
