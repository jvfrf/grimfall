# Zips renders for Claude to bring across, one zip per group, into _outgoing\. Run it through zip_pieces.bat.
#   zip_pieces.bat final      the finished art (grit pieces and painted portraits): one group per pose, in parts
#   zip_pieces.bat            the rendered skin pieces (art\renders\pieces\skin_*): one zip per skin
#   zip_pieces.bat painted    the detail pass: art\renders\pieces_painted\<pose> (one zip per pose) and the trial
#                             pictures in art\renders\detail_trial (one zip)
# Groups already zipped (a .ok file beside the zip) are skipped, so it can be stopped and run again; zips of the
# detail pass are made again each time (they change as painting goes on).
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$out = Join-Path $repo '_outgoing'
New-Item -ItemType Directory -Force $out | Out-Null
Get-ChildItem $out -Filter '*.part' -ErrorAction SilentlyContinue | Remove-Item -ErrorAction SilentlyContinue
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

function Zip-Group([string]$zip, [string]$base, [System.IO.DirectoryInfo[]]$dirs, [bool]$again) {
  if (-not $again -and (Test-Path "$zip.ok")) { Write-Host "$(Split-Path $zip -Leaf) already zipped"; return }
  if (Test-Path $zip) { Remove-Item $zip }
  if (Test-Path "$zip.ok") { Remove-Item "$zip.ok" }
  $z = [System.IO.Compression.ZipFile]::Open($zip, 'Create')
  try {
    foreach ($d in $dirs) {
      Get-ChildItem $d.FullName -Recurse -File -Force | ForEach-Object {
        $rel = $_.FullName.Substring($base.Length + 1).Replace('\', '/')
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $_.FullName, $rel, 'NoCompression') | Out-Null
      }
    }
  } finally { $z.Dispose() }
  Set-Content "$zip.ok" (Get-Item $zip).Length
  Write-Host ("{0} zipped: {1:N0} MB" -f (Split-Path $zip -Leaf), ((Get-Item $zip).Length / 1MB))
}

# A group in parts of at most 18 MB (<name>_NN.zip), small enough to bring across one by one; <name>.ok when all done.
function Zip-Parts([string]$name, [string]$base, [System.IO.FileInfo[]]$files) {
  $ok = Join-Path $out "$name.ok"
  if (Test-Path $ok) { Write-Host "$name already zipped"; return }
  Get-ChildItem $out -Filter "$($name)_??.zip" -ErrorAction SilentlyContinue | Remove-Item
  $part = 0
  $size = 0
  $z = $null
  $parts = @()
  try {
    foreach ($f in $files) {
      if ($null -eq $z -or ($size -gt 0 -and $size + $f.Length -gt 18MB)) {
        if ($z) { $z.Dispose() }
        $part++
        $zip = Join-Path $out ('{0}_{1:D2}.zip' -f $name, $part)
        $z = [System.IO.Compression.ZipFile]::Open($zip, 'Create')
        $parts += $zip
        $size = 0
      }
      $rel = $f.FullName.Substring($base.Length + 1).Replace('\', '/')
      [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $f.FullName, $rel, 'NoCompression') | Out-Null
      $size += $f.Length
    }
  } finally { if ($z) { $z.Dispose() } }
  Set-Content $ok ($parts.Count)
  Write-Host ("{0}: {1} part(s)" -f $name, $parts.Count)
}

if ($args.Count -gt 0 -and $args[0] -eq 'final') {
  # the game's art after the D2 pass: every rendered pose's pieces (fights and camp, with grit and faces) and the
  # painted portraits. Poses still rendering or painting are refused.
  $look = 'grit=heavy faces=1'
  $pieces = Join-Path $repo 'art\renders\pieces'
  $painted = Join-Path $repo 'art\renders\pieces_painted'
  $bad = @()
  foreach ($d in Get-ChildItem $pieces -Directory) {
    $src = if ($d.Name -like '*_portrait') { Join-Path $painted $d.Name } else { $d.FullName }
    $base = if ($d.Name -like '*_portrait') { $painted } else { $pieces }
    $sub = @(Get-ChildItem $src -Directory -ErrorAction SilentlyContinue)
    $stale = @($sub | Where-Object { -not (Test-Path (Join-Path $_.FullName '.done')) -or
      ((Get-Content (Join-Path $_.FullName '.look') -ErrorAction SilentlyContinue) -ne $look) })
    if ($sub.Count -eq 0) { $bad += "$($d.Name) (not there)"; continue }
    if ($stale.Count -gt 0) { $bad += "$($d.Name) ($(($stale | Select-Object -First 3 | ForEach-Object { $_.Name }) -join ' '))"; continue }
    if ($d.Name -like '*_portrait') {
      if (-not (Test-Path (Join-Path $src '.painted'))) { $bad += "$($d.Name) (not painted yet)"; continue }
    }
    Zip-Parts "final_$($d.Name)" $base @(Get-ChildItem $src -Recurse -File -Force)
  }
  if ($bad.Count -gt 0) {
    Write-Host ''
    Write-Host "Not zipped (not finished in the new look yet): $($bad -join ', ')"
    Write-Host 'Finish them (make_art.bat carries on where it stopped), then zip again.'
    exit 1
  }
} elseif ($args.Count -gt 0 -and $args[0] -eq 'painted') {
  $root = Join-Path $repo 'art\renders\pieces_painted'
  if (Test-Path $root) {
    foreach ($d in Get-ChildItem $root -Directory) { Zip-Group (Join-Path $out "painted_$($d.Name).zip") $root @($d) $true }
  }
  $trial = Join-Path $repo 'art\renders\detail_trial'
  if (Test-Path $trial) { Zip-Group (Join-Path $out 'detail_trial.zip') (Join-Path $repo 'art\renders') @(Get-Item $trial) $true }
} else {
  $root = Join-Path $repo 'art\renders\pieces'
  $skins = Get-ChildItem $root -Directory -Filter 'skin_*' | ForEach-Object { ($_.Name -split '_')[0..1] -join '_' } | Sort-Object -Unique
  foreach ($s in $skins) {
    Zip-Group (Join-Path $out "$s.zip") $root @(Get-ChildItem $root -Directory -Filter "$($s)_*") $false
  }
}
Write-Host 'All zipped. Tell Claude the zips are ready.'
