#ifndef Version
#error Version required
#endif
[Setup]
AppId=MotoCUT.Desktop
AppName=MotoCUT
AppVersion={#Version}
VersionInfoVersion={#Version}.0.0
VersionInfoTextVersion={#Version}
VersionInfoProductName=MotoCUT
VersionInfoProductVersion={#Version}.0.0
VersionInfoProductTextVersion={#Version}
AppPublisher=MotoCUT
AppPublisherURL=https://github.com/maximdudai/motocut
DefaultDirName={localappdata}\Programs\MotoCUT
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0.22000
WizardStyle=modern
DisableWelcomePage=no
SetupIconFile=..\MotoCut.ico
UninstallDisplayIcon={app}\MotoCut.ico
OutputDir=..\.build\dist
OutputBaseFilename=MotoCUT-Setup
ArchiveExtraction=full
ExtraDiskSpaceRequired=1700000000
Compression=lzma2
SolidCompression=yes
DisableProgramGroupPage=yes
[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"
[Messages]
WelcomeLabel2=Vamos instalar a MotoCUT no seu computador.%n%nA instalação transfere cerca de 345 MB para a interface e o processamento de vídeo. Pode adicionar Trânsito e Ollama mais tarde na aplicação.
[Files]
Source: "..\.build\opencv-package.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"; DestName: "python.zip"; DestDir: "{app}\runtime"; ExternalSize: 11133606; Hash: "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "https://files.pythonhosted.org/packages/36/fa/8c9210162ca1b88529ab76b41ba02d433fd54fecaf6feb70ef9f124683f1/numpy-2.2.6-cp312-cp312-win_amd64.whl"; DestName: "numpy.zip"; DestDir: "{app}\.runtime\qt"; ExternalSize: 12614190; Hash: "c1f9540be57940698ed329904db803cf7a402f3fc200bfe599334c9bd84a40b2"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "https://files.pythonhosted.org/packages/aa/29/e77f3fba5337f2d98f977eece0fd24cda6cf7d83be2699514d2ca1d34f6c/shiboken6-6.8.3-cp39-abi3-win_amd64.whl"; DestName: "shiboken.zip"; DestDir: "{app}\.runtime\qt"; ExternalSize: 1150998; Hash: "bca3a94513ce9242f7d4bbdca902072a1631888e0aa3a8711a52cc5dbe93588f"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "https://files.pythonhosted.org/packages/ce/b0/238abab3e005fff130a455ba07e8f1323e624b14e41f70f2f62c6bdc2601/PySide6-6.8.3-cp39-abi3-win_amd64.whl"; DestName: "Qt.zip"; DestDir: "{app}\.runtime\qt"; ExternalSize: 561080; Hash: "722dc0061d8ef6dbb8c0b99864f21e83a5b49ece1ecb2d0b890840d969e1e461"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "https://files.pythonhosted.org/packages/8e/0f/5d8c6da7586e57ee032643e0c0e62335ef1a1add1a980160ddd1654f1d8d/PySide6_Essentials-6.8.3-cp39-abi3-win_amd64.whl"; DestName: "Essentials.zip"; DestDir: "{app}\.runtime\qt"; ExternalSize: 72191029; Hash: "3c0fae5550aff69f2166f46476c36e0ef56ce73d84829eac4559770b0c034b07"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "https://files.pythonhosted.org/packages/77/e8/bbe84519355814166bbb7e867dfc8c7ea0044827d64b6b11c29a7b1a7424/PySide6_Addons-6.8.3-cp39-abi3-win_amd64.whl"; DestName: "Addons.zip"; DestDir: "{app}\.runtime\qt"; ExternalSize: 127865208; Hash: "67548f6db11f4e1b7e4b6efd9c3fc2e8d275188a7b2feac388961128572a6955"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip"; DestName: "FFmpeg.zip"; DestDir: "{app}\tools"; ExternalSize: 119467219; Hash: "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd"; Flags: external download extractarchive recursesubdirs ignoreversion
Source: "..\MotoCut.pyw"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\MotoCut.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\mark.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Inter-Regular.ttf"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Inter-Bold.ttf"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Inter-OFL.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\NanoDet-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dev.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LEIA-ME.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\centering.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dashboard.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\diagnostics.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\framing.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\guide.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\hybrid_panels.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\hybrid_player.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\hybrid_widgets.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\install_model.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\interface.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\library.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\peaks.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\platform_ui.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\preview_gpu.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\selection.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\traffic.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\vision.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\components.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "python312._pth"; DestDir: "{app}\runtime"; Flags: ignoreversion
[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not FileCopy(ExpandConstant('{app}\runtime\pythonw.exe'), ExpandConstant('{app}\runtime\MotoCUT.exe'), False) then
      RaiseException('Feche a MotoCUT e repita a instalação.');
end;
[UninstallDelete]
Type: files; Name: "{app}\runtime\MotoCUT.exe"
[Tasks]
Name: "desktop"; Description: "Criar atalho no ambiente de trabalho"
[Icons]
Name: "{autoprograms}\MotoCUT"; Filename: "{app}\runtime\MotoCUT.exe"; Parameters: """{app}\MotoCut.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\MotoCut.ico"
Name: "{autodesktop}\MotoCUT"; Filename: "{app}\runtime\MotoCUT.exe"; Parameters: """{app}\MotoCut.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\MotoCut.ico"; Tasks: desktop
[Run]
Filename: "{app}\runtime\MotoCUT.exe"; Parameters: """{app}\MotoCut.pyw"""; WorkingDir: "{app}"; Description: "Abrir MotoCUT"; Flags: postinstall nowait skipifsilent
