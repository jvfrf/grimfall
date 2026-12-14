"""
Portrait copies of the hero .blends: art/blender/portrait/<same name>.blend, made from the sprite .blends and used
only for portraits (art/blender/pieces.py --portrait), so nothing done for a portrait can change a sprite.

What a portrait copy changes, at its own frame (PORTRAIT_FRAME, stored as the 'portrait' animation):
  - a portrait stance: hips, spine and neck as in the first idle frame, the arms hanging relaxed at the sides
    (a little out from the body, elbows slightly bent), so hands and short weapons drop below the bust;
  - weapons that would still cross the face (a great axe, a maul, a javelin) are swung to whichever of a few
    turns about the hand covers the head least (most often down along the leg).
Skin poking through what is worn is handled when the portrait is rendered (pieces.py inflate_worn), after a skin's
look is applied, so it fits the skin's own pieces too.

  blender --background --python art/blender/portrait_blends.py -- [--class=reaver] [--only=reaver_medium,...]
Every .blend art/pieces.json names for a class (tiers, mains, offs) gets its copy. Run it again after a sprite
.blend is rebuilt.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402

PORTRAIT_FRAME = 900
OUT = os.path.join(G.ROOT, 'art', 'blender', 'portrait')
ARMS = {  # degrees, from the rest A-pose: the upper arm in toward the side, the forearm a little forward
    'Shoulder.L': (4, 22, 4), 'Shoulder.R': (4, -22, -4),
    'Elbow.L': (-18, 0, 0), 'Elbow.R': (-18, 0, 0),
    'Hand.L': (0, 0, 0), 'Hand.R': (0, 0, 0),
}
ARMS_DOWN = os.environ.get('GRIM_ARMS_DOWN', '1') == '1'   # hands (and most weapons) drop below the bust
HELD = ('Axe', 'Mace', 'Bow', 'Javelin', 'Blade', 'Staff', 'Wand', 'Rod', 'Scepter', 'Katar.L', 'Katar.R',
        'Off', 'Orb', 'Skull', 'Shield')
TURNS = [(0, 0, 0), (180, 0, 0), (120, 0, 0), (-120, 0, 0), (90, 0, 0), (-90, 0, 0), (0, 90, 0), (0, -90, 0)]
ANGLE, ELEV = -22.0, 6.0   # as pieces.py's portrait camera


def view_xy(p):
    """A world point as the portrait camera sees it (x across, y up): it looks along +y, tilted down by ELEV.
    (The figure itself is turned by ANGLE through its Facing while measuring.)"""
    e = math.radians(ELEV)
    return (p.x, p.z * math.cos(e) + p.y * math.sin(e))


def screen_box(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for v in me.vertices:
            x, y = view_xy(mw @ v.co)
            xs.append(x)
            ys.append(y)
        ev.to_mesh_clear()
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def overlap(a, b):
    if not a or not b:
        return 0.0
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def key_all(pivots, frame):
    for o in pivots:
        o.keyframe_insert('rotation_euler', frame=frame)
        o.keyframe_insert('location', frame=frame)


def make(name):
    src = os.path.join(G.ROOT, 'art', 'blender', f'{name}.blend')
    bpy.ops.wm.open_mainfile(filepath=src)
    sc = bpy.context.scene
    anims = json.loads(sc['grimfall_anims'])
    pivots = [o for o in bpy.data.objects if o.type == 'EMPTY' and o.animation_data and o.animation_data.action]
    sc.frame_set(anims['idle'][0])
    idle = {o.name: (o.location.copy(), o.rotation_euler.copy()) for o in pivots}
    sc.frame_set(PORTRAIT_FRAME)
    for o in pivots:
        loc, rot = idle[o.name]
        o.location, o.rotation_euler = loc, rot
        if ARMS_DOWN and o.name in ARMS:
            o.rotation_euler = Euler([math.radians(a) for a in ARMS[o.name]])
    key_all(pivots, PORTRAIT_FRAME)
    sc.frame_set(PORTRAIT_FRAME)
    bpy.context.view_layer.update()

    # the head as the camera sees it, a little enlarged; weapons that cross it are turned away
    facing = bpy.data.objects['Facing']
    turned = facing.rotation_euler.copy()
    facing.rotation_euler = Euler((0, 0, math.radians(ANGLE)))
    bpy.context.view_layer.update()
    head = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name == 'Neck']
    hb = screen_box(head)
    if hb:
        pad = 0.04
        hb = (hb[0] - pad, hb[1] - pad, hb[2] + pad, hb[3] + 0.02)
    for pv in [bpy.data.objects[n] for n in HELD if n in bpy.data.objects]:
        meshes = [o for o in pv.children_recursive if o.type == 'MESH']
        if not meshes:
            continue
        base = pv.rotation_euler.copy()
        best, best_cover = None, None
        for t in TURNS:
            pv.rotation_euler = Euler([base[i] + math.radians(t[i]) for i in range(3)])
            bpy.context.view_layer.update()
            cover = overlap(hb, screen_box(meshes))
            if best_cover is None or cover < best_cover - 1e-6:
                best, best_cover = t, cover
            if cover == 0 and t == (0, 0, 0):
                break
        pv.rotation_euler = Euler([base[i] + math.radians(best[i]) for i in range(3)])
        pv.keyframe_insert('rotation_euler', frame=PORTRAIT_FRAME)
        if best != (0, 0, 0):
            print(f'  {name}: {pv.name} turned {best} (covers the head {best_cover:.4f})')
    facing.rotation_euler = turned
    anims['portrait'] = [PORTRAIT_FRAME, PORTRAIT_FRAME]
    sc['grimfall_anims'] = json.dumps(anims)
    sc.frame_set(anims['idle'][0])
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f'{name}.blend'), copy=True)
    print(f'{name} -> art/blender/portrait/{name}.blend', flush=True)


def main():
    args = G.script_args()
    opt = {a.split('=')[0][2:]: a.split('=', 1)[1] for a in args if a.startswith('--') and '=' in a}
    plan = json.load(open(os.path.join(G.ROOT, 'art', 'pieces.json')))
    names = set()
    for cls, spec in plan.items():
        if cls.startswith('_') or ('class' in opt and cls != opt['class']):
            continue
        for pose in spec['poses'].values():
            names.update(pose['tiers'].values())
            names.update(pose.get('main', {}).values())
            names.update(pose.get('off', {}).values())
    if 'only' in opt:
        names &= set(opt['only'].split(','))
    for n in sorted(names):
        make(n)


main()
