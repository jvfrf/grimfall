"""
Grimfall's inventory art: every item base, the uniques players can find, runes, relics and scrolls,
pre-rendered like Diablo 2's inventory pictures with the shared materials, light and palette.

blender --background --python art/blender/items.py              all of them
blender --background --python art/blender/items.py -- --only=broadsword,ash
blender --background --python art/blender/items.py -- --sheet   also a contact sheet in art/renders/

Writes packages/client/src/items/<id>.png, one picture per item filling its grid shape at 40 px a cell
(a 1×3 sword is 40 × 120). Each item is modelled facing the camera in pixel units (1 px = 1 cm),
rendered at twice its size, scaled down for clean edges, grimed and reduced to the shared palette.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Euler, Vector, mesh_object, sphere, torus, tube, cone  # noqa: E402
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
import ui  # noqa: E402  (palette reduction, grime, lights)

OUT = os.path.join(G.ROOT, 'packages', 'client', 'src', 'items')
CELL = 40
U = 0.01
SS = 2  # render at twice the size, then scale down

ITEMS = {}


def item(id_, cells):
    def wrap(fn):
        ITEMS[id_] = (cells, fn)
        return fn
    return wrap


# ---------------------------------------------------------------- scene and output

def setup():
    ui.setup()
    # Items want their metal to read: a brighter sky for reflections and a stronger key than the frames.
    ramp = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == 'VALTORGB')
    ramp.color_ramp.elements[1].color = (0.20, 0.17, 0.14, 1)
    key = bpy.data.objects['Key']
    key.data.energy = 2.4
    key.rotation_euler = Euler((math.radians(-30), math.radians(-35), 0))  # from the upper left of the picture
    rim = bpy.data.objects['Rim']
    rim.data.energy = 1.2
    rim.rotation_euler = Euler((math.radians(45), math.radians(40), 0))  # a cool edge from the lower right
    rim.data.color = (0.7, 0.8, 1.0)
    extra_materials()


def extra_materials():
    M = G.MAT
    if 'glass' in M:
        return
    M['glass'] = G.material('Glass', (0.05, 0.06, 0.06), rough=0.08, metal=0.3, grit=0.15, bump=0.05, scale=20)
    M['red_liquid'] = G.material('Red draught', (0.35, 0.02, 0.02), rough=0.12, grit=0.2, bump=0.05, emit=(0.5, 0.03, 0.02), emit_strength=0.5)
    M['orange_liquid'] = G.material('Rage draught', (0.45, 0.14, 0.02), rough=0.12, grit=0.2, bump=0.05, emit=(0.7, 0.25, 0.03), emit_strength=0.6)
    M['rune_glow'] = G.material('Rune glow', (0.6, 0.3, 0.06), rough=0.5, grit=0.2, emit=(1.0, 0.55, 0.12), emit_strength=2.2)
    M['hex_glow'] = G.material('Hex glow', (0.3, 0.1, 0.4), rough=0.5, grit=0.2, emit=(0.6, 0.25, 1.0), emit_strength=1.6)
    M['ice'] = G.material('Ice', (0.35, 0.55, 0.75), rough=0.15, metal=0.2, grit=0.2, bump=0.1, emit=(0.2, 0.45, 0.8), emit_strength=0.5)
    M['ruby'] = G.material('Ruby', (0.4, 0.02, 0.03), rough=0.1, metal=0.3, grit=0.1, emit=(0.5, 0.05, 0.05), emit_strength=0.4)
    M['sapphire'] = G.material('Sapphire', (0.04, 0.08, 0.4), rough=0.1, metal=0.3, grit=0.1, emit=(0.1, 0.2, 0.7), emit_strength=0.4)
    M['emerald'] = G.material('Emerald', (0.03, 0.3, 0.08), rough=0.1, metal=0.3, grit=0.1, emit=(0.08, 0.5, 0.15), emit_strength=0.35)
    M['salt'] = G.material('Salt', (0.75, 0.72, 0.66), rough=0.5, grit=0.5, bump=0.4, scale=60)
    M['mirror'] = G.material('Mirror', (0.7, 0.72, 0.75), rough=0.05, metal=1.0, grit=0.2, bump=0.05, scale=20)
    M['char'] = G.material('Charred', (0.04, 0.03, 0.03), rough=0.8, grit=0.6, bump=0.6, scale=20)
    M['ember_core'] = G.material('Ember core', (0.5, 0.12, 0.02), rough=0.6, grit=0.5, bump=0.4, emit=(1.0, 0.3, 0.05), emit_strength=2.5, scale=15)
    M['wax_red'] = G.material('Red wax', (0.4, 0.04, 0.03), rough=0.35, grit=0.3, bump=0.2)
    M['wax_gold'] = G.material('Gold wax', (0.55, 0.38, 0.1), rough=0.35, grit=0.3, bump=0.2)
    M['plume'] = G.material('Plume', (0.35, 0.03, 0.03), rough=0.9, grit=0.5, bump=0.6, scale=30)


def render_item(name, cells, build, samples=48):
    setup()
    build()
    w, h = cells[0] * CELL, cells[1] * CELL
    sc = G.scene()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(w, h) * U
    cam.location = (w * U / 2, h * U / 2, 5)
    sc.camera = cam
    G.render_settings(samples=samples, transparent=True)
    r = sc.render
    r.resolution_x, r.resolution_y = w * SS, h * SS
    r.resolution_percentage = 100
    r.filter_size = 1.2
    path = os.path.join('/tmp', f'grimfall_item_{name}.png')
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h * SS, w * SS, 4)
    bpy.data.images.remove(img)
    px = np.flipud(px)
    # scale down: average premultiplied colour, then divide by coverage again
    pre = px.copy()
    pre[..., :3] *= pre[..., 3:]
    small = pre.reshape(h, SS, w, SS, 4).mean(axis=(1, 3))
    a = small[..., 3:]
    small[..., :3] = np.where(a > 1e-4, small[..., :3] / np.maximum(a, 1e-4), 0)
    small = ui.grime(small, sum(map(ord, name)), 0.18)
    out = ui.quantize(small, dither=5, alpha_cut=0.45)
    os.makedirs(OUT, exist_ok=True)
    save_png(os.path.join(OUT, name + '.png'), out)
    print('wrote', name, w, 'x', h)
    return out


def save_png(path, rgba8):
    h, w, _ = rgba8.shape
    img = bpy.data.images.new('out', w, h, alpha=True)
    img.pixels = (np.flipud(rgba8).astype(np.float32) / 255).ravel()
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


# ---------------------------------------------------------------- building blocks, in pixels

def V3(x, y, z=0.0):
    return Vector((x * U, y * U, z * U))


def plate(pts, depth, mat, z0=0.0, bevel=1.2, subsurf=0, name='Plate'):
    """A flat shape (2D points in px) extruded toward the camera by depth px."""
    bm = bmesh.new()
    vs = [bm.verts.new((x * U, y * U, z0 * U)) for x, y in pts]
    face = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.z += depth * U
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # (subsurf is ignored: subdividing an extruded outline collapses it; a wide bevel rounds it instead)
    ob = mesh_object(f'{name}.{len(bpy.data.objects)}', bm, mat, smooth=True, bevel=bevel * U if bevel else 0.0)
    if bevel:
        ob.modifiers['bevel'].segments = 3
        ob.modifiers['bevel'].limit_method = 'ANGLE'
    return ob


def rod(pts, r, mat, r_end=None, segs=10, name='Rod'):
    return mesh_object(f'{name}.{len(bpy.data.objects)}', tube([V3(*p) for p in pts], r * U, segs=segs, r_end=None if r_end is None else r_end * U), mat)


def ball(x, y, z, r, mat, scale=(1, 1, 1), segs=16, rings=10, name='Ball'):
    return mesh_object(f'{name}.{len(bpy.data.objects)}', sphere(r * U, scale, segs, rings), mat, loc=V3(x, y, z))


def ring_(x, y, z, R, r, mat, rot=(0, 0, 0), scale=(1, 1, 1), arc=360.0, segs=32, name='Ring'):
    return mesh_object(f'{name}.{len(bpy.data.objects)}', torus(R * U, r * U, scale=scale, segs=segs, ring_segs=8, arc=arc), mat, loc=V3(x, y, z), rot=rot)


def dome(x, y, z, r, mat, scale=(1, 1, 1), name='Dome'):
    """Half a sphere whose round side points up the picture (helms, gauntlet knuckles)."""
    return mesh_object(f'{name}.{len(bpy.data.objects)}', G.half_sphere(r * U, scale, 24, 12), mat, loc=V3(x, y, z), rot=(-90, 0, 0))


def cyl(x, y, z, r1, r2, length, mat, rot=(0, 0, 0), segs=16, name='Cyl'):
    return mesh_object(f'{name}.{len(bpy.data.objects)}', cone(r1 * U, r2 * U, length * U, segs), mat, loc=V3(x, y, z), rot=rot)


def rivets(points, r, mat='iron', z=0.0):
    for x, y in points:
        ball(x, y, z, r, mat, scale=(1, 1, 0.6), segs=10, rings=6)


def grip(x, y0, y1, r, mat='leather', wraps=0):
    rod([(x, y0, 0), (x, y1, 0)], r, mat)
    for i in range(wraps):
        y = y0 + (y1 - y0) * (i + 0.5) / wraps
        ring_(x, y, 0, r, r * 0.35, 'strap', rot=(90, 0, 0), segs=12)


# ---------------------------------------------------------------- weapons

@item('dagger', (1, 2))
def dagger():
    cx = 20
    plate([(cx, 77), (cx + 5, 62), (cx + 5.5, 34), (cx - 5.5, 34), (cx - 5, 62)], 2.5, 'steel', bevel=1.4)
    plate([(cx + 0.8, 70), (cx + 0.8, 36), (cx - 0.8, 36), (cx - 0.8, 70)], 2.8, 'iron', bevel=0.3)
    rod([(cx - 11, 31, 1), (cx - 5, 33, 1), (cx + 5, 33, 1), (cx + 11, 31, 1)], 2.2, 'iron')
    grip(cx, 12, 30, 2.8, wraps=4)
    ball(cx, 9, 0, 4, 'brass')


@item('short_sword', (1, 3))
def short_sword():
    cx = 20
    plate([(cx, 117), (cx + 5, 108), (cx + 5, 40), (cx - 5, 40), (cx - 5, 108)], 2.5, 'steel', bevel=1.4)
    plate([(cx + 0.9, 104), (cx + 0.9, 44), (cx - 0.9, 44), (cx - 0.9, 104)], 2.8, 'iron', bevel=0.3)
    rod([(cx - 15, 39, 1), (cx - 12, 36, 1), (cx + 12, 36, 1), (cx + 15, 39, 1)], 2.4, 'iron')
    grip(cx, 13, 34, 2.8, wraps=5)
    ball(cx, 10, 0, 4.5, 'iron')


@item('hand_axe', (1, 3))
def hand_axe():
    rod([(18, 6, 0), (19, 112, 0)], 3.2, 'wood')
    grip(18.3, 6, 30, 3.5, wraps=4)
    # the head: a bearded blade to the right, a small spike behind
    plate([(21, 108), (30, 112), (36, 104), (37, 90), (33, 80), (26, 86), (21, 92)], 3.5, 'steel', bevel=1.3)
    plate([(17, 106), (8, 101), (17, 96)], 3.0, 'iron', bevel=0.8)
    cyl(19, 99, 0, 5, 5, 16, 'iron', rot=(90, 0, 0))
    rivets([(19, 103), (19, 95)], 1.4, 'brass', z=4)


def spikes(cx, cy, r, count, length, mat, start=0.0, width=2.6):
    """Flat spikes around a ball, pointing outward (flanges when long and wide)."""
    for k in range(count):
        a = math.radians(start + 360 * k / count)
        ux, uy = math.cos(a), math.sin(a)
        px, py = -uy * width, ux * width
        base = (cx + ux * (r - 1), cy + uy * (r - 1))
        plate([(base[0] + px, base[1] + py), (cx + ux * (r + length), cy + uy * (r + length)), (base[0] - px, base[1] - py)],
              2.2, mat, z0=-1.1, bevel=0.5)


@item('mace', (1, 3))
def mace():
    rod([(20, 6, 0), (20, 92, 0)], 3.0, 'wood')
    grip(20, 6, 32, 3.4, wraps=4)
    cyl(20, 90, 0, 4.2, 4.2, 5, 'iron', rot=(90, 0, 0))
    ball(20, 102, 0, 7.5, 'iron')
    spikes(20, 102, 7.5, 6, 6, 'iron', start=90, width=2.2)   # six flanges
    ball(20, 113, 0, 2.6, 'iron')


@item('morning_star', (2, 3))
def morning_star():
    cx = 40
    rod([(cx, 5, 0), (cx, 86, 0)], 3.6, 'wood')
    grip(cx, 5, 34, 4.0, wraps=5)
    cyl(cx, 84, 0, 5.5, 4.5, 6, 'blackiron', rot=(90, 0, 0))
    ball(cx, 100, 0, 11, 'blackiron')
    spikes(cx, 100, 11, 10, 8, 'steel', start=90, width=2.4)
    for dx, dy in ((-4, 3), (4, -3), (0, 0)):   # spikes facing the viewer
        ball(cx + dx, 100 + dy, 9.5, 1.8, 'steel')


@item('flail', (2, 3))
def flail():
    rod([(28, 5, 0), (28, 58, 0)], 3.4, 'wood')
    grip(28, 5, 30, 3.8, wraps=4)
    cyl(28, 59, 0, 4.5, 4.5, 5, 'iron', rot=(90, 0, 0))
    # the chain, swinging out to the right
    for k in range(7):
        t = (k + 1) / 8
        ball(28 + 22 * t * t, 62 + 30 * t, 0, 2.3, 'iron', scale=(1, 1.4, 1))
    ball(54, 102, 0, 10, 'iron')
    spikes(54, 102, 10, 9, 7, 'steel', start=60, width=2.3)


@item('war_axe', (2, 3))
def war_axe():
    rod([(40, 5, 0), (40, 116, 0)], 3.8, 'wood')
    grip(40, 5, 36, 4.2, wraps=5)
    plate([(44, 110), (60, 116), (74, 104), (76, 82), (70, 66), (58, 72), (44, 80)], 4, 'steel', bevel=1.6)
    plate([(36, 108), (24, 104), (16, 94), (24, 90), (36, 86)], 3.5, 'iron', bevel=1.0)
    cyl(40, 96, 0, 6.5, 6.5, 28, 'blackiron', rot=(90, 0, 0))
    rivets([(40, 106), (40, 96), (40, 86)], 1.6, 'brass', z=5)
    ball(40, 118, 0, 3, 'iron')


@item('broadsword', (2, 3))
def broadsword():
    cx = 40
    plate([(cx, 118), (cx + 8, 106), (cx + 8, 42), (cx - 8, 42), (cx - 8, 106)], 3, 'steel', bevel=1.6)
    plate([(cx + 1.4, 100), (cx + 1.4, 46), (cx - 1.4, 46), (cx - 1.4, 100)], 3.3, 'iron', bevel=0.4)
    plate([(cx - 26, 40), (cx - 24, 34), (cx + 24, 34), (cx + 26, 40), (cx + 8, 42), (cx - 8, 42)], 4, 'blackiron', bevel=1.0)
    ball(cx - 26, 38, 1, 3.2, 'brass')
    ball(cx + 26, 38, 1, 3.2, 'brass')
    grip(cx, 12, 33, 3.4, wraps=5)
    ball(cx, 8, 0, 5.5, 'brass')
    ball(cx, 38, 4, 2.4, 'ruby')


@item('great_axe', (2, 4))
def great_axe():
    rod([(40, 4, 0), (40, 156, 0)], 4.2, 'wood')
    grip(40, 4, 50, 4.6, wraps=6)
    for side in (1, -1):
        pts = [(44, 150), (58, 157), (74, 146), (78, 120), (72, 98), (58, 104), (44, 112)]
        plate([(40 + side * (x - 40), y) for x, y in pts], 4.5, 'steel', bevel=1.8)
    cyl(40, 130, 0, 7.5, 7.5, 42, 'blackiron', rot=(90, 0, 0))
    rivets([(40, 144), (40, 130), (40, 116)], 1.8, 'brass', z=6)
    ball(40, 157, 0, 3.6, 'iron')


@item('war_maul', (2, 4))
def war_maul():
    rod([(40, 4, 0), (40, 128, 0)], 4.4, 'wood')
    grip(40, 4, 48, 4.8, wraps=6)
    plate([(10, 156), (70, 156), (72, 124), (8, 124)], 26, 'blackiron', z0=-13, bevel=3.5)
    for y in (150, 130):
        plate([(7, y + 3), (73, y + 3), (73, y - 3), (7, y - 3)], 28, 'iron', z0=-14, bevel=1)
    rivets([(18, 140), (40, 140), (62, 140)], 3.2, 'iron', z=14)
    ball(40, 2, 0, 4.4, 'iron')


# ---------------------------------------------------------------- shields

@item('buckler', (2, 2))
def buckler():
    mesh_object('Disc', cone(33 * U, 33 * U, 4 * U, 40), 'wood', loc=V3(40, 40, 0))
    ring_(40, 40, 2, 33, 3, 'iron', segs=48)
    ball(40, 40, 2, 12, 'iron', scale=(1, 1, 0.55))
    ring_(40, 40, 3, 12.5, 1.5, 'blackiron', segs=32)
    rivets([(40 + 25 * math.cos(a), 40 + 25 * math.sin(a)) for a in [math.radians(45 + 90 * k) for k in range(4)]], 2, 'brass', z=2)


@item('kite_shield', (2, 3))
def kite_shield():
    outline = [(40, 114), (60, 112), (72, 104), (74, 80), (66, 46), (52, 22), (40, 6), (28, 22), (14, 46), (6, 80), (8, 104), (20, 112)]
    plate(outline, 5, 'wood', bevel=1.0, subsurf=1)
    rod([(x, y, 3) for x, y in outline + [outline[0]]], 2.4, 'iron')
    plate([(36, 110), (44, 110), (44, 12), (36, 12)], 6, 'crimson', bevel=0.5)
    plate([(10, 84), (70, 84), (70, 76), (10, 76)], 6.2, 'crimson', bevel=0.5)
    ball(40, 80, 4, 7, 'iron', scale=(1, 1, 0.6))
    rivets([(14, 104), (66, 104), (40, 20), (22, 58), (58, 58)], 1.8, 'brass', z=4)


@item('tower_shield', (2, 3))
def tower_shield():
    plate([(8, 112), (40, 117), (72, 112), (72, 10), (40, 4), (8, 10)], 6, 'wood', bevel=1.2, subsurf=1)
    for x in (24, 40, 56):
        plate([(x - 0.6, 112), (x + 0.6, 112), (x + 0.6, 8), (x - 0.6, 8)], 6.6, 'darkstone', bevel=0)
    for y in (96, 60, 24):
        plate([(6, y + 4), (74, y + 4), (74, y - 4), (6, y - 4)], 8, 'blackiron', z0=-0.5, bevel=1)
        rivets([(14, y), (40, y), (66, y)], 1.8, 'brass', z=7.5)
    rod([(8, 112, 4), (40, 117, 4), (72, 112, 4), (72, 10, 4), (40, 4, 4), (8, 10, 4), (8, 112, 4)], 2.2, 'iron')


# ---------------------------------------------------------------- class weapons (Phase 4)

def bow_limb(cx, y0, y1, bulge, r, mat):
    """A bow's stave: an arc bowing to the left, thicker at the grip."""
    pts = []
    for i in range(17):
        t = i / 16
        pts.append((cx - bulge * math.sin(math.pi * t), y0 + (y1 - y0) * t, 0))
    rod(pts, r, mat, segs=10)
    return pts


