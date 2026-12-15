@echo off
rem Renders whole outfits, large, for the detail pass (art\blender\pieces.py --outfits), on the graphics card.
rem   .\tools\skins\gen\render_outfits.bat reaver                               every pose of a class (fights)
rem   .\tools\skins\gen\render_outfits.bat reaver --pose=1h --anims=attack      a quick trial
rem   .\tools\skins\gen\render_outfits.bat reaver --portrait                    portraits (--camp: the camp)
rem   .\tools\skins\gen\render_outfits.bat skin_006                             a skin
rem   .\tools\skins\gen\render_outfits.bat portraits                            every class's and skin's portraits
rem   .\tools\skins\gen\render_outfits.bat all                                  every class and skin: fights, camp, portraits
rem Stopping and resuming: run the same command again; finished outfits are skipped.
rem Output: art\renders\outfits\<pose>\   Progress: art\renders\pieces\_progress.log
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0render_outfits.ps1" %*
