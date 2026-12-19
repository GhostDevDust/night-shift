@echo off
rem Plays the Night Shift demo level in a window.
start "" "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0NightShift.uproject" /Game/NightShift/Maps/Lvl_Plant -game -windowed -resx=1600 -resy=900 -unattended
