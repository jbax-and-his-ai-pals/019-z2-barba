@echo off
python "%~dp0..\..\..\tools\build_flavors.py" --launch mmc3x
if errorlevel 1 pause
