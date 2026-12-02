@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\..\tools\launch.ps1" -NoRebuild -TestPack -CheckpointSet dark_caves
if errorlevel 1 pause