def bow(cx, y0, y1, bulge, r, mat, tip, wraps):
    pts = bow_limb(cx, y0, y1, bulge, r, mat)
    rod([(cx, y0 + 2, -1), (cx, y1 - 2, -1)], 0.6, 'linen', segs=6)  # the string
    mid = (y0 + y1) / 2
    grip(cx - bulge, mid - 10, mid + 10, r + 1, wraps=wraps)
    for x, y, _ in (pts[0], pts[-1]):
        ball(x, y, 0, r + 0.8, tip, scale=(1, 1.4, 1))


@item('short_bow', (2, 3))
def short_bow():
    bow(52, 6, 114, 26, 2.8, 'wood', 'bone', 3)


@item('hunters_bow', (2, 3))
def hunters_bow():
    bow(54, 4, 116, 30, 3.2, 'wood', 'blackiron', 4)
    for y in (32, 88):
        ring_(54 - 30 * math.sin(math.pi * (y - 4) / 112), y, 0, 3.4, 1.0, 'strap', rot=(90, 0, 0), segs=12)


@item('long_bow', (2, 4))
def long_bow():
    bow(54, 4, 156, 30, 3.4, 'wood', 'brass', 5)
    for y in (28, 50, 110, 132):
        ring_(54 - 30 * math.sin(math.pi * (y - 4) / 152), y, 0, 3.6, 1.0, 'strap', rot=(90, 0, 0), segs=12)


