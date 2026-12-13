"""
Renders a skin from the class's own Blender figures. Two ways to give a skin its look:
  - a look recipe, art/blender/looks/skin_NNN.py (see looks/kit.py): each of the class's figures
    (art/blender/<class>_*.blend) is opened, the recipe changes its materials and adds pieces, and it is
    rendered. Nothing is saved, so the recipe can be changed and the skin rendered again at any time.
  - or copies of the figures in art/blender/skins/ (made by tools/skins/new-skin.mjs --blender),
    after their look was changed by hand in Blender.
The recipe wins when a skin has both. Each figure is rendered exactly as its original was (same
camera, frames and facings), plus its camp version, so the game can swap the skin in.

blender --background --python art/blender/render_skin.py -- --skin=skin_000 [--only=reaver_light,...]
        [--no-camp] [--preview] [--gpu] [--skip-done] [--hd] [--anims=idle,attack]

  --skin      which skin (its number in data/skins.json)
  --only      just these figures (names without the skin_NNN_ prefix)
  --no-camp   skip the camp versions
  --preview   a few big frames to art/renders/preview/ to check the look first
  --gpu       render on the graphics card (OptiX, else CUDA, else HIP/Metal); the CPU otherwise
  --skip-done skip figures already rendered since the look last changed (to resume a long run)
  --hd        also the same frames large (each cell about 768 px) in art/renders_hd/, for the detail pass
              (tools/skins/gen/detail.py), which paints detail on them and shrinks them back into the outline
  --anims=... only these animations (a quick trial); such a render isn't counted as done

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
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'looks'))
import kit as K  # noqa: E402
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


HD = '--hd' in args
ANIMS = [x for x in (opt('anims') or '').split(',') if x]
HD_CELL = 768


def render(name, facings, anims, cell, anchor, angles=None):
    """Renders the open figure's frames to art/renders/<name>/ with meta.json, like grim.render_sprite;
    with --hd, also to art/renders_hd/<name>/ at about 768 px a cell."""
    passes = [] if (HD and ANIMS) else [('renders', 100, None)]  # a trial with --hd --anims: only the large frames
    if HD and not PREVIEW:
        passes.append(('renders_hd', 100 * max(1, round(HD_CELL / cell)), 48))
    for root, percent, samples in passes:
        render_pass(os.path.join(G.ROOT, 'art', root, 'preview' if PREVIEW else '', name), name, facings, anims, cell, anchor, angles, percent, samples)


def render_pass(out, name, facings, anims, cell, anchor, angles, percent, samples):
    os.makedirs(out, exist_ok=True)
    sc = bpy.context.scene
    facing = bpy.data.objects['Facing']
    keep = (sc.render.resolution_percentage, sc.cycles.samples)
    sc.render.resolution_percentage = percent
    if samples:
        sc.cycles.samples = samples
    if PREVIEW:
        sc.cycles.samples = 24
        sc.render.resolution_percentage = 400
    for f_name in facings:
        for anim, (s, e) in anims.items():
            if ANIMS and anim not in ANIMS:
                continue
            for f in range(s, e + 1):
                if PREVIEW and (f - s) not in ((0,) if anim == 'idle' else (0, (e - s) // 2)):
                    continue
                sc.frame_set(f)
                facing.rotation_euler = Euler((0, 0, math.radians((angles or {}).get(f_name, G.FACING_DEG.get(f_name, 0.0)))))
                sc.render.filepath = os.path.join(out, f'{f_name}_{anim}_{f - s:02d}.png')
                bpy.ops.render.render(write_still=True)
    sc.render.resolution_percentage, sc.cycles.samples = keep
    meta = {'cell': cell, 'anchor': anchor, 'facings': list(facings), 'anims': {a: e - s + 1 for a, (s, e) in anims.items()},
            'scale': percent / 100}
    if ANIMS:
        meta['partial'] = ANIMS
    with open(os.path.join(out, 'meta.json'), 'w') as fh:
        json.dump(meta, fh, indent=1)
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


def use_gpu():
    """Cycles on the graphics card if there is one: OptiX (RTX), else CUDA, HIP or Metal."""
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            print('rendering on', kind, ', '.join(d.name for d in gpus))
            return True
    print('no GPU found for Cycles: rendering on the CPU')
    return False


GPU = '--gpu' in args and use_gpu()


def prepare():
    """Per opened file: the GPU if asked, and the original's render settings otherwise untouched."""
    if GPU:
        bpy.context.scene.cycles.device = 'GPU'


