@echo off
cd /d "%~dp0"
py -3.12 -m pip install --only-binary=:all: --target extras numpy==2.2.6 opencv-python-headless==4.11.0.86
if not errorlevel 1 py -3.12 install_model.py
if errorlevel 1 (echo Falha na instalacao.) else (echo Concluido. Volte a abrir o MotoCut.)
pause