@item('javelin', (1, 3))
def javelin():
    rod([(20, 4, 0), (20, 98, 0)], 2.4, 'wood')
    grip(20, 44, 62, 2.9, wraps=4)
    plate([(20, 118), (24.5, 104), (23, 96), (17, 96), (15.5, 104)], 2.4, 'iron', bevel=1.0)
    ring_(20, 96, 0, 2.6, 1.1, 'strap', rot=(90, 0, 0), segs=12)


@item('war_javelin', (1, 4))
def war_javelin():
    rod([(20, 4, 0), (20, 128, 0)], 2.6, 'wood')
    grip(20, 58, 80, 3.1, wraps=5)
    plate([(20, 157), (25.5, 140), (29, 128), (24, 132), (22, 126), (18, 126), (16, 132), (11, 128), (14.5, 140)], 2.8, 'steel', bevel=1.0)
    cyl(20, 124, 0, 3.4, 3.0, 8, 'blackiron', rot=(90, 0, 0))
    ball(20, 4, 0, 3, 'iron')


@item('gnarled_staff', (1, 4))
def gnarled_staff():
    pts = [(20 + 2.2 * math.sin(y / 9.0), y, 0) for y in range(4, 136, 6)]
    rod(pts, 3.2, 'wood', r_end=2.6)
    # a knot of branches cradling an ember
    for a in (-35, 0, 35):
        ang = math.radians(90 + a)
        rod([(20, 134, 0), (20 + 11 * math.cos(ang), 134 + 18 * math.sin(ang), 0), (20 + 6 * math.cos(ang), 152, 0)], 1.8, 'wood', r_end=0.8)
    ball(20, 146, 0, 5.5, 'ember_core')
    grip(20.5, 60, 80, 3.6, wraps=4)


@item('battle_staff', (1, 4))
def battle_staff():
    rod([(20, 6, 0), (20, 140, 0)], 3.2, 'wood')
    for y in (8, 40, 100, 136):
        cyl(20, y, 0, 3.9, 3.9, 4, 'blackiron', rot=(90, 0, 0))
    grip(20, 56, 84, 3.8, wraps=5)
    for a in (-1, 1):
        rod([(20, 138, 0), (20 + a * 9, 146, 0), (20 + a * 6, 156, 0)], 1.6, 'brass', r_end=0.8)
    ball(20, 149, 0, 6.5, 'ruby', scale=(1, 1.3, 1))


@item('ember_rod', (1, 2))
def ember_rod():
    rod([(20, 6, 0), (20, 62, 0)], 2.6, 'blackiron')
    grip(20, 6, 30, 3.0, wraps=4)
    cyl(20, 62, 0, 4.4, 3.0, 6, 'brass', rot=(90, 0, 0))
    ball(20, 70, 0, 5.5, 'ember_core')
    for a in range(3):
        ang = math.radians(90 + (a - 1) * 50)
        rod([(20, 64, 0), (20 + 7 * math.cos(ang), 64 + 9 * math.sin(ang), 0)], 1.0, 'brass')


def orb(core):
    mesh_object('Cradle', cone(12 * U, 6 * U, 12 * U, 24), 'brass', loc=V3(20, 20, 0), rot=(-90, 0, 0))
    for a in (-1, 0, 1):
        rod([(20 + a * 10, 24, 2), (20 + a * 14, 38, 2), (20 + a * 9, 52, 4)], 1.4, 'brass', r_end=0.8)
    ball(20, 46, 0, 15, core)
    ring_(20, 46, 0, 15.2, 0.9, 'brass', rot=(0, 90, 0), segs=40)
    ball(15, 52, 12, 3, 'mirror', scale=(1, 1, 0.4))


@item('smoldering_orb', (1, 2))
def smoldering_orb():
    orb('ember_core')


@item('storm_orb', (1, 2))
def storm_orb():
    orb('sapphire')


@item('bone_wand', (1, 2))
def bone_wand():
    rod([(20, 6, 0), (20, 60, 0)], 2.6, 'bone', r_end=2.0)
    for y in (18, 34, 48):
        ball(20, y, 0, 3.6, 'oldbone', scale=(1, 0.6, 1))
    ball(20, 68, 0, 7, 'bone', scale=(1, 1.1, 1))
    ball(17.5, 69, 5.5, 1.8, 'char')
    ball(22.5, 69, 5.5, 1.8, 'char')


@item('grim_wand', (1, 2))
def grim_wand():
    rod([(20, 6, 0), (20, 60, 0)], 2.4, 'blackiron', r_end=1.8)
    grip(20, 6, 26, 2.9, wraps=3)
    for a in (-1, 1):
        rod([(20, 58, 0), (20 + a * 8, 66, 0), (20 + a * 4, 76, 0)], 1.4, 'bone', r_end=0.6)
    ball(20, 68, 0, 5, 'soul')


def head(skin, horns):
    ball(40, 38, 0, 22, skin, scale=(1, 1.1, 0.9))
    for x in (32, 48):
        ball(x, 42, 17, 3.2, 'char')
    rod([(30, 26, 17), (50, 26, 17)], 1.2, 'strap', segs=6)
    for x in range(32, 50, 4):
        rod([(x, 22, 17), (x, 30, 17)], 0.7, 'linen', segs=6)
    for i in range(7):
        x = 22 + i * 6
        rod([(x, 58, 0), (x - 4 + i, 66, -4), (x - 8 + 2 * i, 76, -6)], 1.0, 'hair', r_end=0.4)
    if horns:
        for a in (-1, 1):
            mesh_object('Horn', cone(4.5 * U, 0.6 * U, 26 * U, 12), 'bone', loc=V3(40 + a * 16, 54, 0), rot=(0, 0, a * 35))


@item('shrunken_head', (2, 2))
def shrunken_head():
    head('ghoul', False)


@item('demon_head', (2, 2))
def demon_head():
    head('sore', True)


def scepter_head(y, r, mat, gem):
    ball(20, y, 0, r, mat)
    for a in range(4):
        ang = math.radians(45 + 90 * a)
        plate([(20, y + r + 4), (20 + (r + 4) * math.cos(ang), y + (r + 4) * math.sin(ang)), (20, y - r - 2)], 2.4, mat, z0=-1.2, bevel=0.6)
    if gem:
        ball(20, y, r - 1, r * 0.45, gem, scale=(1, 1, 0.6))


@item('scepter', (1, 3))
def scepter():
    rod([(20, 6, 0), (20, 92, 0)], 2.8, 'brass')
    grip(20, 6, 34, 3.2, wraps=4)
    scepter_head(102, 9, 'iron', None)


@item('grand_scepter', (1, 3))
def grand_scepter():
    rod([(20, 6, 0), (20, 92, 0)], 2.8, 'gold')
    grip(20, 6, 34, 3.3, wraps=4)
    cyl(20, 90, 0, 4.5, 3.2, 6, 'gold', rot=(90, 0, 0))
    scepter_head(104, 9.5, 'gold', 'ruby')


@item('war_scepter', (2, 3))
def war_scepter():
    cx = 40
    rod([(cx, 6, 0), (cx, 86, 0)], 3.6, 'blackiron')
    grip(cx, 6, 38, 4.2, wraps=5)
    ball(cx, 100, 0, 14, 'blackiron')
    for a in range(6):
        ang = math.radians(90 + 60 * a)
        plate([(cx, 100), (cx + 24 * math.cos(ang - 0.25), 100 + 24 * math.sin(ang - 0.25)), (cx + 26 * math.cos(ang), 100 + 26 * math.sin(ang)),
               (cx + 24 * math.cos(ang + 0.25), 100 + 24 * math.sin(ang + 0.25))], 3, 'steel', z0=-1.5, bevel=0.8)
    ball(cx, 100, 12, 6, 'ruby', scale=(1, 1, 0.6))
    ring_(cx, 84, 0, 4.4, 1.4, 'gold', rot=(90, 0, 0), segs=16)


@item('sacred_targe', (2, 2))
def sacred_targe():
    mesh_object('Disc', cone(34 * U, 34 * U, 4 * U, 48), 'steel', loc=V3(40, 40, 0))
    ring_(40, 40, 2, 34, 3.2, 'gold', segs=56)
    plate([(36, 70), (44, 70), (44, 10), (36, 10)], 5.5, 'gold', bevel=0.6)
    plate([(14, 46), (66, 46), (66, 38), (14, 38)], 5.6, 'gold', bevel=0.6)
    ball(40, 42, 4, 6, 'ruby', scale=(1, 1, 0.6))
    rivets([(40 + 27 * math.cos(a), 40 + 27 * math.sin(a)) for a in [math.radians(45 + 90 * k) for k in range(4)]], 2, 'gold', z=2.5)


