# Zips the rendered skin pieces (art\renders\pieces\skin_*) into _outgoing\skin_NNN.zip, one zip per skin, so
# Claude can bring them across in a few files instead of thousands. Run it through zip_pieces.bat.
# Skins already zipped (a .ok file beside the zip) are skipped, so it can be stopped and run again.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$root = Join-Path $repo 'art\renders\pieces'
$out = Join-Path $repo '_outgoing'
New-Item -ItemType Directory -Force $out | Out-Null
Get-ChildItem $out -Filter '*.part' -ErrorAction SilentlyContinue | Remove-Item -ErrorAction SilentlyContinue
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$skins = Get-ChildItem $root -Directory -Filter 'skin_*' | ForEach-Object { ($_.Name -split '_')[0..1] -join '_' } | Sort-Object -Unique
foreach ($s in $skins) {
  $zip = Join-Path $out "$s.zip"
  if (Test-Path "$zip.ok") { Write-Host "$s already zipped"; continue }
  if (Test-Path $zip) { Remove-Item $zip }
  $z = [System.IO.Compression.ZipFile]::Open($zip, 'Create')
  try {
    Get-ChildItem $root -Directory -Filter "$($s)_*" | ForEach-Object {
      Get-ChildItem $_.FullName -Recurse -File -Force | ForEach-Object {
        $rel = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $_.FullName, $rel, 'NoCompression') | Out-Null
      }
    }
  } finally { $z.Dispose() }
  Set-Content "$zip.ok" (Get-Item $zip).Length
  Write-Host ("{0} zipped: {1:N0} MB" -f $s, ((Get-Item $zip).Length / 1MB))
}
Write-Host 'All zipped. Tell Claude the zips are ready.'
