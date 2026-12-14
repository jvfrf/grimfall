"""
Rebuilds figure .blend files without rendering any frames: runs reaver.py or heroes.py with render_sprite
swapped for a stand-in that sets up the camera, lights and render settings exactly as render_sprite does and
saves the .blend. For after a model change, before pieces.py renders the pieces.

blender --background --python art/blender/rebuild.py -- --script=reaver [the script's own options]
  e.g. --script=reaver --tier=light,medium,heavy --weapon=axe,sword,dagger,mace,great_axe,maul
"""
import json
import math
import os
import runpy
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
import bpy  # noqa: E402

script = next((a.split('=', 1)[1] for a in G.script_args() if a.startswith('--script=')), 'reaver')
# --out=<dir>: save every figure there as <render name>.blend, those without a .blend of their own too (for checks)
OUT = next((a.split('=', 1)[1] for a in G.script_args() if a.startswith('--out=')), None)


def save_only(name, fig, animator, cell, facings=('ur', 'dl', 'front'), preview=False, samples=96, anchor_frac=0.8, blend_name=None,
              px_per_m=None, anims=None, angles=None):
    if OUT:
        os.makedirs(OUT, exist_ok=True)
    elif not blend_name:
        print('skipped (no .blend):', name)
        return
    px = px_per_m or G.PX_PER_M
    el = math.radians(G.ELEVATION)
    anchor_y = round(cell * anchor_frac)
    G.lights()
    G.camera(cell, cell, (0, 0, (anchor_y - cell / 2) / (math.cos(el) * px)), px)
    G.render_settings(samples, False)
    if anims:
        animator.anims = {k: v for k, v in animator.anims.items() if k in anims}
    bpy.context.scene['grimfall_anims'] = json.dumps(animator.anims)
    path = os.path.join(OUT, f'{name}.blend') if OUT else os.path.join(G.ROOT, 'art', 'blender', blend_name)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print('saved', path)


G.render_sprite = save_only
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'{script}.py'), run_name='__main__')
