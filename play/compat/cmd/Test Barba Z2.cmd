@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\..\..\tools\launch.ps1" -NoRebuild -Compat -TestPack -CheckpointSet core
if errorlevel 1 pause