def katar_grip(top):
    for x in (9, 31):
        plate([(x - 2.5, top), (x + 2.5, top), (x + 2.5, 6), (x - 2.5, 6)], 3, 'blackiron', bevel=0.8)
    for y in (18, 30):
        rod([(9, y, 0), (31, y, 0)], 2.6, 'leather')
    plate([(6, top + 4), (34, top + 4), (34, top - 2), (6, top - 2)], 4, 'blackiron', bevel=1.0)


@item('katar', (1, 3))
def katar():
    katar_grip(42)
    plate([(20, 116), (27, 98), (27, 46), (13, 46), (13, 98)], 2.6, 'steel', bevel=1.3)
    plate([(20.8, 100), (20.8, 50), (19.2, 50), (19.2, 100)], 2.9, 'iron', bevel=0.3)


@item('blade_talon', (1, 3))
def blade_talon():
    katar_grip(42)
    for x, top, lean in ((11, 104, -4), (20, 116, 0), (29, 104, 4)):
        plate([(x + lean, top), (x + 3.5, 46), (x - 3.5, 46)], 2.2, 'steel', bevel=0.9)


@item('scissors_katar', (1, 3))
def scissors_katar():
    katar_grip(42)
    for x in (14, 26):
        plate([(x, 117), (x + 4.5, 96), (x + 4.5, 46), (x - 4.5, 46), (x - 4.5, 96)], 2.4, 'steel', bevel=1.1)
    ball(20, 48, 3, 3.4, 'ruby', scale=(1, 1, 0.6))


# ---------------------------------------------------------------- helms

@item('cap', (2, 2))
def cap():
    dome(40, 22, 0, 28, 'leather', scale=(1, 1, 1.45))
    ring_(40, 22, 0, 28, 3.4, 'strap', rot=(90, 0, 0), scale=(1, 1, 0.55), segs=40)
    def on_dome(x, y):
        # the dome's front surface: radius 28 across, 28 × 1.45 tall
        d = ((x - 40) / 28) ** 2 + ((y - 22) / (28 * 1.45)) ** 2
        return 28 * math.sqrt(max(0.0, 1 - d)) + 1.2
    for x0 in (40, 26, 54):
        pts = []
        for k in range(9):
            y = 22 + k * 4.9
            x = x0 + (40 - x0) * (k / 8) ** 1.5
            pts.append((x, y, on_dome(x, y)))
        rod(pts, 1.8 if x0 == 40 else 1.4, 'strap')
    rivets([(28, 24), (40, 24), (52, 24)], 1.8, 'iron', z=28)


@item('great_helm', (2, 2))
def great_helm():
    mesh_object('Barrel', cone(23 * U, 21 * U, 46 * U, 32), 'steel', loc=V3(40, 36, 0), rot=(-90, 0, 0), bevel=1 * U)
    dome(40, 59, 0, 21, 'steel', scale=(1, 1, 0.45))
    plate([(20, 46), (37, 46), (37, 43), (20, 43)], 3, 'darkstone', z0=21, bevel=0.4)
    plate([(43, 46), (60, 46), (60, 43), (43, 43)], 3, 'darkstone', z0=21, bevel=0.4)
    plate([(38.5, 58), (41.5, 58), (41.5, 16), (38.5, 16)], 3, 'blackiron', z0=21.5, bevel=0.6)
    for k in range(3):
        for j in range(2):
            ball(32 + j * 16, 30 - k * 5, 22, 1.1, 'darkstone')
    ring_(40, 15, 0, 22, 2.2, 'iron', rot=(90, 0, 0), scale=(1, 1, 0.5), segs=40)


@item('warlords_visage', (2, 2))
def warlords_visage():
    great_helm()
    for side in (1, -1):
        rod([(40 + side * 20, 56, 0), (40 + side * 28, 66, 2), (40 + side * 33, 76, 4), (40 + side * 31, 79, 4)], 3.4, 'oldbone', r_end=0.8)
    for k in range(6):
        rod([(40, 64, 0), (40 + (k - 2.5) * 4, 77, -2)], 2.4, 'plume', r_end=1.0)
    ring_(40, 15, 1, 22.5, 1.4, 'gold', rot=(90, 0, 0), scale=(1, 1, 0.5), segs=40)
    plate([(38.5, 58), (41.5, 58), (41.5, 16), (38.5, 16)], 3.4, 'gold', z0=21.6, bevel=0.6)
    ball(40, 50, 24, 2.6, 'ruby')


# ---------------------------------------------------------------- body armour

def torso_outline():
    """A cuirass seen from the front: neck notch, broad shoulders, arm holes, waist and a flared skirt."""
    right = [(46, 110), (60, 108), (72, 102), (76, 90), (66, 84), (63, 60), (58, 38), (66, 8)]
    left = [(80 - x, y) for x, y in reversed(right)]
    return [(40, 104)] + right + left


@item('leather_armor', (2, 3))
def leather_armor():
    plate(torso_outline(), 9, 'leather', bevel=2.5, subsurf=1)
    plate([(30, 106), (50, 106), (44, 94), (36, 94)], 10, 'darkstone', bevel=0.5)
    for y in (78, 60, 42, 24):
        plate([(20, y + 3), (60, y + 3), (60, y - 3), (20, y - 3)], 10.5, 'strap', bevel=0.6)
        rivets([(32, y), (48, y)], 1.6, 'iron', z=11)
    for x in (16, 64):
        dome(x, 88, 0, 13, 'leather', scale=(1.1, 1, 0.8))


@item('chain_mail', (2, 3))
def chain_mail():
    plate(torso_outline(), 9, 'chain', bevel=2.5, subsurf=1)
    plate([(26, 108), (54, 108), (58, 98), (46, 92), (34, 92), (22, 98)], 11, 'leather', bevel=1.0)
    plate([(20, 18), (60, 18), (60, 12), (20, 12)], 10, 'leather', bevel=0.8)
    for x in (16, 64):
        dome(x, 88, 0, 13, 'chain', scale=(1.1, 1, 0.8))
    rod([(20, 56, 10), (40, 52, 11), (60, 56, 10)], 2.2, 'strap')
    ball(40, 52, 12, 3, 'iron')


@item('plate_mail', (2, 3))
def plate_mail():
    plate(torso_outline(), 7, 'chain', bevel=2, subsurf=1)
    plate([(40, 104), (58, 98), (62, 70), (56, 46), (40, 40), (24, 46), (18, 70), (22, 98)], 12, 'steel', bevel=2.5, subsurf=1)
    plate([(39.4, 102), (40.6, 102), (40.6, 44), (39.4, 44)], 14, 'blackiron', bevel=0.3)
    for i, y in enumerate((36, 26, 16)):
        w = 21 - i
        plate([(40 - w, y + 5), (40 + w, y + 5), (40 + w, y - 4), (40 - w, y - 4)], 11, 'steel', bevel=1.5)
    for x in (12, 68):
        dome(x, 90, 0, 15, 'steel', scale=(1.1, 1, 0.9))
        ring_(x, 90, 0, 15, 1.4, 'gold', rot=(90, 0, 0), scale=(1.1, 1, 0.9), arc=180, segs=24)
    rivets([(28, 88), (52, 88), (24, 62), (56, 62)], 1.7, 'brass', z=12)


# ---------------------------------------------------------------- gloves, belts, boots

def hand(mat, cuff_mat, knuckles=None, cuff_flare=0):
    plate([(22, 56), (56, 56), (58, 30), (20, 30)], 9, mat, bevel=3, subsurf=1)
    for i, (x, length) in enumerate(((25, 18), (34, 22), (43, 21), (52, 16))):
        rod([(x, 54, 4.5), (x + (i - 1.5) * 0.8, 54 + length, 4)], 4.2, mat, r_end=3.6)
        if knuckles:
            for k in range(3):
                y = 58 + k * length / 3.2
                plate([(x - 4.2, y + 2.4), (x + 4.2, y + 2.4), (x + 4.2, y - 2.4), (x - 4.2, y - 2.4)], 2.5, knuckles, z0=6.5, bevel=0.9)
    rod([(20, 40, 4.5), (11, 50, 4), (8, 58, 4)], 4.4, mat, r_end=3.6)
    plate([(18 - cuff_flare, 31), (60 + cuff_flare, 31), (62 + cuff_flare, 6), (16 - cuff_flare, 6)], 11, cuff_mat, z0=-1, bevel=2)


@item('leather_gloves', (2, 2))
def leather_gloves():
    hand('leather', 'leather')
    rod([(18, 28, 10), (40, 26, 11), (61, 28, 10)], 1.4, 'strap')
    rivets([(39, 18)], 2, 'iron', z=10)


@item('gauntlets', (2, 2))
def gauntlets():
    hand('chain', 'steel', knuckles='steel', cuff_flare=4)
    plate([(22, 56), (56, 56), (58, 40), (20, 40)], 12, 'steel', bevel=2)
    rivets([(28, 48), (40, 48), (52, 48), (26, 18), (54, 18)], 1.8, 'brass', z=12)


@item('sash', (2, 1))
def sash():
    plate([(2, 26), (78, 26), (78, 14), (2, 14)], 6, 'crimson', bevel=2.5, subsurf=1)
    ball(40, 20, 3, 8, 'crimson', scale=(1, 0.9, 0.7))
    for dx in (-5, 4):
        plate([(40 + dx - 3, 16), (40 + dx + 4, 16), (40 + dx + 6, 2), (40 + dx - 1, 3)], 4, 'crimson', z0=1, bevel=1)


