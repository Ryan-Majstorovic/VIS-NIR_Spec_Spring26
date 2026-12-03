[Setup]
AppId={{9062216B-37F1-4B06-BE06-09056ABE4F42}
AppName=VIS-NIR Spectrometer
AppVersion={#AppVersion}
AppPublisher=Team Spectro
DefaultDirName={localappdata}\Programs\VIS-NIR Spectrometer
DefaultGroupName=VIS-NIR Spectrometer
OutputDir={#OutputDirectory}
OutputBaseFilename=InstallSpectrometer
UninstallDisplayIcon={app}\VIS-NIR Spectrometer.exe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableWelcomePage=yes
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Files]
Source: "{#PayloadDirectory}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\VIS-NIR Spectrometer"; Filename: "{app}\VIS-NIR Spectrometer.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\VIS-NIR Spectrometer.exe"; Description: "Open VIS-NIR Spectrometer"; Flags: postinstall nowait skipifsilent unchecked
