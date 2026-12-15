@echo off
rem Renders skins as layered pieces (art\blender\pieces.py) on the graphics card: every body piece, weapon and
rem off-hand in the skin's look, for fights and for the camp.
rem   .\tools\skins\gen\render_pieces.bat                       every skin that has a look recipe, except skin_000
rem   .\tools\skins\gen\render_pieces.bat skin_006 skin_012     just these skins
rem   .\tools\skins\gen\render_pieces.bat skin_006 --redo       render again from scratch (after a recipe changed)
rem
rem Stopping and resuming: close the window or press Ctrl+C at any time, and run the same command again later.
rem Finished pieces are skipped and a piece that was cut off carries on from its last whole frame.
rem Progress: art\renders\pieces\_progress.log   Output: art\renders\pieces\skin_NNN_<class>_<pose>[_camp]\
rem Finds Blender in Program Files; set BLENDER=C:\path\to\blender.exe to use another one.
setlocal EnableDelayedExpansion
set "ROOT=%~dp0..\..\.."
set "SKINS="
set "MORE="
:args
if "%~1"=="" goto args_done
set "ARG=%~1"
if "!ARG:~0,2!"=="--" (set "MORE=!MORE! %1") else (set "SKINS=!SKINS! %1")
shift
goto args
:args_done
if not defined SKINS (
  for %%F in ("%ROOT%\art\blender\looks\skin_*.py") do if /i not "%%~nF"=="skin_000" set "SKINS=!SKINS! %%~nF"
)

set "BLENDER_EXE=%BLENDER%"
if not defined BLENDER_EXE for /f "delims=" %%B in ('dir /b /s /o:n "%ProgramFiles%\Blender Foundation\blender.exe" 2^>nul') do set "BLENDER_EXE=%%B"
if not defined BLENDER_EXE for /f "delims=" %%B in ('where blender 2^>nul') do set "BLENDER_EXE=%%B"
if not defined BLENDER_EXE (
  echo Blender wasn't found in "%ProgramFiles%\Blender Foundation". Set BLENDER to blender.exe, for example:
  echo   $env:BLENDER = "D:\Blender\blender.exe"
  exit /b 1
)
echo Blender: %BLENDER_EXE%
echo Skins:%SKINS%
echo.

for %%S in (%SKINS%) do (
  for %%C in ("" "--camp") do (
    echo === %%S %%~C ===
    "%BLENDER_EXE%" --background --factory-startup --python-exit-code 1 --python "%ROOT%\art\blender\pieces.py" -- --skin=%%S --gpu --grit=heavy --samples=32 %%~C%MORE%
    if errorlevel 1 (
      echo.
      echo === Rendering stopped with an error at %%S %%~C: see the messages above. ===
      echo === Run the same command again to carry on from where it stopped. ===
      exit /b 1
    )
  )
)
echo.
echo === All done:%SKINS% ===
echo Tell Claude the skin pieces are rendered.
