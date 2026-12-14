@echo off
rem Zips the rendered skin pieces for Claude: .\tools\skins\gen\zip_pieces.bat
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0zip_pieces.ps1"
