"""
Renders a skin: the copies of a class's figures in art/blender/skins/ (made by tools/skins/new-skin.mjs),
after their look was changed in Blender. Each figure is rendered exactly as its original was (same
camera, frames and facings), plus its camp version, so the game can swap the skin in.

blender --background --python art/blender/render_skin.py -- --skin=skin_000 [--only=reaver_light,...]
        [--no-camp] [--preview]

  --skin      which skin (its number in data/skins.json)
  --only      just these figures (names without the skin_NNN_ prefix)
  --no-camp   skip the camp versions
  --preview   a few big frames to art/renders/preview/ to check the look first

Renders to art/renders/skin_NNN_<figure>/ and art/renders/skin_NNN_<figure>_camp/. Then import them:
node tools/skins/add-skins.mjs skin_NNN

How it works: each .blend keeps the figure's animation, lights, camera and render settings as saved when
the original was rendered (grim.render_sprite). The frames of each animation are found from the original's
sprite sheet (packages/client/src/sprites/<figure>.json): animations are keyed back to back from frame 1
with a gap of 10 (grim.Animator). The camp version is the same figure facing the camera at the camp's scale.
Change materials, colours and add or remove pieces freely; don't change the rig, the animation or the camera.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
import bpy  # noqa: E402
from mathutils import Euler  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args


def opt(name, default=None):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1]
    return default


SKIN = opt('skin')
if not SKIN:
    raise SystemExit('Name the skin: -- --skin=skin_000')
ONLY = [x for x in (opt('only') or '').split(',') if x]
SKINS_DIR = os.path.join(G.ROOT, 'art', 'blender', 'skins')
SHEETS = os.path.join(G.ROOT, 'packages', 'client', 'src', 'sprites')
CAMP = {'cell': 112, 'px_per_m': 42, 'anchor_frac': 0.86, 'angle': -10.0}


def sheet(name):
    path = os.path.join(SHEETS, f'{name}.json')
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return json.load(fh)


def ranges(js):
    """Each animation's (first, last) frame, from the original sheet's frame counts (grim.Animator's layout)."""
    counts, order = {}, []
    for key, row in js['rows'].items():
        anim = key.split(':')[1]
        if anim not in counts:
            counts[anim] = row['frames']
            order.append(anim)
    out, start = {}, 1
    for anim in order:
        out[anim] = (start, start + counts[anim] - 1)
        start += counts[anim] + 10
    return out


def facings_of(js):
    seen = []
    for key in js['rows']:
        f = key.split(':')[0]
        if f not in seen:
            seen.append(f)
    return seen


def render(name, facings, anims, cell, anchor, angles=None):
    """Renders the open figure's frames to art/renders/<name>/ with meta.json, like grim.render_sprite."""
    out = os.path.join(G.ROOT, 'art', 'renders', 'preview' if PREVIEW else '', name)
    os.makedirs(out, exist_ok=True)
    sc = bpy.context.scene
    facing = bpy.data.objects['Facing']
    if PREVIEW:
        sc.cycles.samples = 24
        sc.render.resolution_percentage = 400
    for f_name in facings:
        for anim, (s, e) in anims.items():
            for f in range(s, e + 1):
                if PREVIEW and (f - s) not in ((0,) if anim == 'idle' else (0, (e - s) // 2)):
                    continue
                sc.frame_set(f)
                facing.rotation_euler = Euler((0, 0, math.radians((angles or {}).get(f_name, G.FACING_DEG.get(f_name, 0.0)))))
                sc.render.filepath = os.path.join(out, f'{f_name}_{anim}_{f - s:02d}.png')
                bpy.ops.render.render(write_still=True)
    with open(os.path.join(out, 'meta.json'), 'w') as fh:
        json.dump({'cell': cell, 'anchor': anchor, 'facings': list(facings), 'anims': {a: e - s + 1 for a, (s, e) in anims.items()}}, fh, indent=1)
    print('rendered', name, '->', out)


def camp_camera():
    """The camp's camera: the figure larger and its feet lower in a taller cell (as grim.render_sprite sets it)."""
    for ob in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        bpy.data.objects.remove(ob, do_unlink=True)
    cell, px = CAMP['cell'], CAMP['px_per_m']
    anchor_y = round(cell * CAMP['anchor_frac'])
    target_z = (anchor_y - cell / 2) / (math.cos(math.radians(G.ELEVATION)) * px)
    G.camera(cell, cell, (0, 0, target_z), px)
    return [cell / 2, anchor_y]


prefix = f'{SKIN}_'
files = sorted(f for f in os.listdir(SKINS_DIR) if f.startswith(prefix) and f.endswith('.blend'))
if not files:
    raise SystemExit(f'No figures for {SKIN} in art/blender/skins/: make it with tools/skins/new-skin.mjs')
for f in files:
    figure = f[len(prefix):-len('.blend')]
    if ONLY and figure not in ONLY:
        continue
    js = sheet(figure)
    if not js:
        print('skipping', figure, '(no original sprite sheet to match)')
        continue
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SKINS_DIR, f))
    anims = ranges(js)
    render(f'{SKIN}_{figure}', facings_of(js), anims, js['cell'], js['anchor'])
    camp = sheet(f'{figure}_camp')
    if camp and '--no-camp' not in args:
        anchor = camp_camera()
        render(f'{SKIN}_{figure}_camp', ['front'], {'idle': anims['idle']}, CAMP['cell'], anchor, {'front': CAMP['angle']})
print('done: now run  node tools/skins/add-skins.mjs', SKIN)
