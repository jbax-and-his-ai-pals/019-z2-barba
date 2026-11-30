@echo off
powershell.exe -NoProfile -File "%~dp0..\tools\launch.ps1" -NoRebuild
if errorlevel 1 pause
