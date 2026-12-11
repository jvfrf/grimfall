@echo off
rem One-time setup of the local skin generator (ComfyUI + models in %USERPROFILE%\skin_gen).
rem Options: -Flux3  -SkipQwen  -QwenFp8  -Root D:\skin_gen   (see setup_skin_gen.ps1)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_skin_gen.ps1" %*
pause
