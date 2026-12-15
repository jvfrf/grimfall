@echo off
rem Zips renders for Claude to bring across, into _outgoing\:
rem   .\tools\skins\gen\zip_pieces.bat final      the finished art: grit pieces and painted portraits, every pose
rem   .\tools\skins\gen\zip_pieces.bat            the rendered skin pieces, one zip per skin
rem   .\tools\skins\gen\zip_pieces.bat painted    the detail pass: painted pieces (one zip per pose) and the trial pictures
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0zip_pieces.ps1" %*
