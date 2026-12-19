# Rebuilds /Game/NightShift/Maps/Lvl_Studio headless (close it in the editor first).
$p = Split-Path $PSScriptRoot -Parent
$umap = "$p\Content\NightShift\Maps\Lvl_Studio.umap"
if (Test-Path -LiteralPath $umap) { Remove-Item -LiteralPath $umap }
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$p\NightShift.uproject" `
  -run=pythonscript -script="$p\Tools\build_studio.py" -unattended -nosplash -nullrhi -stdout 2>&1 |
  Select-String -Pattern 'built:|LogPython: Error|Traceback|studio built' |
  ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
