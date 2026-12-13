@echo off
setlocal
cd /d "%~dp0"
py -3.12 -c "import sys; assert sys.maxsize > 2**32" >nul 2>nul
if errorlevel 1 (
    python -c "import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize > 2**32" || goto failed
    python -m pip install --only-binary=:all: --target .runtime\qt --upgrade PySide6==6.8.3 numpy==2.2.6
) else (
    py -3.12 -m pip install --only-binary=:all: --target .runtime\qt --upgrade PySide6==6.8.3 numpy==2.2.6
)
if errorlevel 1 goto failed
echo Interface instalada. Execute Abrir MotoCut.ps1.
exit /b 0
:failed
echo Falha na instalacao. Feche a MotoCUT e confirme Python 3.12 x64 e a ligacao a Internet.
pause
exit /b 1
