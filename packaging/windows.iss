[Setup]
AppName=DEZIIIGN MCP
AppVersion={#AppVersion}
PrivilegesRequired=lowest
CreateAppDir=no
Uninstallable=no
OutputDir={#ReleaseDir}
OutputBaseFilename=HSDesignMCP-Windows-x64
Compression=lzma2/fast
SolidCompression=yes
DisableWelcomePage=yes
DisableFinishedPage=yes
DisableReadyPage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
WizardStyle=modern

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{tmp}\DEZIIIGN"; Flags: recursesubdirs createallsubdirs

[Run]
Filename: "{tmp}\DEZIIIGN\DEZIIIGN.exe"; Flags: waituntilterminated
