# Compiles the Night Shift editor target:  Tools\build.ps1   (close the game window first: it locks the DLL)
$p = Split-Path $PSScriptRoot -Parent
& "C:\Program Files\Epic Games\UE_5.8\Engine\Build\BatchFiles\Build.bat" NightShiftEditor Win64 Development "-Project=$p\NightShift.uproject" -WaitMutex -NoHotReloadFromIDE 2>&1 |
  Select-String -Pattern 'error|warning C|Result:|Total execution|Building ' | ForEach-Object { $_.Line }
