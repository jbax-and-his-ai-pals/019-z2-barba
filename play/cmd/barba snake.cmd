@echo off
python "%~dp0..\..\tools\create_subgame_pack.py" --game snake
if errorlevel 1 pause