@item('war_belt', (2, 1))
def war_belt():
    plate([(2, 30), (78, 30), (78, 12), (2, 12)], 7, 'leather', bevel=2.5, subsurf=1)
    for x in (12, 26, 54, 68):
        plate([(x - 5, 28), (x + 5, 28), (x + 5, 14), (x - 5, 14)], 8.5, 'blackiron', bevel=1)
        rivets([(x, 21)], 1.6, 'brass', z=8.5)
    rod([(32, 31, 6), (48, 31, 6), (48, 11, 6), (32, 11, 6), (32, 31, 6)], 2.2, 'iron')
    rod([(40, 31, 7), (40, 12, 7)], 1.3, 'iron')
    plate([(16, 13), (30, 13), (29, 2), (17, 2)], 9, 'leather', z0=1, bevel=2, subsurf=1)


def boot(mat, plate_mat=None):
    plate([(30, 74), (54, 74), (54, 30), (68, 22), (70, 8), (24, 8), (26, 30)], 12, mat, bevel=3.5, subsurf=1)
    plate([(26, 74), (58, 74), (58, 66), (26, 66)], 13, mat, bevel=1.5)
    plate([(23, 9), (71, 9), (71, 4), (23, 4)], 13, 'darkstone', bevel=1)
    if plate_mat:
        plate([(31, 72), (53, 72), (52, 32), (32, 32)], 15, plate_mat, bevel=2, subsurf=1)
        plate([(50, 30), (66, 22), (66, 12), (48, 14)], 15, plate_mat, bevel=1.5)
        rivets([(36, 66), (48, 66), (36, 38), (48, 38)], 1.8, 'brass', z=15)
    else:
        for y in (60, 48, 36):
            rod([(28, y, 12.5), (56, y + 2, 12.5)], 1.3, 'strap')


@item('boots', (2, 2))
def boots():
    boot('leather')


@item('greaves', (2, 2))
def greaves():
    boot('leather', plate_mat='steel')


# ---------------------------------------------------------------- jewellery and charms

@item('ring', (1, 1))
def ring():
    ring_(20, 18, 0, 11, 3, 'gold', rot=(62, 0, 0), segs=40)
    ball(20, 27, 4, 5, 'gold', scale=(1, 1, 0.7))
    ball(20, 28, 7, 3.6, 'ruby')


@item('amulet', (1, 1))
def amulet():
    ring_(20, 26, -2, 13, 1.1, 'gold', arc=210, segs=28, rot=(0, 0, 180))
    plate([(20, 20), (28, 12), (20, 3), (12, 12)], 4, 'gold', bevel=1)
    ball(20, 12, 4, 4.2, 'sapphire')


@item('amulet_of_the_butcher', (1, 1))
def amulet_of_the_butcher():
    ring_(20, 26, -2, 13, 1.2, 'iron', arc=210, segs=28, rot=(0, 0, 180))
    plate([(14, 24), (27, 24), (29, 14), (25, 5), (14, 8)], 3, 'steel', bevel=1)
    plate([(17, 24), (24, 24), (24, 19), (17, 19)], 4, 'oldbone', bevel=0.8)
    plate([(20, 14), (28, 13), (26, 7), (21, 8)], 3.5, 'crimson', z0=0.2, bevel=0.6)
    ball(20.5, 21.5, 3.5, 1.4, 'iron')


@item('pyre_heart', (1, 1))
def pyre_heart():
    ball(15.5, 22, 0, 8, 'char', scale=(1, 1, 0.8))
    ball(24.5, 22, 0, 8, 'char', scale=(1, 1, 0.8))
    plate([(8, 22), (32, 22), (20, 4)], 11, 'char', z0=-5.5, bevel=3, subsurf=1)
    for x, y, r in ((16, 19, 2.4), (23, 14, 2), (25, 23, 1.8), (19, 10, 1.6)):
        ball(x, y, 6, r, 'ember_core')
    ring_(20, 33, -2, 6, 0.9, 'iron', arc=200, segs=16, rot=(0, 0, 180))


@item('small_charm', (1, 1))
def small_charm():
    ball(20, 18, 0, 11, 'oldbone', scale=(1, 1.1, 0.5))
    rod([(14, 14, 5), (20, 24, 5.5), (26, 14, 5)], 1.1, 'darkstone')
    rod([(16, 18, 5.5), (24, 18, 5.5)], 1.0, 'darkstone')
    ring_(20, 31, 0, 3, 1, 'strap', segs=12)


@item('large_charm', (1, 1))
def large_charm():
    plate([(14, 34), (26, 34), (28, 8), (20, 3), (12, 8)], 6, 'stone', bevel=1.5)
    rod([(20, 30, 6.5), (20, 10, 6.5)], 1.1, 'emerald')
    rod([(15, 22, 6.5), (25, 16, 6.5)], 1.0, 'emerald')
    ring_(20, 36, 0, 2.6, 0.9, 'strap', segs=12)


@item('grand_charm', (1, 1))
def grand_charm():
    ball(20, 21, 0, 10, 'oldbone', scale=(1, 1.05, 0.8))
    ball(16.5, 22, 8, 2.6, 'darkstone')
    ball(23.5, 22, 8, 2.6, 'darkstone')
    plate([(15, 13), (25, 13), (24, 8), (16, 8)], 6, 'oldbone', z0=1, bevel=1)
    ring_(20, 21, 0, 12, 1.2, 'gold', rot=(0, 0, 0), segs=32)
    for a in range(0, 360, 60):
        ball(20 + 12 * math.cos(math.radians(a)), 21 + 12 * math.sin(math.radians(a)), 1, 1.4, 'ruby')


# ---------------------------------------------------------------- runes: a stone with its glyph glowing in it

GLYPHS = {
    'ash': [[(-5, 7), (0, -7), (5, 7)], [(-3, 1), (3, 1)]],
    'vor': [[(-5, 7), (0, -7), (5, 7)], [(0, -7), (0, 7)]],
    'keth': [[(-4, 7), (-4, -7)], [(-4, 0), (5, 7)], [(-4, 0), (5, -7)]],
    'mur': [[(-5, -7), (-5, 7), (0, 0), (5, 7), (5, -7)]],
    'dren': [[(-4, 7), (-4, -7), (4, -2), (-4, 3)], [(1, -7), (5, -7)]],
    'ix': [[(-5, 7), (5, -7)], [(-5, -7), (5, 7)], [(-6, 0), (6, 0)]],
    'wyrd': [[(-5, 7), (-2, -7), (0, 2), (2, -7), (5, 7)]],
    'sorn': [[(4, 7), (-4, 3), (4, -3), (-4, -7)]],
    'grael': [[(5, 7), (-5, 7), (-5, -7), (5, -7), (5, 0), (0, 0)]],
    'ossa': [[(0, 7), (-5, 0), (0, -7), (5, 0), (0, 7)], [(0, 3), (0, -3)]],
    'bael': [[(-4, -7), (-4, 7), (3, 4), (-4, 0), (4, -4), (-4, -7)]],
    'morv': [[(-5, 7), (0, 0), (5, 7)], [(0, 0), (0, -7)], [(-4, -4), (4, -4)]],
}


def rune(rid):
    def build():
        plate([(9, 34), (31, 35), (34, 20), (31, 5), (9, 6), (6, 20)], 5, 'darkstone', bevel=2, subsurf=1)
        for stroke in GLYPHS[rid]:
            rod([(20 + x * 1.15, 20 + y * 1.15, 5.2) for x, y in stroke], 1.25, 'rune_glow', segs=8)
    return build


for _rid in GLYPHS:
    ITEMS[f'rune_{_rid}'] = ((1, 1), rune(_rid))


# ---------------------------------------------------------------- relics

@item('relic_vial_of_mending', (1, 1))
def vial_of_mending():
    ball(20, 14, 0, 10, 'red_liquid', scale=(1, 1, 0.9))
    ring_(20, 14, 0, 10, 0.8, 'glass', rot=(90, 0, 0), segs=24)
    rod([(20, 22, 0), (20, 30, 0)], 3.4, 'glass')
    cyl(20, 32, 0, 3.6, 3.2, 5, 'wood', rot=(-90, 0, 0))
    ring_(20, 26, 0, 3.6, 0.8, 'strap', rot=(90, 0, 0), segs=12)


@item('relic_hex_bone', (1, 1))
def hex_bone():
    rod([(8, 8, 0), (32, 32, 0)], 3.6, 'oldbone')
    for x, y in ((7, 9), (9, 6), (31, 34), (34, 31)):
        ball(x, y, 0, 4.2, 'oldbone')
    for t in (0.35, 0.5, 0.65):
        x, y = 8 + 24 * t, 8 + 24 * t
        rod([(x - 2.4, y + 2.4, 3.2), (x + 2.4, y - 2.4, 3.2)], 0.8, 'hex_glow')


@item('relic_frost_ward', (1, 1))
def frost_ward():
    plate([(20, 36), (27, 22), (20, 5), (13, 22)], 9, 'ice', z0=-4.5, bevel=1.8)
    rod([(12, 16, 3), (16, 9, 3), (20, 6, 3)], 1.5, 'steel')
    rod([(28, 16, 3), (24, 9, 3), (20, 6, 3)], 1.5, 'steel')
    ring_(20, 37, 0, 2.6, 1, 'steel', segs=12)


@item('relic_purifying_salts', (1, 1))
def purifying_salts():
    ball(20, 15, 0, 12, 'linen', scale=(1, 0.85, 0.8))
    cyl(20, 27, 0, 4, 6.5, 8, 'linen', rot=(-90, 0, 0))
    ring_(20, 24, 0, 5, 1.2, 'strap', rot=(90, 0, 0), segs=16)
    for x, y in ((15, 33), (20, 34), (25, 33), (18, 31), (23, 31)):
        ball(x, y, 1, 2.2, 'salt', segs=6, rings=4)


@item('relic_mirror_shard', (1, 1))
def mirror_shard():
    plate([(14, 36), (30, 32), (26, 18), (31, 6), (12, 4), (16, 20)], 3, 'mirror', bevel=0.8)
    plate([(13, 8), (20, 8), (19, 4), (12, 3)], 4, 'strap', bevel=0.5)


