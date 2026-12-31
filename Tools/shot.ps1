# Plays the plant in a window and takes scripted screenshots, then quits.
#   shot.ps1 -Cmds "ns.After 6 ns.Shot a,ns.After 8 quit" [-Map /Game/NightShift/Maps/Lvl_Plant] [-Res 1600x900] [-Wait 60] [-Offscreen]
#   -Offscreen renders without a window (nothing pops up or takes the keyboard while it runs)
param([string]$Cmds, [string]$Map = '/Game/NightShift/Maps/Lvl_Plant', [string]$Res = '1600x900', [int]$Wait = 90, [switch]$Offscreen)
$p = Split-Path $PSScriptRoot -Parent
$w, $h = $Res -split 'x'
$argv = @("`"$p\NightShift.uproject`"", $Map, '-game', '-unattended', '-windowed', "-resx=$w", "-resy=$h", '-nosplash', "-ExecCmds=`"$Cmds`"")
if ($Offscreen) { $argv += '-RenderOffScreen' }
$proc = Start-Process -PassThru "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $argv
if (-not $proc.WaitForExit($Wait * 1000)) { Stop-Process -Id $proc.Id -Force; Write-Output "timed out, killed" }
Get-ChildItem "$p\Saved\Screenshots" -Filter *.png -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 8 | ForEach-Object { $_.FullName }
