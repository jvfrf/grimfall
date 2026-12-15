@echo off
rem Renders whole outfits, large, for the detail pass (art\blender\pieces.py --outfits), on the graphics card.
rem   .\tools\skins\gen\render_outfits.bat reaver                    every pose of a class (fights)
rem   .\tools\skins\gen\render_outfits.bat skin_006 --camp           a skin's camp poses
rem   .\tools\skins\gen\render_outfits.bat reaver --portrait         portraits
rem   .\tools\skins\gen\render_outfits.bat reaver --pose=1h --anims=attack     a quick trial
rem   .\tools\skins\gen\render_outfits.bat all                       every class and skin: fights, camp and portraits
rem Stopping and resuming: run the same command again; finished outfits are skipped.
rem Output: art\renders\outfits\<pose>\   Progress: art\renders\pieces\_progress.log
setlocal EnableDelayedExpansion
set "ROOT=%~dp0..\..\.."
set "WHO=%~1"
if "%WHO%"=="" (
  echo Name a class, a skin or all, e.g.  .\tools\skins\gen\render_outfits.bat reaver
  exit /b 1
)
shift
set "MORE="
:more
if "%~1"=="" goto args_done
set "MORE=!MORE! %1"
shift
goto more
:args_done

set "BLENDER_EXE=%BLENDER%"
if not defined BLENDER_EXE for /f "delims=" %%B in ('dir /b /s /o:n "%ProgramFiles%\Blender Foundation\blender.exe" 2^>nul') do set "BLENDER_EXE=%%B"
if not defined BLENDER_EXE for /f "delims=" %%B in ('where blender 2^>nul') do set "BLENDER_EXE=%%B"
if not defined BLENDER_EXE (
  echo Blender wasn't found in "%ProgramFiles%\Blender Foundation". Set BLENDER to blender.exe.
  exit /b 1
)

if /i "%WHO%"=="all" (
  set "LIST=reaver huntress pyromancer gravecaller templar shadowblade"
  for %%F in ("%ROOT%\art\blender\looks\skin_*.py") do set "LIST=!LIST! %%~nF"
  for %%W in (!LIST!) do (
    for %%C in ("" "--camp" "--portrait") do (
      call :one %%W %%~C
      if errorlevel 1 exit /b 1
    )
  )
  echo === All outfits rendered. Tell Claude. ===
  exit /b 0
)
call :one %WHO% %MORE%
exit /b %errorlevel%

:one
set "W=%~1"
set "SEL=--class=%W%"
if /i "%W:~0,5%"=="skin_" set "SEL=--skin=%W%"
echo === %* ===
"%BLENDER_EXE%" --background --factory-startup --python-exit-code 1 --python "%ROOT%\art\blender\pieces.py" -- %SEL% --outfits --gpu --samples=32 %2 %3 %4 %5 %6
if errorlevel 1 (
  echo === Stopped with an error at %*: run the same command again to carry on. ===
  exit /b 1
)
exit /b 0
