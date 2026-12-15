# Renders whole outfits, large, for the detail pass (art\blender\pieces.py --outfits), on the graphics card.
# Run it through render_outfits.bat (see there for examples). Stopping and resuming: run the same command again.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
if ($args.Count -lt 1) {
  Write-Host 'Name a class, a skin, portraits or all, e.g.  .\tools\skins\gen\render_outfits.bat reaver'
  exit 1
}
$who = [string]$args[0]
$more = @($args | Select-Object -Skip 1 | ForEach-Object { [string]$_ })

$blender = $env:BLENDER
if (-not $blender) {
  $found = Get-ChildItem (Join-Path $env:ProgramFiles 'Blender Foundation') -Recurse -Filter 'blender.exe' -ErrorAction SilentlyContinue |
    Sort-Object FullName | Select-Object -Last 1
  if ($found) { $blender = $found.FullName }
}
if (-not $blender) {
  $cmd = Get-Command blender -ErrorAction SilentlyContinue
  if ($cmd) { $blender = $cmd.Source }
}
if (-not $blender) {
  Write-Host "Blender wasn't found in Program Files\Blender Foundation. Set it, e.g.  `$env:BLENDER = 'D:\Blender\blender.exe'"
  exit 1
}
Write-Host "Blender: $blender"

function Render-One([string]$w, [string[]]$extra) {
  $sel = if ($w -like 'skin_*') { "--skin=$w" } else { "--class=$w" }
  Write-Host "=== $w $($extra -join ' ') ==="
  & $blender --background --factory-startup --python-exit-code 1 --python "$root\art\blender\pieces.py" '--' $sel '--outfits' '--gpu' '--grit=heavy' '--samples=32' @extra
  if ($LASTEXITCODE -ne 0) {
    Write-Host "=== Stopped with an error at $w $($extra -join ' '): run the same command again to carry on. ==="
    exit 1
  }
}

if ($who -eq 'portraits') {   # every class's and skin's portraits: the only outfits the game paints
  $list = @('reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade')
  $list += Get-ChildItem (Join-Path $root 'art\blender\looks') -Filter 'skin_*.py' | Sort-Object Name | ForEach-Object { $_.BaseName }
  foreach ($w in $list) { Render-One $w (@('--portrait') + $more) }
  Write-Host '=== All portrait outfits rendered. ==='
} elseif ($who -eq 'all') {
  $list = @('reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade')
  $list += Get-ChildItem (Join-Path $root 'art\blender\looks') -Filter 'skin_*.py' | Sort-Object Name | ForEach-Object { $_.BaseName }
  foreach ($w in $list) {
    foreach ($mode in @('', '--camp', '--portrait')) {
      $ex = @()
      if ($mode) { $ex += $mode }
      Render-One $w ($ex + $more)
    }
  }
  Write-Host '=== All outfits rendered. Tell Claude. ==='
} else {
  Render-One $who $more
  Write-Host '=== Done. ==='
}