def done(name):
    """Rendered already (large too, with --hd), completely, and after the last change to the look (the recipe
    or the kit), so it can be skipped."""
    metas = [os.path.join(G.ROOT, 'art', root, name, 'meta.json') for root in (('renders', 'renders_hd') if HD else ('renders',))]
    if not all(os.path.exists(m) for m in metas):
        return False
    if any('partial' in json.load(open(m)) for m in metas):
        return False
    meta = min(metas, key=os.path.getmtime)
    looks = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'looks')
    changed = max(os.path.getmtime(os.path.join(looks, f)) for f in (f'{SKIN}.py', 'kit.py') if os.path.exists(os.path.join(looks, f)))
    return os.path.getmtime(meta) > changed


skins = json.load(open(os.path.join(G.ROOT, 'data', 'skins.json'), encoding='utf-8'))
if SKIN not in skins:
    raise SystemExit(f'{SKIN} is not in data/skins.json')
CLASS = skins[SKIN]['class']
BLENDS = os.path.join(G.ROOT, 'art', 'blender')
recipe = K.load(SKIN)
prefix = f'{SKIN}_'
if recipe:
    # the class's own figures: <class>_<tier>[_<weapon>].blend (not the shield and second-weapon layers)
    figures = sorted(f[:-len('.blend')] for f in os.listdir(BLENDS)
                     if f.startswith(f'{CLASS}_') and f.endswith('.blend') and '_off_' not in f)
    sources = [(fig, os.path.join(BLENDS, f'{fig}.blend')) for fig in figures]
    print(f'{SKIN}: look recipe art/blender/looks/{SKIN}.py on {len(sources)} {CLASS} figures')
else:
    files = sorted(f for f in os.listdir(SKINS_DIR) if f.startswith(prefix) and f.endswith('.blend')) if os.path.isdir(SKINS_DIR) else []
    if not files:
        raise SystemExit(f'No look for {SKIN}: write art/blender/looks/{SKIN}.py, or copy the figures with tools/skins/new-skin.mjs --blender')
    sources = [(f[len(prefix):-len('.blend')], os.path.join(SKINS_DIR, f)) for f in files]
SKIP_DONE = '--skip-done' in args
for n, (figure, path) in enumerate(sources, 1):
    if ONLY and figure not in ONLY:
        continue
    js = sheet(figure)
    if not js:
        print('skipping', figure, '(no original sprite sheet to match)')
        continue
    camp = sheet(f'{figure}_camp') if '--no-camp' not in args else None
    if SKIP_DONE and not PREVIEW and done(f'{SKIN}_{figure}') and (not camp or done(f'{SKIN}_{figure}_camp')):
        print(f'[{n}/{len(sources)}] {figure}: already rendered')
        continue
    print(f'[{n}/{len(sources)}] {figure}', flush=True)
    bpy.ops.wm.open_mainfile(filepath=path)
    if recipe:
        K.apply(SKIN, figure)
    prepare()
    anims = ranges(js)
    render(f'{SKIN}_{figure}', facings_of(js), anims, js['cell'], js['anchor'])
    if camp:
        anchor = camp_camera()
        render(f'{SKIN}_{figure}_camp', ['front'], {'idle': anims['idle']}, CAMP['cell'], anchor, {'front': CAMP['angle']})
print('done: now run  npm run skins:add --', SKIN)
