@echo off
rem The detail pass: SDXL paints a light layer of detail over a skin's Blender frames, keeping every pixel's place.
rem   .\tools\skins\gen\detail.bat skin_000 --only=reaver_medium --strength=0.3,0.45 --anims=idle,attack   (a trial)
rem   .\tools\skins\gen\detail.bat skin_000 --apply --strength=0.4                                          (the real thing)
rem Needs the large frames first:  .\tools\skins\gen\render_skin.bat skin_000 --hd
if "%SKIN_GEN_DIR%"=="" set "SKIN_GEN_DIR=%USERPROFILE%\skin_gen"
"%SKIN_GEN_DIR%\venv\Scripts\python.exe" "%~dp0detail.py" %*
