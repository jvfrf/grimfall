@echo off
rem Renders heroes as layered pieces (art\blender\pieces.py) on the graphics card, in the game's look (heavy grit,
rem simple carved faces): every body piece, weapon and off-hand, for fights, the camp and portraits.
rem   .\tools\skins\gen\render_pieces.bat                        every class and every skin (Bloodforged too)
rem   .\tools\skins\gen\render_pieces.bat classes                the six classes only (skins: just the skins)
rem   .\tools\skins\gen\render_pieces.bat reaver skin_006        just these
rem   .\tools\skins\gen\render_pieces.bat reaver --portrait      only portraits (--camp: only the camp)
rem   .\tools\skins\gen\render_pieces.bat skin_006 --redo        render again from scratch (after a recipe changed)
rem
rem Stopping and resuming: close the window or press Ctrl+C at any time, and run the same command again later.
rem Pieces already rendered in this look are skipped; renders from before the grit are done again.
rem Progress: art\renders\pieces\_progress.log   Output: art\renders\pieces\[skin_NNN_]<class>_<pose>[_camp or _portrait]\
rem Finds Blender in Program Files; set BLENDER=C:\path\to\blender.exe to use another one.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0render_pieces.ps1" %*