@item('relic_rage_draught', (1, 1))
def rage_draught():
    plate([(13, 24), (27, 24), (29, 6), (11, 6)], 10, 'orange_liquid', z0=-5, bevel=3, subsurf=1)
    rod([(20, 24, 0), (20, 31, 0)], 3, 'glass')
    cyl(20, 33, 0, 3.4, 3, 4, 'wax_red', rot=(-90, 0, 0))
    plate([(14, 18), (26, 18), (26, 11), (14, 11)], 10.5, 'paper', z0=-5, bevel=0.6)


# ---------------------------------------------------------------- scrolls

def scroll(family, power):
    band = 'crimson' if family == 'protection' else 'gold'
    seal = 'wax_red' if family == 'protection' else 'wax_gold'

    def build():
        rod([(5, 20, 0), (35, 20, 0)], 7, 'paper', segs=16)
        ring_(5, 20, 0, 7, 0.8, 'paper', rot=(0, 90, 0), segs=16)
        ring_(35, 20, 0, 7, 0.8, 'paper', rot=(0, 90, 0), segs=16)
        rod([(18, 20, 0), (22, 20, 0)], 7.6, band, segs=16)
        for i in range(power):
            x = 20 + (i - (power - 1) / 2) * 8
            ball(x, 11, 5, 3, seal, scale=(1, 1, 0.5))
    return build


for _fam in ('protection', 'destruction'):
    for _p in (1, 2, 3):
        ITEMS[f'scroll_{_fam}_{_p}'] = ((1, 1), scroll(_fam, _p))


# ---------------------------------------------------------------- Phase 4: the new bases

@item('kris', (1, 2))
def kris():
    cx = 20
    # a wavy blade
    right = [(cx + 4.5 + 1.6 * math.sin(y / 5.0), y) for y in range(36, 70, 3)]
    left = [(cx - 4.5 + 1.6 * math.sin(y / 5.0), y) for y in reversed(range(36, 70, 3))]
    plate(right + [(cx + 1.2, 78)] + left, 2.4, 'steel', bevel=1.2)
    rod([(cx - 9, 33, 1), (cx + 9, 33, 1)], 2.2, 'brass')
    grip(cx, 12, 31, 2.8, wraps=4)
    ball(cx, 9, 0, 4, 'brass')
    ball(cx, 33, 3, 1.8, 'emerald')


@item('falchion', (1, 3))
def falchion():
    cx = 18
    plate([(cx - 5, 40), (cx + 6, 40), (cx + 10, 92), (cx + 6, 112), (cx - 2, 118), (cx - 5, 100)], 2.6, 'steel', bevel=1.4)
    plate([(cx - 2, 44), (cx - 0.4, 44), (cx - 0.4, 100), (cx - 2, 100)], 2.9, 'iron', bevel=0.3)
    rod([(cx - 13, 38, 1), (cx + 13, 36, 1)], 2.6, 'blackiron')
    grip(cx, 13, 34, 3, wraps=5)
    ball(cx, 9, 0, 4.6, 'blackiron')


@item('double_axe', (2, 3))
def double_axe():
    rod([(40, 5, 0), (40, 116, 0)], 3.8, 'wood')
    grip(40, 5, 36, 4.2, wraps=5)
    for side in (1, -1):
        pts = [(44, 110), (60, 116), (72, 104), (74, 84), (68, 72), (56, 78), (44, 84)]
        plate([(40 + side * (x - 40), y) for x, y in pts], 4, 'steel', bevel=1.6)
    cyl(40, 97, 0, 6.5, 6.5, 28, 'blackiron', rot=(90, 0, 0))
    rivets([(40, 106), (40, 97), (40, 88)], 1.6, 'brass', z=5)


@item('giant_axe', (2, 4))
def giant_axe():
    rod([(40, 4, 0), (40, 156, 0)], 4.6, 'blackiron')
    grip(40, 4, 52, 5, wraps=7)
    pts = [(44, 152), (62, 158), (78, 140), (79, 108), (72, 86), (56, 96), (44, 106)]
    plate(pts, 5, 'steel', bevel=2)
    plate([(36, 146), (20, 150), (10, 136), (18, 124), (36, 128)], 4, 'iron', bevel=1.2)
    cyl(40, 126, 0, 8, 8, 48, 'blackiron', rot=(90, 0, 0))
    rivets([(40, 144), (40, 126), (40, 108)], 2, 'brass', z=7)
    plate([(78, 108), (76, 90), (70, 96)], 5.5, 'crimson', bevel=0.6)


@item('great_maul', (2, 4))
def great_maul():
    rod([(40, 4, 0), (40, 124, 0)], 4.8, 'blackiron')
    grip(40, 4, 52, 5.2, wraps=7)
    plate([(6, 158), (74, 158), (76, 120), (4, 120)], 30, 'stone', z0=-15, bevel=4)
    for x in (12, 68):
        plate([(x - 6, 160), (x + 6, 160), (x + 6, 118), (x - 6, 118)], 32, 'blackiron', z0=-16, bevel=1.2)
    rivets([(26, 140), (40, 140), (54, 140)], 3.4, 'iron', z=16)
    ball(40, 2, 0, 5, 'blackiron')


@item('gothic_bow', (2, 4))
def gothic_bow():
    bow(56, 4, 156, 32, 3.6, 'blackiron', 'oldbone', 5)
    for y in (30, 130):
        ball(56 - 32 * math.sin(math.pi * (y - 4) / 152), y, 0, 4.4, 'brass', scale=(1, 1.4, 1))
    for y in (52, 108):
        ring_(56 - 32 * math.sin(math.pi * (y - 4) / 152), y, 0, 4, 1.1, 'strap', rot=(90, 0, 0), segs=12)


@item('pilum', (1, 4))
def pilum():
    rod([(20, 4, 0), (20, 112, 0)], 2.6, 'wood')
    rod([(20, 112, 0), (20, 140, 0)], 1.4, 'iron')
    grip(20, 52, 74, 3.1, wraps=5)
    plate([(20, 157), (24, 142), (20, 138), (16, 142)], 3, 'steel', bevel=1)
    cyl(20, 112, 0, 4, 3.2, 8, 'blackiron', rot=(90, 0, 0))
    ball(20, 4, 0, 3, 'iron')


def quiver_body(mat, trim, fletch):
    plate([(9, 112), (31, 112), (29, 8), (11, 8)], 12, mat, z0=-6, bevel=3)
    for y in (100, 60, 18):
        plate([(8, y + 3), (32, y + 3), (32, y - 3), (8, y - 3)], 13, trim, z0=-6.5, bevel=1)
    for i, x in enumerate((13, 18, 22, 27)):
        rod([(x, 108, 0), (x + (i - 1.5), 118, 1)], 0.9, 'wood')
        plate([(x - 2.4, 119), (x + 2.4, 119), (x + 1, 114), (x - 1, 114)], 1.2, fletch, z0=0.5, bevel=0.3)
    rod([(10, 104, 7), (30, 30, 7)], 1.6, 'strap')


@item('quiver', (1, 3))
def quiver():
    quiver_body('leather', 'strap', 'linen')


@item('barbed_quiver', (1, 3))
def barbed_quiver():
    quiver_body('leather', 'blackiron', 'crimson')
    for y in (90, 72, 48, 32):
        mesh_object('Barb', cone(1.8 * U, 0.2 * U, 6 * U, 8), 'steel', loc=V3(31, y, 0), rot=(0, 0, -70))


@item('archon_staff', (1, 4))
def archon_staff():
    rod([(20, 6, 0), (20, 134, 0)], 3.4, 'blackiron')
    for y in (8, 36, 70, 104, 132):
        cyl(20, y, 0, 4.2, 4.2, 4, 'gold', rot=(90, 0, 0))
    grip(20, 56, 86, 4, wraps=5)
    for a in (-1, 1):
        rod([(20, 132, 0), (20 + a * 12, 142, 0), (20 + a * 9, 154, 0), (20 + a * 3, 158, 0)], 1.8, 'gold', r_end=0.8)
    ball(20, 147, 0, 7, 'sapphire', scale=(1, 1.2, 1))
    ball(20, 147, 0, 3, 'frost')


@item('inferno_rod', (1, 2))
def inferno_rod():
    rod([(20, 6, 0), (20, 60, 0)], 2.8, 'blackiron')
    grip(20, 6, 30, 3.2, wraps=4)
    cyl(20, 60, 0, 5, 3.2, 7, 'gold', rot=(90, 0, 0))
    ball(20, 70, 0, 6.5, 'ember_core')
    for a in range(5):
        ang = math.radians(90 + (a - 2) * 32)
        rod([(20, 63, 0), (20 + 9 * math.cos(ang), 63 + 13 * math.sin(ang), 0)], 1.1, 'gold', r_end=0.5)


@item('eldritch_orb', (1, 2))
def eldritch_orb():
    orb('soul')
    for a in (0, 120, 240):
        ang = math.radians(a)
        ball(20 + 17 * math.cos(ang), 46 + 17 * math.sin(ang), 6, 2.2, 'gold')


@item('lich_wand', (1, 2))
def lich_wand():
    rod([(20, 6, 0), (20, 58, 0)], 2.4, 'oldbone', r_end=2)
    grip(20, 6, 24, 2.9, wraps=3, mat='blackiron')
    ball(20, 66, 0, 7.5, 'bone', scale=(1, 1.15, 1))
    ball(17.2, 67, 6, 1.9, 'soul')
    ball(22.8, 67, 6, 1.9, 'soul')
    for a in (-1, 1):
        mesh_object('Horn', cone(1.8 * U, 0.3 * U, 10 * U, 8), 'gold', loc=V3(20 + a * 6, 74, 0), rot=(0, 0, a * 30))


@item('gargoyle_head', (2, 2))
def gargoyle_head():
    head('stone', True)
    for x in (32, 48):
        ball(x, 42, 18, 2.4, 'ember')


