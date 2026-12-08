"""
Portraits: a head-and-shoulders picture of every hero (each class in each armour tier), every monster
and the camp's people, built from the same models as their sprites.

blender --background --python art/blender/portraits.py                     all of them
blender --background --python art/blender/portraits.py -- --only=pyromancer_medium,plague_rat

Writes packages/client/src/portraits/<name>.png, 128 × 128 with a transparent background (the game puts
them in a frame on a dark ground). Rendered at twice the size and scaled down for clean edges. To redraw
them by hand or with an image generator, `npm run portraits:sheet` packs them into one sheet
(art/portrait-sheet/) and `npm run portraits:import` brings re-renders back, like the items.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Euler, Vector  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import camp as C  # noqa: E402
import heroes as H  # noqa: E402
import monsters as M  # noqa: E402
import monsters2 as M2  # noqa: E402
import reaver as R  # noqa: E402

OUT = os.path.join(G.ROOT, 'packages', 'client', 'src', 'portraits')
SIZE = 128
SS = 2
ELEV = 6.0   # a little above eye level


def hero(cls, tier):
    def build():
        if cls == 'reaver':
            return R.build(tier, 'axe')
        fig, an, _ = H.build(cls, tier)
        return fig, an
    return build


def plain(builder):
    def build():
        G.reset()
        if hasattr(H, 'materials'):
            H.materials()
        return builder()
    return build


SUBJECTS = {}
for _cls in ('reaver', 'huntress', 'pyromancer', 'gravecaller', 'templar', 'shadowblade'):
    for _tier in ('light', 'medium', 'heavy'):
        SUBJECTS[f'{_cls}_{_tier}'] = (hero(_cls, _tier), {})
for _mid, (_build, _cell, _anchor) in {**M.MONSTERS, **M2.MONSTERS}.items():
    SUBJECTS[_mid] = (plain(_build), {})
for _npc, (_build, _angle) in C.NPCS.items():
    SUBJECTS[f'camp_{_npc}'] = (plain(_build), {})

# Framing by hand where the neck rule doesn't fit: (angle, zoom, lift)
FRAMING = {
    'plague_rat': {'angle': -40, 'whole': True},
    'the_bonelord': {'zoom': 1.05},
    'gravewarden': {'zoom': 1.05},
    'blighted_brute': {'zoom': 0.75},
    'rotwood_wolf': {'angle': -40, 'whole': True},
    'grave_hound': {'angle': -40, 'whole': True},
    'rotmother': {'zoom': 0.75},
    'corpse_hulk': {'zoom': 0.75},
    'rat_king': {'angle': -40, 'whole': True},
    'grimfang': {'angle': -40, 'whole': True},
    'old_gullet': {'zoom': 0.7},
}


def mesh_bounds():
    """World-space bounds of everything visible (after the pose is applied)."""
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for ob in bpy.context.scene.objects:
        if ob.type not in ('MESH', 'META', 'CURVE') or ob.hide_render:
            continue
        ev = ob.evaluated_get(dg)
        for c in ev.bound_box:
            w = ev.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def render(name, build):
    fig, an = build()
    f = FRAMING.get(name, {})
    sc = bpy.context.scene
    start = an.anims['idle'][0]
    sc.frame_set(start)
    fig.facing.rotation_euler = Euler((0, 0, math.radians(f.get('angle', -22))))
    bpy.context.view_layer.update()
    lo, hi = mesh_bounds()
    if f.get('whole'):
        center = (lo + hi) / 2
        span = max(hi.x - lo.x, hi.z - lo.z, hi.y - lo.y) * 0.62
    else:
        neck = fig.P['Neck'].matrix_world.translation
        h = max(0.5, neck.z - lo.z)
        span = 0.52 * h / f.get('zoom', 1.0)
        center = Vector((neck.x, neck.y, neck.z + 0.09 * h))
    G.lights()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = span
    el = math.radians(ELEV)
    cam.location = center + Vector((0, -math.cos(el), math.sin(el))) * 30
    cam.rotation_euler = Euler((math.radians(90 - ELEV), 0, 0))
    cam.data.clip_end = 100
    sc.camera = cam
    G.render_settings(64)
    sc.render.resolution_x = sc.render.resolution_y = SIZE * SS
    tmp = os.path.join(G.ROOT, 'art', 'renders', 'portraits', name + '.png')
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    shrink(tmp, os.path.join(OUT, name + '.png'))
    print('portrait', name)


def shrink(src, dst):
    """Half size, averaging with premultiplied alpha so edges stay clean."""
    img = bpy.data.images.load(src)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    rgb = px[..., :3] * px[..., 3:]
    a = px[..., 3:]
    rgb = rgb.reshape(h // SS, SS, w // SS, SS, 3).mean(axis=(1, 3))
    a = a.reshape(h // SS, SS, w // SS, SS, 1).mean(axis=(1, 3))
    out = np.concatenate([np.where(a > 0, rgb / np.maximum(a, 1e-6), 0), a], axis=-1)
    small = bpy.data.images.new('portrait', w // SS, h // SS, alpha=True)
    small.pixels = out.ravel()
    small.filepath_raw = dst
    small.file_format = 'PNG'
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    small.save()


if __name__ == '__main__':
    args = G.script_args()
    only = next((a.split('=', 1)[1].split(',') for a in args if a.startswith('--only=')), None)
    for name, (build, _) in SUBJECTS.items():
        if only and name not in only:
            continue
        render(name, build)
