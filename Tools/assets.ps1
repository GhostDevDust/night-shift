# Rebuilds materials and imports Art/meshes/*.glb:  assets.ps1 [all|materials|meshes|collision] [comma,separated,names]
param([string]$Which = 'all', [string]$Names = '')
$p = Split-Path $PSScriptRoot -Parent
$env:NS_ASSETS = $Which; $env:NS_MESHES = $Names
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$p\NightShift.uproject" `
  -run=pythonscript -script="$p\Tools\run_assets.py" -unattended -nosplash -nullrhi -stdout 2>&1 |
  Select-String -Pattern 'built|grime|decal|sounds|textures|outline|mesh SM_|mesh collision|Failed to compile|error X|: error|LogPython: Error|Error:|import failed|Traceback|File "' |
  ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
