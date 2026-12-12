$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSCommandPath
$python = & py -3.12 -c "import sys; print(sys.executable)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 indisponível.' }
$pythonw = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
if (!(Test-Path -LiteralPath $pythonw)) { throw 'pythonw.exe indisponível.' }
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $root 'MotoCut.lnk'))
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = '"{0}"' -f (Join-Path $root 'MotoCut.pyw')
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = Join-Path $root 'MotoCut.ico'
$shortcut.Save()
Invoke-Item -LiteralPath (Join-Path $root 'MotoCut.lnk')
