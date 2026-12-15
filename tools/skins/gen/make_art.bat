@echo off
rem The game's final art, start to finish (see make_art.ps1): every hero piece rendered with grit and faces on the
rem graphics card, the portraits rendered whole and painted, then everything zipped into _outgoing\ for Claude.
rem   .\tools\skins\gen\make_art.bat              run it all (about 10-12 hours on an RTX 2070 Super)
rem   .\tools\skins\gen\make_art.bat --from=3     start at a later step (here: painting)
rem Stopping and resuming: close the window or press Ctrl+C at any time, then run it again; finished work is skipped.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make_art.ps1" %*
