@echo off
rem Plays night three: the tail (Main Street at 3 AM) in a window.
start "" "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0NightShift.uproject" /Game/NightShift/Maps/Lvl_Street -game -windowed -resx=1600 -resy=900 -unattended
