[Setup]
AppId=org.misc-thu.md2pdf
AppName=Markdown to PDF
AppVersion={#Version}
AppPublisher=MISC-THU
AppPublisherURL=https://github.com/MISC-THU/md2pdf
DefaultDirName={localappdata}\Programs\md2pdf
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\md2pdf.exe
OutputDir=..\dist
OutputBaseFilename=md2pdf-{#Version}-windows-x64-setup
SetupIconFile=..\build\md2pdf.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
InfoBeforeFile=..\build\requirements.txt

[Files]
Source: "..\dist\md2pdf\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\Markdown to PDF"; Filename: "{app}\md2pdf.exe"
Name: "{userdesktop}\Markdown to PDF"; Filename: "{app}\md2pdf.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\md2pdf.exe"; Description: "Open Markdown to PDF"; Flags: postinstall nowait skipifsilent