@item('aegis', (2, 3))
def aegis():
    outline = [(40, 116), (66, 110), (74, 86), (70, 50), (56, 20), (40, 4), (24, 20), (10, 50), (6, 86), (14, 110)]
    plate(outline, 5, 'steel', bevel=1.2)
    rod([(x, y, 3) for x, y in outline + [outline[0]]], 2.6, 'gold')
    plate([(36, 104), (44, 104), (44, 16), (36, 16)], 6, 'gold', bevel=0.6)
    plate([(14, 78), (66, 78), (66, 70), (14, 70)], 6.1, 'gold', bevel=0.6)
    ball(40, 74, 5, 7, 'sapphire', scale=(1, 1, 0.6))
    rivets([(22, 100), (58, 100), (40, 30)], 2, 'gold', z=4)


@item('runic_talon', (1, 3))
def runic_talon():
    katar_grip(42)
    plate([(20, 118), (28, 98), (27, 46), (13, 46), (12, 98)], 2.8, 'blackiron', bevel=1.3)
    for y in (60, 74, 88):
        rod([(17, y, 3.2), (23, y + 4, 3.2)], 0.9, 'rune_glow', segs=6)
    plate([(20.8, 108), (20.8, 52), (19.2, 52), (19.2, 108)], 3, 'steel', bevel=0.3)


@item('gothic_shield', (2, 3))
def gothic_shield():
    outline = [(8, 108), (24, 116), (40, 112), (56, 116), (72, 108), (72, 30), (40, 4), (8, 30)]
    plate(outline, 7, 'steel', bevel=1.4)
    rod([(x, y, 4) for x, y in outline + [outline[0]]], 2.4, 'blackiron')
    plate([(38, 106), (42, 106), (42, 14), (38, 14)], 8, 'blackiron', bevel=0.6)
    plate([(14, 74), (66, 74), (66, 68), (14, 68)], 8, 'blackiron', bevel=0.6)
    for x, y in ((24, 92), (56, 92), (24, 46), (56, 46)):
        ball(x, y, 6, 3, 'gold', scale=(1, 1, 0.6))
    ball(40, 71, 7, 5.5, 'ruby', scale=(1, 1, 0.6))


@item('skull_cap', (2, 2))
def skull_cap():
    dome(40, 24, 0, 27, 'iron', scale=(1, 1, 1.35))
    ring_(40, 24, 0, 27, 3, 'blackiron', rot=(90, 0, 0), scale=(1, 1, 0.55), segs=40)
    plate([(38.5, 60), (41.5, 60), (41.5, 26), (38.5, 26)], 3, 'blackiron', z0=25, bevel=0.6)
    rivets([(26, 26), (40, 26), (54, 26)], 1.8, 'brass', z=27)


@item('death_mask', (2, 2))
def death_mask():
    plate([(40, 72), (60, 62), (64, 38), (54, 14), (40, 8), (26, 14), (16, 38), (20, 62)], 6, 'oldbone', bevel=2)
    for x in (31, 49):
        plate([(x - 6, 46), (x + 6, 46), (x + 4, 38), (x - 4, 38)], 7, 'char', bevel=1)
        ball(x, 42, 5, 1.6, 'soul')
    plate([(37, 32), (43, 32), (40, 24)], 7, 'char', bevel=0.6)
    for x in range(30, 52, 4):
        plate([(x, 20), (x + 2.6, 20), (x + 2.6, 14), (x, 14)], 6.6, 'bone', bevel=0.4)
    for a in (-1, 1):
        rod([(40 + a * 22, 58, 0), (40 + a * 30, 70, -2)], 1.6, 'strap')


@item('crown', (2, 2))
def crown():
    mesh_object('Band', cone(24 * U, 24 * U, 20 * U, 40), 'gold', loc=V3(40, 30, 0), rot=(-90, 0, 0))
    for k in range(7):
        x = 16 + k * 8
        plate([(x - 4, 40), (x + 4, 40), (x, 58 if k % 2 == 0 else 50)], 3, 'gold', z0=20, bevel=0.6)
        if k % 2 == 0:
            ball(x, 58, 22, 2.2, 'ruby')
    for x in (24, 40, 56):
        ball(x, 30, 24, 3, 'sapphire' if x == 40 else 'emerald', scale=(1, 1, 0.6))
    ring_(40, 20, 0, 24.5, 1.6, 'gold', rot=(90, 0, 0), scale=(1, 1, 0.5), segs=40)


@item('studded_leather', (2, 3))
def studded_leather():
    plate(torso_outline(), 9, 'leather', bevel=2.5, subsurf=1)
    plate([(30, 106), (50, 106), (44, 94), (36, 94)], 10, 'darkstone', bevel=0.5)
    for y in range(24, 84, 12):
        rivets([(24 + 8 * k, y) for k in range(5)], 1.7, 'iron', z=10)
    for x in (16, 64):
        dome(x, 88, 0, 13, 'leather', scale=(1.1, 1, 0.8))
        rivets([(x - 5, 92), (x + 5, 92)], 1.5, 'iron', z=10)


@item('breast_plate', (2, 3))
def breast_plate():
    plate(torso_outline(), 8, 'leather', bevel=2.5, subsurf=1)
    plate([(40, 104), (60, 98), (63, 70), (56, 44), (40, 38), (24, 44), (17, 70), (20, 98)], 12, 'steel', bevel=2.5)
    rod([(22, 70, 12), (40, 66, 13), (58, 70, 12)], 1.8, 'blackiron')
    plate([(20, 18), (60, 18), (60, 12), (20, 12)], 10, 'leather', bevel=0.8)
    rivets([(26, 92), (54, 92), (24, 54), (56, 54)], 1.7, 'brass', z=12)


@item('gothic_plate', (2, 3))
def gothic_plate():
    plate_mail()
    for x in (12, 68):
        for k in range(3):
            mesh_object('Spike', cone(2 * U, 0.3 * U, 9 * U, 8), 'blackiron', loc=V3(x + (k - 1) * 6, 100, 10), rot=(-90, 0, 0))
    for y in (78, 58):
        rod([(26, y, 13), (40, y - 4, 14), (54, y, 13)], 1.4, 'gold')


@item('heavy_gloves', (2, 2))
def heavy_gloves():
    hand('leather', 'strap', knuckles='iron')
    rivets([(28, 18), (40, 18), (52, 18)], 1.8, 'iron', z=10)


@item('war_gauntlets', (2, 2))
def war_gauntlets():
    hand('steel', 'blackiron', knuckles='blackiron', cuff_flare=6)
    plate([(22, 56), (56, 56), (58, 40), (20, 40)], 12, 'steel', bevel=2)
    for x in (28, 40, 52):
        mesh_object('Spike', cone(1.8 * U, 0.3 * U, 6 * U, 8), 'blackiron', loc=V3(x, 48, 15), rot=(0, 0, 0))
    rivets([(26, 18), (54, 18)], 2, 'gold', z=11)


@item('mesh_belt', (2, 1))
def mesh_belt():
    plate([(2, 28), (78, 28), (78, 12), (2, 12)], 6, 'chain', bevel=2.5, subsurf=1)
    rod([(32, 30, 6), (48, 30, 6), (48, 10, 6), (32, 10, 6), (32, 30, 6)], 2, 'iron')
    rod([(40, 30, 7), (40, 11, 7)], 1.2, 'iron')


@item('plated_belt', (2, 1))
def plated_belt():
    plate([(2, 30), (78, 30), (78, 12), (2, 12)], 7, 'leather', bevel=2.5, subsurf=1)
    for x in (10, 22, 58, 70):
        plate([(x - 6, 29), (x + 6, 29), (x + 6, 13), (x - 6, 13)], 9, 'steel', bevel=1.2)
    plate([(30, 32), (50, 32), (50, 10), (30, 10)], 10, 'blackiron', bevel=1.2)
    ball(40, 21, 9, 4, 'ruby', scale=(1, 1, 0.6))


@item('heavy_boots', (2, 2))
def heavy_boots():
    boot('leather')
    for y in (66, 50, 34):
        rivets([(30, y), (52, y)], 1.6, 'iron', z=12.5)


@item('war_boots', (2, 2))
def war_boots():
    boot('chain', plate_mat='blackiron')
    for y in (60, 44):
        rod([(31, y, 15.5), (53, y, 15.5)], 1.2, 'gold')


# ---------------------------------------------------------------- Phase 4: the new runes

GLYPHS.update({
    'skar': [[(-5, 7), (5, -7)], [(-1, 7), (5, 1)], [(-5, -1), (1, -7)]],
    'uln': [[(-5, 7), (-5, -7), (5, -7), (5, 7)], [(0, 7), (0, -2)]],
    'thren': [[(-5, 7), (5, 7)], [(0, 7), (0, -7)], [(-4, 0), (4, 0)], [(-4, -7), (4, -7)]],
    'cael': [[(5, 7), (-5, 0), (5, -7)], [(0, 2), (0, -2)]],
    'oru': [[(0, 7), (-5, 2), (-3, -7), (3, -7), (5, 2), (0, 7)], [(0, -7), (0, -2)]],
    'brak': [[(-5, 7), (-5, -7)], [(-5, 7), (5, 3), (-5, 0), (5, -4), (-5, -7)]],
    'siv': [[(-5, 7), (5, 0), (-5, -7)], [(0, 7), (0, -7)]],
    'hask': [[(-5, 7), (-5, -7)], [(5, 7), (5, -7)], [(-5, 2), (5, -2)]],
    'nim': [[(-5, -7), (-5, 7), (5, -7), (5, 7)]],
    'zeth': [[(-5, 7), (5, 7), (-5, -7), (5, -7)], [(-3, 0), (3, 0)]],
    'graw': [[(5, 7), (-5, 7), (-5, -7), (5, -7), (5, -1), (0, -1)], [(0, 4), (5, 4)]],
    'ilm': [[(0, 7), (0, -7)], [(-5, 7), (-5, -7), (5, -7)]],
    'quor': [[(0, 7), (-5, 0), (0, -7), (5, 0), (0, 7)], [(2, -3), (6, -8)]],
})
for _rid in ('skar', 'uln', 'thren', 'cael', 'oru', 'brak', 'siv', 'hask', 'nim', 'zeth', 'graw', 'ilm', 'quor'):
    ITEMS[f'rune_{_rid}'] = ((1, 1), rune(_rid))


