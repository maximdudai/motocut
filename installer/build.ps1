param([switch]$TestInstall)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if ((Get-Content dev.txt -Raw).Trim() -ne '0') { throw 'Set dev.txt to 0 for production.' }
$version = (Select-String interface.py -Pattern "^VERSION='(\d+\.\d+)'$").Matches[0].Groups[1].Value
if (!$version) { throw 'Invalid version' }
$dir = (New-Item .build -ItemType Directory -Force).FullName
$tag = "v$version-rc.1"
$source = Join-Path $dir 'opencv.zip'
if (!(Test-Path $source)) {
    Invoke-WebRequest 'https://codeload.github.com/opencv/opencv/zip/refs/tags/4.11.0' -OutFile $source
}
if ((Get-FileHash $source).Hash -ne '11dbd2c8d248fa97ac7d20f33c4bab8559ef32835d1c9274009150bb2cf5218a') {
    throw 'OpenCV source checksum mismatch'
}
$work = Join-Path $dir ([guid]::NewGuid().ToString().Substring(0,8))
New-Item $work -ItemType Directory | Out-Null
tar -xf $source -C $work
if ($LASTEXITCODE) { throw 'OpenCV extraction failed' }
& ./benchmarks/build-no-ipp.ps1 -Source "$work/opencv-4.11.0" -Output "$work/cv"
python -B installer/package_cv.py "$work/opencv-4.11.0" "$work/cv" $tag
if ($LASTEXITCODE) { throw 'OpenCV packaging failed' }
$compiler = Join-Path $dir 'inno'
$setup = Join-Path $dir 'inno.exe'
if (!(Test-Path $setup)) {
    Invoke-WebRequest 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe' -OutFile $setup
}
if ((Get-FileHash $setup).Hash -ne 'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c') {
    throw 'Compiler checksum mismatch'
}
$argsInno = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /PORTABLE=1 /DIR="{0}"' -f $compiler
$process = Start-Process $setup -ArgumentList $argsInno -WindowStyle Hidden -Wait -PassThru
if ($process.ExitCode) { throw 'Compiler setup failed' }
& "$compiler\ISCC.exe" /Q "/DVersion=$version" installer\MotoCUT.iss
if ($LASTEXITCODE) { throw 'Compilation failed' }
$exe = Join-Path $dir 'dist\MotoCUT-Setup.exe'
$info = (Get-Item $exe).VersionInfo
if ($info.ProductName.Trim() -ne 'MotoCUT' -or $info.ProductVersion.Trim() -ne $version -or $info.FileVersion.Trim() -ne $version) {
    throw 'Unexpected installer metadata'
}
$hash = (Get-FileHash $exe).Hash.ToLowerInvariant()
"$hash  MotoCUT-Setup.exe" | Set-Content "$exe.sha256" -Encoding ascii
Write-Output "MotoCUT v$version, $((Get-Item $exe).Length) bytes, SHA256 $hash"
if ($env:GITHUB_OUTPUT) { "version=$version" | Out-File $env:GITHUB_OUTPUT -Append -Encoding utf8 }
if ($TestInstall) {
    if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Use an ephemeral GitHub runner for installation tests.' }
    $target = Join-Path $env:RUNNER_TEMP 'MotoCUT Test'
    $options = '/VERYSILENT /NOICONS /SUPPRESSMSGBOXES /NORESTART /DIR="{0}" /LOG="{1}\install.log"' -f $target,$dir
    $result = Start-Process $exe -ArgumentList $options -WindowStyle Hidden -Wait -PassThru
    if ($result.ExitCode) {
        if (Test-Path "$dir\install.log") { Get-Content "$dir\install.log" -Tail 30 }
        throw "Installer failed with exit code $($result.ExitCode)"
    }
    $env:LOCALAPPDATA = Join-Path $dir 'isolated'
    $env:QT_QPA_PLATFORM = 'offscreen'
    & "$target\runtime\python.exe" -B installer\smoke.py "$dir\dist\MotoCUT-OpenCV.zip"
    if ($LASTEXITCODE) { throw 'Runtime verification failed' }
    $result = Start-Process "$target\unins000.exe" -ArgumentList '/VERYSILENT /NORESTART' -WindowStyle Hidden -PassThru -Wait
    if ($result.ExitCode -or (Test-Path "$target\runtime\MotoCUT.exe")) { throw 'Uninstall failed' }
}
