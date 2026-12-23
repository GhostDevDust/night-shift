@echo off
rem Plays night two: the bank job (Unity Savings & Loan) in a window.
start "" "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0NightShift.uproject" /Game/NightShift/Maps/Lvl_Bank -game -windowed -resx=1600 -resy=900 -unattended
