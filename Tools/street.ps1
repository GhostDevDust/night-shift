# Rebuilds the street level headless:  street.ps1   (close Lvl_Street in the editor first)
$p = Split-Path $PSScriptRoot -Parent
$umap = "$p\Content\NightShift\Maps\Lvl_Street.umap"; $bak = "$umap.bak"
Remove-Item -LiteralPath $bak -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath $umap) { Move-Item -LiteralPath $umap $bak }
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$p\NightShift.uproject" `
  -run=pythonscript -script="$p\Tools\build_street.py" -unattended -nosplash -nullrhi -stdout 2>&1 |
  Select-String -Pattern 'built:|LogPython: Error|Error:|pp skip|Traceback|File "|missing asset' |
  Where-Object { $_.Line -notmatch 'LogInit: Display' } |
  ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
if (-not (Test-Path -LiteralPath $umap) -and (Test-Path -LiteralPath $bak)) { Move-Item -LiteralPath $bak $umap; Write-Output "BUILD FAILED: kept the previous map" }
elseif (Test-Path -LiteralPath $bak) { Remove-Item -LiteralPath $bak }
