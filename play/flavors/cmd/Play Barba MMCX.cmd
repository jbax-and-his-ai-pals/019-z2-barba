@echo off
python "%~dp0..\..\..\tools\build_flavors.py" --launch mmcx
if errorlevel 1 pause
