param([switch]$BuildOnly)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$versionLine = Select-String -LiteralPath (Join-Path $root 'interface.py') -Pattern "^VERSION='(\d+\.\d+)'$"
$version = $versionLine.Matches[0].Groups[1].Value
$check = 'import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32; print(sys.base_prefix)'
$pythonHome = $null
if (Get-Command py.exe -ErrorAction SilentlyContinue) {
    $pythonHome = & py.exe -3.12 -c $check 2>$null
}
if (!$pythonHome) { $pythonHome = & python.exe -c $check }
if (!$pythonHome -or !(Test-Path -LiteralPath (Join-Path $pythonHome 'python312.dll'))) {
    throw 'Instale Python 3.12 x64 com Tkinter.'
}
# Preserve CPython's signed binaries. Only the local process filename changes.
$runtime = Join-Path $root '.runtime'
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
$qt = Join-Path $runtime 'qt'
if (!(Test-Path -LiteralPath (Join-Path $qt 'PySide6\QtMultimedia.pyd')) -or
    !(Test-Path -LiteralPath (Join-Path $qt 'numpy\__init__.py'))) {
    throw 'Instale primeiro a interface com Instalar interface.cmd.'
}
$exe = Join-Path $runtime "MotoCUT - v$version.exe"
$icon = Join-Path $root 'MotoCut.ico'
foreach ($file in 'python312.dll','python3.dll','vcruntime140.dll','vcruntime140_1.dll') {
    $source = Join-Path $pythonHome $file
    if (Test-Path -LiteralPath $source) { Copy-Item -LiteralPath $source -Destination $runtime -Force }
}
Copy-Item -LiteralPath (Join-Path $pythonHome 'pythonw.exe') -Destination $exe -Force
[IO.File]::WriteAllLines((Join-Path $runtime 'pyvenv.cfg'),[string[]]@("home = $pythonHome",'include-system-site-packages = false'))
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $root 'MotoCut.lnk'))
$shortcut.TargetPath = $exe
$shortcut.Arguments = '"{0}"' -f (Join-Path $root 'MotoCut.pyw')
$shortcut.Description = "MotoCUT - v$version"
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = "$icon,0"
$shortcut.Save()
if (!$BuildOnly) { Invoke-Item -LiteralPath (Join-Path $root 'MotoCut.lnk') }
