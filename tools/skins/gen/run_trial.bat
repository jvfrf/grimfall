@echo off
rem Skin generator trial: renders a few sheets several ways and opens a comparison page.
rem Options: --only k2_whole   --fresh   --skip-fp32   --skin skin_000
setlocal
if "%SKIN_GEN_DIR%"=="" set "SKIN_GEN_DIR=%USERPROFILE%\skin_gen"
"%SKIN_GEN_DIR%\venv\Scripts\python.exe" "%~dp0trial.py" %*
set "REPORT=%~dp0..\..\..\art\skins\_trial\report.html"
if exist "%REPORT%" start "" "%REPORT%"
pause
