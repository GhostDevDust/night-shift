# Rebuilds the plant level headless:  plant.ps1   (close Lvl_Plant in the editor first)
$p = Split-Path $PSScriptRoot -Parent
# move the old map aside (the script can't overwrite it); restore it if the build fails
$umap = "$p\Content\NightShift\Maps\Lvl_Plant.umap"; $bak = "$umap.bak"
Remove-Item -LiteralPath $bak -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath $umap) { Move-Item -LiteralPath $umap $bak }
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$p\NightShift.uproject" `
  -run=pythonscript -script="$p\Tools\build_plant.py" -unattended -nosplash -nullrhi -stdout 2>&1 |
  Select-String -Pattern 'built:|LogPython: Error|Error:|pp skip|Traceback|File "' |
  Where-Object { $_.Line -notmatch 'LogInit: Display' } |
  ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
if (-not (Test-Path -LiteralPath $umap) -and (Test-Path -LiteralPath $bak)) { Move-Item -LiteralPath $bak $umap; Write-Output "BUILD FAILED: kept the previous map" }
elseif (Test-Path -LiteralPath $bak) { Remove-Item -LiteralPath $bak }
