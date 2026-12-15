@echo off
rem The detail pass on layered pieces: SDXL paints detail over whole outfits, cut back into the pieces.
rem   .\tools\skins\gen\detail_pieces.bat reaver_1h            a trial: a few frames side by side, timed, in art\renders\detail_trial\
rem   .\tools\skins\gen\detail_pieces.bat reaver_1h --apply    paint the whole pose into art\renders\pieces_painted\
rem   .\tools\skins\gen\detail_pieces.bat all --apply          everything with outfits rendered
rem Needs the outfits first:  .\tools\skins\gen\render_outfits.bat reaver
rem Stopping and resuming: run the same command again.
if "%SKIN_GEN_DIR%"=="" set "SKIN_GEN_DIR=%USERPROFILE%\skin_gen"
"%SKIN_GEN_DIR%\venv\Scripts\python.exe" "%~dp0detail_pieces.py" %*
