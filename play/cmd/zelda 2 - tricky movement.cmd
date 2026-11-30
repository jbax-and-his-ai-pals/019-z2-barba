@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\..\tools\launch.ps1" -NoRebuild -TestPack -CheckpointSet movement
if errorlevel 1 pause
