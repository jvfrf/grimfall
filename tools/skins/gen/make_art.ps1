# The game's final art, start to finish, on this PC (run it through make_art.bat):
#   1. every hero piece rendered in the D2 look (heavy grit, carved faces): six classes and every skin, for
#      fights, the camp and portraits                                           render_pieces.bat
#   2. the portraits rendered whole and large, for painting                   render_outfits.bat portraits
#   3. the portraits painted (SDXL at strength 0.7, ControlNet 0.8, 24 steps) and cut back into the pieces
#                                                                              detail_pieces.bat portraits --apply
#   4. everything zipped for Claude to bring across                           zip_pieces.bat final
# Sprites are not painted (grit only: chosen 2026-12-14). Each step skips what's already done, so stopping (close
# the window or Ctrl+C) and running make_art.bat again carries on where it stopped.
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$t0 = Get-Date
$steps = @(
  @{ name = '1/4 Rendering every piece (grit and faces)'; run = { & powershell -NoProfile -ExecutionPolicy Bypass -File "$here\render_pieces.ps1" } },
  @{ name = '2/4 Rendering the portraits whole, for painting'; run = { & powershell -NoProfile -ExecutionPolicy Bypass -File "$here\render_outfits.ps1" portraits } },
  @{ name = '3/4 Painting the portraits'; run = { & "$here\detail_pieces.bat" portraits --apply } },
  @{ name = '4/4 Zipping for Claude'; run = { & powershell -NoProfile -ExecutionPolicy Bypass -File "$here\zip_pieces.ps1" final } }
)
$skip = 0
if ($args.Count -gt 0 -and [string]$args[0] -match '^--from=(\d)$') { $skip = [int]$Matches[1] - 1 }
foreach ($s in ($steps | Select-Object -Skip $skip)) {
  Write-Host ''
  Write-Host ("######## {0}   ({1:N0} min so far) ########" -f $s.name, ((Get-Date) - $t0).TotalMinutes)
  & $s.run
  if ($LASTEXITCODE -ne 0) {
    Write-Host ''
    Write-Host "######## Stopped at: $($s.name). See the messages above; run make_art.bat again to carry on. ########"
    exit 1
  }
}
Write-Host ''
Write-Host ("######## All done in {0:N1} h. Tell Claude the zips in _outgoing are ready. ########" -f ((Get-Date) - $t0).TotalHours)
