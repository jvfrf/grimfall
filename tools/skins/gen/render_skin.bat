@echo off
rem Renders a skin in Blender from its look recipe (art\blender\looks\skin_NNN.py) and packs it into the game.
rem   .\tools\skins\gen\render_skin.bat skin_000                      every figure of the skin, on the graphics card
rem   .\tools\skins\gen\render_skin.bat skin_000 --only=reaver_medium  just one figure
rem   .\tools\skins\gen\render_skin.bat skin_000 --preview             a few big frames in art\renders\preview\ to check the look
rem A long run can be stopped and started again: figures already rendered are skipped.
rem Finds Blender in Program Files; set BLENDER=C:\path\to\blender.exe to use another one.
setlocal
set "ROOT=%~dp0..\..\.."
if "%~1"=="" (
  echo Name the skin, e.g.  .\tools\skins\gen\render_skin.bat skin_000
  exit /b 1
)
set "SKIN=%~1"
shift
set "MORE="
:more
if "%~1"=="" goto found_args
set "MORE=%MORE% %1"
shift
goto more
:found_args

set "BLENDER_EXE=%BLENDER%"
if not defined BLENDER_EXE for /f "delims=" %%B in ('dir /b /s /o:n "%ProgramFiles%\Blender Foundation\blender.exe" 2^>nul') do set "BLENDER_EXE=%%B"
if not defined BLENDER_EXE for /f "delims=" %%B in ('where blender 2^>nul') do set "BLENDER_EXE=%%B"
if not defined BLENDER_EXE (
  echo Blender wasn't found in "%ProgramFiles%\Blender Foundation". Set BLENDER to blender.exe, for example:
  echo   $env:BLENDER = "D:\Blender\blender.exe"
  exit /b 1
)
echo Blender: %BLENDER_EXE%

"%BLENDER_EXE%" --background --factory-startup --python-exit-code 1 --python "%ROOT%\art\blender\render_skin.py" -- --skin=%SKIN% --gpu --skip-done%MORE%
if errorlevel 1 (
  echo.
  echo === Rendering stopped with an error: see the messages above. ===
  exit /b 1
)
echo %MORE% | findstr /c:"--preview" >nul && (
  echo Preview frames are in art\renders\preview\
  exit /b 0
)
where npm >nul 2>nul || (
  echo Rendered. Node.js isn't installed here, so the sheets weren't packed: tell Claude the renders are ready.
  exit /b 0
)
pushd "%ROOT%"
call npm run skins:add -- %SKIN% --skin-palette
popd
