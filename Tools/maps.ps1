# The hand-drawn maps:  maps.ps1 [Lvl_Plant,Lvl_Bank,...]   dumps each level's layout headless (Tools/dump_layout.py),
# then draws Art/maps/<Level>.png + Data/maps/<Level>.json (Tools/make_maps.py). The game loads them at runtime.
param([string]$Maps = 'Lvl_Plant,Lvl_Bank,Lvl_Street', [switch]$DrawOnly)
$p = Split-Path $PSScriptRoot -Parent
if (-not $DrawOnly) {
  $env:NS_MAPS = $Maps
  & "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$p\NightShift.uproject" `
    -run=pythonscript -script="$p\Tools\dump_layout.py" -unattended -nosplash -nullrhi -stdout 2>&1 |
    Select-String -Pattern 'layout built|LogPython: Error|Error:|Traceback|File "' |
    Where-Object { $_.Line -notmatch 'LogInit: Display' } |
    ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
}
# (the plant's other floors are pages of the same dump)
$draw = $Maps.Split(',') | ForEach-Object { $_; if ($_ -eq 'Lvl_Plant') { 'Lvl_Plant_B'; 'Lvl_Plant_2' } }
python "$p\Tools\make_maps.py" $draw
