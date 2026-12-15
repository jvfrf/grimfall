# Zips renders for Claude to bring across, one zip per group, into _outgoing\. Run it through zip_pieces.bat.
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

if ($args.Count -gt 0 -and $args[0] -eq 'painted') {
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