# ---------------------------------------------------------------- Phase 4: the new relics

def phial(liquid, cork='wood'):
    ball(20, 14, 0, 9.5, liquid, scale=(1, 1, 0.9))
    ring_(20, 14, 0, 9.5, 0.8, 'glass', rot=(90, 0, 0), segs=24)
    rod([(20, 22, 0), (20, 30, 0)], 3.2, 'glass')
    cyl(20, 32, 0, 3.4, 3, 5, cork, rot=(-90, 0, 0))


def pouch(mat, bits=None):
    ball(20, 15, 0, 12, mat, scale=(1, 0.85, 0.8))
    cyl(20, 27, 0, 4, 6.5, 8, mat, rot=(-90, 0, 0))
    ring_(20, 24, 0, 5, 1.2, 'strap', rot=(90, 0, 0), segs=16)
    for x, y in bits or ():
        ball(x, y, 1, 2.2, mat, segs=6, rings=4)


def bottle(liquid, label, seal):
    plate([(13, 24), (27, 24), (29, 6), (11, 6)], 10, liquid, z0=-5, bevel=3, subsurf=1)
    rod([(20, 24, 0), (20, 31, 0)], 3, 'glass')
    cyl(20, 33, 0, 3.4, 3, 4, seal, rot=(-90, 0, 0))
    plate([(14, 18), (26, 18), (26, 11), (14, 11)], 10.5, label, z0=-5, bevel=0.6)


def scale_(mat, glow):
    plate([(20, 35), (31, 24), (29, 9), (20, 4), (11, 9), (9, 24)], 3, mat, bevel=1.2)
    for y in (26, 18, 11):
        rod([(13, y, 2.4), (20, y - 4, 2.6), (27, y, 2.4)], 0.8, glow)
    ring_(20, 36, 0, 2.4, 0.8, 'strap', segs=12)


RELIC_ART = {
    'phial_of_fury': lambda: phial('orange_liquid', 'wax_red'),
    'ward_of_bones': lambda: (rod([(8, 8, 0), (32, 32, 0)], 3.2, 'oldbone'), rod([(32, 8, 0), (8, 32, 0)], 3.2, 'oldbone'),
                              ball(20, 20, 3, 6, 'bone'), ball(18, 21, 8, 1.4, 'soul'), ball(22, 21, 8, 1.4, 'soul')),
    'ember_flask': lambda: bottle('ember_core', 'paper', 'wax_red'),
    'thunder_jar': lambda: (ball(20, 16, 0, 11, 'glass', scale=(1, 1, 0.9)), ball(20, 16, 0, 6, 'sapphire'),
                            cyl(20, 29, 0, 5, 4, 6, 'brass', rot=(-90, 0, 0)), rod([(14, 22, 6), (20, 14, 7), (25, 10, 6)], 0.8, 'frost')),
    'hunters_snare': lambda: (ring_(20, 20, 0, 12, 1.6, 'iron', segs=32), [rod([(20 + 12 * math.cos(math.radians(a)), 20 + 12 * math.sin(math.radians(a)), 0),
                                                                              (20 + 6 * math.cos(math.radians(a)), 20 + 6 * math.sin(math.radians(a)), 1)], 1.1, 'steel') for a in range(0, 360, 45)]),
    'venom_sac': lambda: (ball(20, 17, 0, 11, 'poison', scale=(1, 0.9, 0.8)), cyl(20, 29, 0, 3, 4, 6, 'ghoul', rot=(-90, 0, 0))),
    'leech_totem': lambda: (plate([(14, 36), (26, 36), (28, 4), (12, 4)], 6, 'wood', bevel=1.5),
                            ball(17, 26, 6, 2, 'red_liquid'), ball(23, 26, 6, 2, 'red_liquid'), rod([(15, 14, 6.5), (25, 14, 6.5)], 1.2, 'char')),
    'smelling_salts': lambda: pouch('linen', [(15, 33), (20, 34), (25, 33)]),
    'antivenom': lambda: phial('emerald'),
    'tourniquet': lambda: (ring_(20, 20, 0, 11, 3, 'strap', rot=(0, 0, 0), segs=32), plate([(26, 26), (36, 26), (36, 20), (26, 20)], 6, 'iron', bevel=0.8)),
    'warming_stone': lambda: (ball(20, 18, 0, 12, 'stone', scale=(1, 0.8, 0.7)), rod([(12, 18, 7), (28, 18, 7)], 1, 'ember'), rod([(20, 10, 7), (20, 26, 7)], 1, 'ember')),
    'lightning_rod': lambda: (rod([(20, 4, 0), (20, 34, 0)], 2.2, 'brass'), rod([(14, 30, 1), (24, 24, 1), (16, 18, 1), (26, 12, 1)], 1, 'frost')),
    'salamander_scale': lambda: scale_('redstone', 'ember'),
    'yeti_pelt': lambda: (plate([(8, 32), (32, 34), (34, 8), (6, 6)], 5, 'fur', bevel=3), rod([(10, 20, 4), (30, 22, 4)], 1.2, 'strap')),
    'hags_finger': lambda: (rod([(12, 6, 0), (20, 22, 0), (26, 32, 0)], 3.2, 'ghoul', r_end=2.4), ball(27, 34, 1, 2.6, 'claw'), ring_(18, 18, 0, 3.6, 1, 'gold', rot=(70, 0, 30), segs=12)),
    'cracked_hourglass': lambda: (cyl(20, 6, 0, 10, 10, 3, 'wood', rot=(-90, 0, 0)), cyl(20, 34, 0, 10, 10, 3, 'wood', rot=(-90, 0, 0)),
                                  ball(20, 13, 0, 7, 'glass', scale=(1, 1.1, 1)), ball(20, 27, 0, 7, 'glass', scale=(1, 1.1, 1)), ball(20, 11, 0, 4, 'salt')),
    'war_horn': lambda: (rod([(8, 10, 0), (16, 18, 0), (26, 24, 0), (32, 32, 0)], 2.4, 'bone', r_end=6), ring_(32, 32, 0, 6, 1, 'brass', rot=(0, 90, 45), segs=16)),
    'smoke_bomb': lambda: (ball(20, 18, 0, 11, 'blackiron', scale=(1, 1, 0.9)), rod([(20, 28, 0), (24, 34, 0)], 1.2, 'linen'), ball(25, 35, 0, 1.6, 'ember')),
    'iron_tincture': lambda: bottle('chain', 'paper', 'blackiron'),
    'martyrs_relic': lambda: (plate([(17, 36), (23, 36), (23, 26), (33, 26), (33, 20), (23, 20), (23, 4), (17, 4), (17, 20), (7, 20), (7, 26), (17, 26)], 4, 'gold', bevel=1),
                              ball(20, 23, 3, 3, 'ruby')),
    'bloodstone': lambda: (ball(20, 20, 0, 12, 'redstone', scale=(1, 1.2, 0.8)), ball(16, 24, 7, 2, 'red_liquid')),
    'holy_symbol': lambda: (ring_(20, 20, 0, 11, 1.6, 'gold', segs=32), plate([(18.5, 34), (21.5, 34), (21.5, 6), (18.5, 6)], 3, 'gold', bevel=0.6),
                            plate([(8, 21.5), (32, 21.5), (32, 18.5), (8, 18.5)], 3, 'gold', bevel=0.6), ball(20, 20, 3, 2.6, 'sapphire')),
    'grave_dust': lambda: pouch('rag', [(14, 33), (19, 34), (24, 33), (28, 31)]),
    'assassins_mark': lambda: (plate([(20, 36), (26, 10), (20, 4), (14, 10)], 2.4, 'steel', bevel=1), ball(20, 24, 2, 2.4, 'crimson')),
}
for _id, _fn in RELIC_ART.items():
    ITEMS[f'relic_{_id}'] = ((1, 1), _fn)


# ---------------------------------------------------------------- main

def contact_sheet(names):
    from math import ceil
    tiles = [(n, np.array(bpy.data.images.load(os.path.join(OUT, n + '.png')).pixels[:]).reshape(ITEMS[n][0][1] * CELL, ITEMS[n][0][0] * CELL, 4)) for n in names]
    W = 12 * CELL * 2 + 13 * 8
    rows, x, y, row_h, placed = [], 8, 8, 0, []
    for n, t in tiles:
        h, w = t.shape[:2]
        if x + w + 8 > W:
            x, y, row_h = 8, y + row_h + 8, 0
        placed.append((x, y, t))
        x += w + 8
        row_h = max(row_h, h)
    H = y + row_h + 8
    sheet = np.zeros((H, W, 4), dtype=np.float32)
    sheet[...] = (0.06, 0.05, 0.045, 1)
    for x, y, t in placed:
        t = np.flipud(t)
        h, w = t.shape[:2]
        a = t[..., 3:]
        sheet[y:y + h, x:x + w, :3] = sheet[y:y + h, x:x + w, :3] * (1 - a) + t[..., :3] * a
    os.makedirs(os.path.join(G.ROOT, 'art', 'renders'), exist_ok=True)
    save_png(os.path.join(G.ROOT, 'art', 'renders', 'items_sheet.png'), (sheet * 255).astype(np.uint8))


if __name__ == '__main__':
    args = G.script_args()
    only = next((a.split('=', 1)[1].split(',') for a in args if a.startswith('--only=')), None)
    names = [n for n in ITEMS if not only or n in only or any(n.endswith('_' + o) for o in only)]
    for n in names:
        cells, fn = ITEMS[n]
        render_item(n, cells, fn)
    if '--sheet' in args:
        contact_sheet(names)
