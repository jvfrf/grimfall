# Renders heroes as layered pieces (art\blender\pieces.py) on the graphics card, in the game's look: the heavy D2
# grit and simple carved faces. Run it through render_pieces.bat (see there for examples).
# Stopping and resuming: run the same command again. Pieces already rendered in this look are skipped, a piece that
# was cut off carries on from its last whole frame, and pieces from before the grit are rendered again.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$classes = @('reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade')
$skins = @(Get-ChildItem (Join-Path $root 'art\blender\looks') -Filter 'skin_*.py' | Sort-Object Name | ForEach-Object { $_.BaseName })

$who = @($args | Where-Object { -not ([string]$_).StartsWith('--') } | ForEach-Object { [string]$_ })
$more = @($args | Where-Object { ([string]$_).StartsWith('--') } | ForEach-Object { [string]$_ })
if ($who.Count -eq 0 -or $who -contains 'all') { $who = $classes + $skins }
elseif ($who -contains 'classes') { $who = $classes }
elseif ($who -contains 'skins') { $who = $skins }
# which views: fights, camp and portraits unless the extra arguments name one
$modes = @('fight', '--camp', '--portrait')
if ($more -contains '--camp' -or $more -contains '--portrait') { $modes = @('given') }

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
Write-Host "Rendering: $($who -join ' ')"
$t0 = Get-Date
$n = 0
$total = $who.Count * $modes.Count
foreach ($w in $who) {
  $sel = if ($w -like 'skin_*') { "--skin=$w" } else { "--class=$w" }
  foreach ($mode in $modes) {
    $n++
    $ex = @()
    if ($mode -ne 'fight' -and $mode -ne 'given') { $ex += $mode }
    $ex += $more
    Write-Host ''
    Write-Host ("=== [{0}/{1}] {2} {3}   ({4:N0} min so far) ===" -f $n, $total, $w, ($ex -join ' '), ((Get-Date) - $t0).TotalMinutes)
    & $blender --background --factory-startup --python-exit-code 1 --python "$root\art\blender\pieces.py" '--' $sel '--gpu' '--grit=heavy' '--samples=32' @ex
    if ($LASTEXITCODE -ne 0) {
      Write-Host ''
      Write-Host "=== Rendering stopped with an error at $w $($ex -join ' '): see the messages above. ==="
      Write-Host '=== Run the same command again to carry on from where it stopped. ==='
      exit 1
    }
  }
}
Write-Host ''
Write-Host ("=== All pieces rendered ({0:N0} min). ===" -f ((Get-Date) - $t0).TotalMinutes)
