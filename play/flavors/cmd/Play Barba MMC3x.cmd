@echo off
setlocal EnableExtensions
for %%I in ("%~dp0..\..\..") do set "ROOT=%%~fI"
set "MESEN=%ROOT%\.tools\mesen-custom\Mesen.exe"
if not exist "%MESEN%" (
  echo Custom Mesen.exe not found at %MESEN%.
  pause
  exit /b 1
)
set "ROM="
for /f "delims=" %%F in ('dir /b /o-n "%ROOT%\play\flavors\nes\barba-mmc3x-b*.nes" 2^>nul') do (
  set "ROM=%ROOT%\play\flavors\nes\%%F"
  goto :found
)
:found
if not defined ROM (
  echo No barba-mmc3x-b*.nes found. Run: python tools\build_flavors.py --flavor mmc3x
  pause
  exit /b 1
)
start "" "%MESEN%" "%ROM%"
