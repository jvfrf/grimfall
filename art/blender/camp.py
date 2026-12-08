"""
The camp between rounds, after Diablo 2's Rogue Encampment: a palisade of sharpened logs, the
waypoint by the wall, the Seer's tent, the Codex on a lectern, the Merchant's wagon, the Gambler's
table, all gathered round a fire.

blender --background --python art/blender/camp.py -- [--preview] [--only=backdrop,seer,merchant,gambler]

The camp is drawn at 42 px per metre (larger than the arena's 34, since it isn't doubled on screen).
The backdrop is 440 x 632, the camp column between the two docked windows; the fire is at its
pixel (220, 420), and every NPC stands where its hotspot is in packages/client/src/game/screens/camp.ts.
NPC sprites render facing the camera, turned a little towards the fire.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
import monsters as M  # noqa: E402  (the shared humanoid frame)
import backdrops as B  # noqa: E402  (ground, rocks, tufts, fires)
from grim import Matrix, Vector, box, cone, half_sphere, limb, merge, mesh_object, slab, sphere, torus, tube  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args
PX = 42
W, H = 440, 632
FIRE_PX = (220, 420)
V = lambda *a: Vector(a)  # noqa: E731
V3 = lambda p: Vector((p[0], p[1], p[2] if len(p) > 2 else 0))  # noqa: E731


def opt(name, default):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1].split(',')
    return default


def ground_at(px, py):
    """The ground point under a pixel of the backdrop (the fire is at FIRE_PX)."""
    return V((px - FIRE_PX[0]) / PX, (FIRE_PX[1] - py) / (PX * 0.5), 0)


# Where everyone stands, from the hotspots in camp.ts (frame x - 420 = backdrop x).
SPOTS = {
    'road': ground_at(640 - 420, 150),
    'seer': ground_at(505 - 420, 275),
    'codex': ground_at(780 - 420, 275),
    'merchant': ground_at(520 - 420, 520),
    'gambler': ground_at(770 - 420, 520),
    'player': ground_at(610 - 420, 470),
}

# ---------------------------------------------------------------- props


def half_tube(r, length, segs=16):
    """The top half of a cylinder lying along Y (a wagon's canvas cover)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=segs * 2, radius1=r, radius2=r, depth=length, matrix=Matrix.Rotation(math.radians(90), 4, 'X'))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    return bm


def prism(width, depth, height):
    """A ridge tent: a triangle (width x height) extruded along Y."""
    bm = bmesh.new()
    pts = [(-width / 2, -depth / 2, 0), (width / 2, -depth / 2, 0), (0, -depth / 2, height)]
    face = bm.faces.new([bm.verts.new(p) for p in pts])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def palisade(rng, y, x0, x1):
    x = x0
    while x < x1:
        r = rng.uniform(0.13, 0.18)
        h = rng.uniform(2.3, 2.9)
        p = V(x, y + rng.uniform(-0.08, 0.08), 0)
        tilt = (rng.uniform(-3, 3), rng.uniform(-3, 3), 0)
        mesh_object(f'Log.{len(bpy.data.objects)}', cone(r, r * 0.92, h, segs=8), 'wood', loc=p + V(0, 0, h / 2), rot=tilt)
        mesh_object(f'Tip.{len(bpy.data.objects)}', cone(r * 0.92, 0.0, 0.45, segs=8), 'wood', loc=p + V(0, 0, h + 0.2), rot=tilt)
        x += 2 * r + 0.02
    for z in (0.7, 1.7):
        mesh_object(f'Brace.{len(bpy.data.objects)}', box((x1 - x0, 0.12, 0.14)), 'wood', loc=V((x0 + x1) / 2, y - 0.2, z))


def barrel(p, r=0.3, h=0.8):
    mesh_object(f'Barrel.{len(bpy.data.objects)}', cone(r, r, h, segs=14), 'wood', loc=V3(p) + V(0, 0, h / 2))
    for z in (0.15, h - 0.15):
        mesh_object(f'Hoop.{len(bpy.data.objects)}', torus(r + 0.01, 0.02, segs=16), 'iron', loc=V3(p) + V(0, 0, z))


def crate(p, s=0.6, rot=0):
    mesh_object(f'Crate.{len(bpy.data.objects)}', box((s, s, s)), 'wood', loc=V3(p) + V(0, 0, s / 2), rot=(0, 0, rot), smooth=False, bevel=0.02)


def sack(p, r=0.28):
    mesh_object(f'Sack.{len(bpy.data.objects)}', sphere(r, (1, 0.9, 1.2)), 'canvas', loc=V3(p) + V(0, 0, r * 1.0), subsurf=1)


def round_tent(p, r=2.1, h=3.0, rot=0):
    """A big round tent like Akara's, with poles poking out of the top and a dark doorway."""
    mesh_object(f'Tent.{len(bpy.data.objects)}', cone(r, 0.12, h, segs=14), 'canvas', loc=V3(p) + V(0, 0, h / 2), rot=(0, 0, rot), smooth=False)
    for k in range(4):
        a = math.radians(k * 90 + 20 + rot)
        mesh_object(f'Pole.{len(bpy.data.objects)}', cone(0.04, 0.03, 0.9, segs=6), 'wood', loc=V3(p) + V(math.cos(a) * 0.12, math.sin(a) * 0.12, h + 0.25), rot=(math.cos(a) * 25, math.sin(a) * -25, 0))
    d = math.radians(rot - 90)
    door = V3(p) + V(math.cos(d) * r * 0.62, math.sin(d) * r * 0.62, 0.75)
    mesh_object(f'Door.{len(bpy.data.objects)}', slab([(0, -0.55, -0.75), (0, 0.55, -0.75), (0, 0, 0.8)], 0.05), 'darkstone', loc=door, rot=(0, 0, rot + 90), smooth=False)


def campfire(p):
    for k in range(9):
        a = 2 * math.pi * k / 9
        B.rock(random.Random(k), V3(p) + V(math.cos(a) * 0.62, math.sin(a) * 0.62, 0.02), 0.17, 'stone')
    for a in (20, 80, 140):
        mesh_object(f'FireLog.{len(bpy.data.objects)}', cone(0.08, 0.07, 0.9, segs=8), 'wood', loc=V3(p) + V(0, 0, 0.12), rot=(80, 0, a))
    mesh_object('Coals', sphere(0.38, (1, 1, 0.25)), 'ember', loc=V3(p) + V(0, 0, 0.06))
    B.fire(V3(p) + V(0, 0, 0.12), power=380, size=0.26, color=(1.0, 0.55, 0.22))


def wagon(p, rot=0):
    """The Merchant's covered wagon."""
    base = V3(p)
    R = rot
    def at(x, y, z):
        c, s = math.cos(math.radians(R)), math.sin(math.radians(R))
        return base + V(x * c - y * s, x * s + y * c, z)
    mesh_object('WagonBed', box((1.5, 2.6, 0.45)), 'wood', loc=at(0, 0, 0.85), rot=(0, 0, R), smooth=False, bevel=0.03)
    mesh_object('WagonCover', half_tube(0.8, 2.4), 'canvas', loc=at(0, 0, 1.05), rot=(0, 0, R), smooth=True)
    for k, (x, y) in enumerate(((-0.8, -0.85), (0.8, -0.85), (-0.8, 0.85), (0.8, 0.85))):
        mesh_object(f'Wheel.{k}', torus(0.45, 0.05, segs=16), 'wood', loc=at(x, y, 0.47), rot=(0, 90, R))
        mesh_object(f'Hub.{k}', cone(0.08, 0.08, 0.14, segs=8), 'iron', loc=at(x, y, 0.47), rot=(0, 90, R))
    mesh_object('Shaft', box((0.08, 1.6, 0.08)), 'wood', loc=at(0, -2.0, 0.55), rot=(-12, 0, R))
    for k in range(3):
        crate(at(-1.15, -0.4 + k * 0.7, 0), 0.5, R + k * 11)
    sack(at(1.1, 0.6, 0), 0.3)
    barrel(at(1.15, -0.5, 0), 0.27, 0.75)


def gambler_table(p):
    base = V3(p)
    mesh_object('TableTop', cone(0.62, 0.62, 0.06, segs=18), 'wood', loc=base + V(0, 0, 0.78))
    mesh_object('TableLeg', cone(0.08, 0.06, 0.76, segs=8), 'wood', loc=base + V(0, 0, 0.38))
    for k, (x, y, a) in enumerate(((-0.2, 0.05, 15), (0.05, -0.15, -30), (0.25, 0.2, 60))):
        mesh_object(f'Card.{k}', box((0.07, 0.11, 0.005)), 'paper', loc=base + V(x, y, 0.815), rot=(0, 0, a), smooth=False)
    for k, (x, y, n) in enumerate(((0.3, -0.15, 5), (-0.3, -0.25, 3))):
        for j in range(n):
            mesh_object(f'Coin.{k}.{j}', cone(0.04, 0.04, 0.012, segs=10), 'gold', loc=base + V(x, y, 0.82 + j * 0.013))
    mesh_object('Lantern', box((0.12, 0.12, 0.18)), 'brass', loc=base + V(-0.35, 0.3, 0.9), smooth=False)
    B.fire(base + V(-0.35, 0.3, 0.86), power=25, size=0.035, color=(1.0, 0.7, 0.35))
    for k, (x, y) in enumerate(((0.75, 0.4), (-0.7, 0.55))):
        mesh_object(f'Stool.{k}', cone(0.2, 0.2, 0.45, segs=10), 'wood', loc=base + V(x, y, 0.22))


def lectern(p):
    """The Codex: a book of runewords on a lectern, between two candles."""
    base = V3(p)
    mesh_object('LecternPost', box((0.18, 0.18, 1.0)), 'wood', loc=base + V(0, 0, 0.5), smooth=False, bevel=0.02)
    mesh_object('LecternFoot', box((0.6, 0.6, 0.08)), 'wood', loc=base + V(0, 0, 0.04), smooth=False, bevel=0.02)
    mesh_object('LecternTop', box((0.7, 0.5, 0.06)), 'wood', loc=base + V(0, 0, 1.06), rot=(25, 0, 0), smooth=False, bevel=0.01)
    for side in (-1, 1):
        mesh_object(f'Page.{side}', box((0.29, 0.4, 0.03)), 'paper', loc=base + V(0.155 * side, -0.01, 1.11), rot=(25, -6 * side, 0), smooth=False)
    mesh_object('BookCover', box((0.64, 0.44, 0.03)), 'royal', loc=base + V(0, 0.01, 1.09), rot=(25, 0, 0), smooth=False)
    for side in (-1, 1):
        q = base + V(0.6 * side, 0.15, 0)
        mesh_object(f'CandleStand.{side}', cone(0.03, 0.03, 0.9, segs=6), 'iron', loc=q + V(0, 0, 0.45))
        mesh_object(f'Candle.{side}', cone(0.035, 0.035, 0.16, segs=8), 'bone', loc=q + V(0, 0, 0.98))
        B.fire(q + V(0, 0, 1.06), power=12, size=0.03)


def waypoint(p):
    """A stone platform with a ring of glowing blue runes, D2's waypoint."""
    base = V3(p)
    mesh_object('WpBase', box((2.6, 2.6, 0.22)), 'stone', loc=base + V(0, 0, 0.11), smooth=False, bevel=0.04)
    mesh_object('WpTop', box((2.2, 2.2, 0.08)), 'darkstone', loc=base + V(0, 0, 0.26), smooth=False, bevel=0.02)
    mesh_object('WpRing', torus(0.8, 0.05, segs=24), 'wpglow', loc=base + V(0, 0, 0.31))
    mesh_object('WpInner', torus(0.45, 0.03, segs=20), 'wpglow', loc=base + V(0, 0, 0.31))
    for k in range(8):
        a = 2 * math.pi * k / 8
        mesh_object(f'WpRune.{k}', box((0.1, 0.2, 0.02)), 'wpglow', loc=base + V(math.cos(a) * 0.62, math.sin(a) * 0.62, 0.31), rot=(0, 0, math.degrees(a)), smooth=False)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        mesh_object(f'WpPost.{sx}.{sy}', box((0.3, 0.3, 0.7)), 'stone', loc=base + V(sx * 1.15, sy * 1.15, 0.45), smooth=False, bevel=0.03)
    li = bpy.data.objects.new('WpLight', bpy.data.lights.new('WpLight', 'POINT'))
    li.data.energy = 45
    li.data.color = (0.45, 0.7, 1.0)
    li.location = base + V(0, 0, 1.0)
    G.scene().collection.objects.link(li)


def weapon_rack(p, rot=0):
    base = V3(p)
    mesh_object('RackBar', box((1.4, 0.08, 0.08)), 'wood', loc=base + V(0, 0, 1.2), rot=(0, 0, rot))
    for side in (-1, 1):
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        mesh_object(f'RackPost.{side}', box((0.08, 0.08, 1.3)), 'wood', loc=base + V(0.7 * side * c, 0.7 * side * s, 0.65), rot=(0, 0, rot))
    for k in range(4):
        x = -0.5 + k * 0.33
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        q = base + V(x * c, x * s, 0)
        mesh_object(f'Spear.{k}', cone(0.02, 0.02, 1.8, segs=6), 'wood', loc=q + V(0, 0.05, 0.9), rot=(-8, 0, 0))
        mesh_object(f'SpearTip.{k}', cone(0.04, 0.0, 0.22, segs=6), 'iron', loc=q + V(0, -0.07, 1.9), rot=(-8, 0, 0))


def backdrop():
    G.reset()
    rng = random.Random(51)
    G.lights()
    for name, k in (('Key', 0.04), ('Fill', 0.35), ('Rim', 0.0)):
        bpy.data.objects[name].data.energy *= k
    G.scene().world.node_tree.nodes['GlossSky'].inputs['Strength'].default_value = 0.25
    G.MAT['flame'] = G.material('Flame', (1.0, 0.5, 0.15), rough=0.3, emit=(1.0, 0.42, 0.1), emit_strength=3.0)
    G.MAT['wpglow'] = G.material('Waypoint glow', (0.2, 0.35, 0.6), rough=0.3, emit=(0.3, 0.55, 1.0), emit_strength=0.7)
    cam = G.camera(W, H, (0, 0, 0), PX)
    big = max(W, H)
    cam.data.shift_x = (W / 2 - FIRE_PX[0]) / big
    cam.data.shift_y = (FIRE_PX[1] - H / 2) / big
    G.render_settings(samples=32 if PREVIEW else 192, transparent=False)
    G.scene().render.resolution_percentage = 100

    B.ground('mud', bumps=0.08)
    # the trodden path from the waypoint to the fire and round it
    clear_spots = [SPOTS[k] for k in SPOTS] + [V(0, 0, 0)]

    def open_ground(p, r=1.3):
        return all((p - c).length > r for c in clear_spots) and (abs(p.x) > 1.4 or p.y < -2.5)

    for _ in range(1400):
        p = V(rng.uniform(-6, 6), rng.uniform(-11, 15), 0)
        if open_ground(p):
            B.tuft(rng, p, height=rng.uniform(0.18, 0.38))
    for _ in range(25):
        p = V(rng.uniform(-6, 6), rng.uniform(-11, 15), 0)
        if open_ground(p, 1.6):
            B.rock(rng, p, rng.uniform(0.06, 0.18))

    palisade(rng, 15.8, -7.5, 7.5)
    waypoint(SPOTS['road'] + V(0, 0.6, 0))
    for x in (-2.2, 2.2):
        B.torch_post(V(x, 13.2, 0), power=60, height=2.0)
    round_tent(SPOTS['seer'] + V(-1.4, 3.2, 0), r=2.0, h=3.0, rot=-20)
    mesh_object('TentB', prism(2.6, 3.2, 2.0), 'canvas', loc=SPOTS['codex'] + V(1.6, 3.4, 0), rot=(0, 0, 8), smooth=False)
    lectern(SPOTS['codex'] + V(0.0, 0.5, 0))
    campfire((0, 0, 0))
    wagon(SPOTS['merchant'] + V(-1.9, 0.6, 0), rot=-8)
    gambler_table(SPOTS['gambler'] + V(0.2, 0.85, 0))
    # logs to sit on round the fire, a bedroll, barrels and crates by the wall, a weapon rack
    mesh_object('Bench.0', cone(0.2, 0.2, 1.6, segs=10), 'wood', loc=V(-1.6, 1.4, 0.2), rot=(0, 90, 35))
    mesh_object('Bench.1', cone(0.2, 0.2, 1.4, segs=10), 'wood', loc=V(1.7, 1.2, 0.2), rot=(0, 90, -30))
    mesh_object('Bedroll', cone(0.17, 0.17, 1.1, segs=10), 'crimson', loc=V(1.5, -1.3, 0.17), rot=(0, 90, 20), subsurf=1)
    for p in ((-4.8, 13.5), (-4.2, 13.9), (4.5, 13.6)):
        barrel(p)
    for p, r in (((-4.9, 12.3), 10), ((5.0, 12.5), -15), ((5.4, 11.7), 30)):
        crate(p, 0.65, r)
    weapon_rack(V(-4.4, 3.6, 0), rot=70)
    for p in ((4.8, -1.0), (4.4, 2.8)):
        sack(p)
    B.torch_post(V(-5.0, -2.5, 0), power=45, height=1.8)
    B.torch_post(V(5.2, 5.2, 0), power=45, height=1.8)
    # a dim moon over everything, the fire does the rest
    moon = bpy.data.objects.new('Moon', bpy.data.lights.new('Moon', 'SUN'))
    moon.data.energy = 0.18
    moon.data.color = (0.55, 0.65, 0.95)
    moon.rotation_euler = (math.radians(55), 0, math.radians(30))
    G.scene().collection.objects.link(moon)

    out = os.path.join(G.ROOT, 'art', 'renders', 'preview' if PREVIEW else '', 'camp_town')
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(G.ROOT, 'art', 'blender', 'camp_town.blend'))
    G.scene().render.filepath = os.path.join(out, 'backdrop.png')
    bpy.ops.render.render(write_still=True)
    print('rendered camp_town')


# ---------------------------------------------------------------- the camp's people

def seer():
    """A hooded seer in deep blue robes, with a staff crowned by a pale crystal (after Akara)."""
    s = 0.97
    fig = G.Figure(M.human(s, width=0.85), M.HUMAN_PARENT)
    M.flesh_humanoid(fig, s, 'skin', limb_r=0.75, chest=0.8, belly=0.75, head=0.95, neck=0.8)
    J = fig.J
    nk = J['Neck']
    fig.part('Robe', cone(0.42, 0.19, 1.05, segs=20), 'robe', 'Hips', V(0, 0.02, 0.50), subsurf=1, shaggy=0.015)
    fig.part('Bodice', sphere(0.21, (1.05, 0.85, 1.35), segs=18), 'robe', 'Spine', V(0, 0.0, 1.33), subsurf=1)
    fig.part('Hood', half_sphere(0.15, (1.0, 1.15, 1.25)), 'robe', 'Neck', nk + V(0, 0.03, 0.12), rot=(-15, 0, 0), subsurf=1)
    fig.part('Mantle', sphere(0.23, (1.15, 0.95, 0.4), segs=20), 'robe', 'Spine', V(0, 0.03, 1.52), subsurf=1)
    fig.part('Sash', torus(0.19, 0.025, (1, 0.85, 1), segs=16), 'gold', 'Hips', V(0, 0, 1.04))
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el = J[f'Shoulder.{nm}'], J[f'Elbow.{nm}']
        ang = math.degrees(math.atan2((el - sh).x, -(el - sh).z))
        fig.part(f'Sleeve.{nm}', limb(0.30, 0.09, 0.13), 'robe', f'Shoulder.{nm}', sh + V(0, 0, 0.02), rot=(0, -ang, 0))
    h = J['Hand.R'] + V(0, 0, -0.05)
    fig.add_pivot('Staff', h, 'Hand.R')
    fig.part('StaffShaft', limb(1.75, 0.025, 0.03), 'wood', 'Staff', h + V(0, 0, 1.05))
    fig.part('StaffCrook', torus(0.09, 0.02, segs=12), 'wood', 'Staff', h + V(0, 0, 1.12), rot=(90, 0, 0))
    fig.part('Crystal', sphere(0.05, (1, 1, 1.4), segs=10), 'frost', 'Staff', h + V(0, 0, 1.12))
    stance = {'Spine': (4, 0, 0), 'Neck': (-4, 0, 0), 'Shoulder.R': (-10, 0, -5), 'Elbow.R': (-60, 0, 0), 'Hand.R': (68, 0, 0),
              'Shoulder.L': (-18, 0, 12), 'Elbow.L': (-75, 0, -20), 'Hand.L': (0, 0, 0)}
    an = G.Animator(fig)
    poses, moves = M.humanoid_idle(stance, breath=1.5, bob=0.006, hips=0.0)
    for i, p in enumerate(poses):   # the free hand weaves slowly
        w = math.sin(i / len(poses) * 2 * math.pi)
        p['Elbow.L'] = (-75 - 10 * w, 0, -20 + 8 * w)
        p['Hand.L'] = (10 * w, 0, 15 * w)
    an.add('idle', poses, moves)
    return fig, an


def merchant():
    """A stout trader in a leather apron and a cap, hands on his belly."""
    s = 0.95
    fig = G.Figure(M.human(s, width=1.05), M.HUMAN_PARENT)
    M.flesh_humanoid(fig, s, 'skin', limb_r=1.1, chest=1.1, belly=1.55, head=1.0, neck=1.2)
    J = fig.J
    nk = J['Neck']
    fig.part('Shirt', sphere(0.28, (1.12, 0.95, 1.2), segs=18), 'linen', 'Spine', V(0, 0.01, 1.30), subsurf=1)
    fig.part('Vest', sphere(0.27, (1.12, 0.98, 0.85), segs=18), 'leather', 'Spine', V(0, 0.03, 1.33), subsurf=1)
    fig.part('Apron', box((0.46, 0.05, 0.78), taper=(0.8, 1)), 'apron', 'Spine', V(0, -0.40, 0.98), rot=(-12, 0, 0), subsurf=1)
    fig.part('Trousers', cone(0.30, 0.26, 0.5, segs=16), 'strap', 'Hips', V(0, 0, 0.82), subsurf=1)
    fig.part('Cap', half_sphere(0.12, (1.05, 1.1, 0.7)), 'crimson', 'Neck', nk + V(0, 0, 0.21), subsurf=1)
    fig.part('Beard', sphere(0.085, (1.1, 0.8, 1.0)), 'hair', 'Neck', nk + V(0, -0.08, 0.08), subsurf=1, shaggy=0.012)
    fig.part('Purse', sphere(0.07, (1, 0.7, 1.2)), 'leather', 'Hips', V(0.26, -0.12, 0.98), subsurf=1)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el, hd = J[f'Shoulder.{nm}'], J[f'Elbow.{nm}'], J[f'Hand.{nm}']
        a1 = math.degrees(math.atan2((el - sh).x, -(el - sh).z))
        a2 = math.degrees(math.atan2((hd - el).x, -(hd - el).z))
        fig.part(f'Sleeve.{nm}', limb(0.30, 0.13, 0.115), 'linen', f'Shoulder.{nm}', sh + V(0, 0, 0.03), rot=(0, -a1, 0))
        fig.part(f'Cuff.{nm}', limb(0.16, 0.11, 0.10), 'linen', f'Elbow.{nm}', el + V(0, 0, 0.02), rot=(0, -a2, 0))
        kn = J[f'Knee.{nm}']
        fig.part(f'Leg.{nm}', limb(0.32, 0.16, 0.14), 'strap', f'Thigh.{nm}', J[f'Thigh.{nm}'] + V(0, 0, -0.08))
        fig.part(f'Boot.{nm}', limb(0.34, 0.13, 0.12), 'leather', f'Knee.{nm}', kn + V(0, 0, -0.08))
    stance = {'Hips': (0, 0, 0), 'Spine': (-4, 0, 0), 'Neck': (-2, 0, 0),
              'Shoulder.L': (-12, 0, 8), 'Elbow.L': (-35, 0, -10), 'Shoulder.R': (-12, 0, -8), 'Elbow.R': (-35, 0, 10)}
    an = G.Animator(fig)
    poses, moves = M.humanoid_idle(stance, breath=2.0, bob=0.008, hips=0.0)
    for i, p in enumerate(poses):   # a slow nod
        p['Neck'] = (-2 + 6 * max(0.0, math.sin(i / len(poses) * 2 * math.pi)), 0, 0)
    an.add('idle', poses, moves)
    return fig, an


def gambler():
    """A lean gambler in a long crimson coat and a wide hat, flipping a coin."""
    s = 1.0
    fig = G.Figure(M.human(s, width=0.9), M.HUMAN_PARENT)
    M.flesh_humanoid(fig, s, 'skin', limb_r=0.8, chest=0.85, belly=0.8, head=0.95, neck=0.85)
    J = fig.J
    nk = J['Neck']
    fig.part('Coat', sphere(0.25, (1.08, 0.85, 1.35), segs=18), 'crimson', 'Spine', V(0, 0.01, 1.32), subsurf=1)
    fig.part('CoatTails', cone(0.34, 0.22, 0.75, segs=18), 'crimson', 'Hips', V(0, 0.03, 0.72), subsurf=1)
    fig.part('Belt', torus(0.2, 0.025, (1, 0.85, 1), segs=16), 'strap', 'Hips', V(0, 0, 1.03))
    fig.part('HatBrim', cone(0.24, 0.24, 0.02, segs=20), 'hair', 'Neck', nk + V(0, -0.01, 0.25), rot=(-8, 0, 0))
    fig.part('HatCrown', cone(0.12, 0.10, 0.16, segs=16), 'hair', 'Neck', nk + V(0, 0, 0.33), rot=(-8, 0, 0))
    fig.part('HatBand', cone(0.123, 0.12, 0.03, segs=16), 'gold', 'Neck', nk + V(0, 0, 0.27), rot=(-8, 0, 0))
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el = J[f'Shoulder.{nm}'], J[f'Elbow.{nm}']
        ang = math.degrees(math.atan2((el - sh).x, -(el - sh).z))
        fig.part(f'Sleeve.{nm}', limb(0.30, 0.095, 0.08), 'crimson', f'Shoulder.{nm}', sh + V(0, 0, 0.02), rot=(0, -ang, 0))
        kn = J[f'Knee.{nm}']
        fig.part(f'Breeches.{nm}', limb(0.42, 0.145, 0.12), 'hair', f'Thigh.{nm}', J[f'Thigh.{nm}'] + V(0, 0, -0.02))
        fig.part(f'Boot.{nm}', limb(0.38, 0.115, 0.105), 'leather', f'Knee.{nm}', kn + V(0, 0, -0.06))
    h = J['Hand.R'] + V(0, 0, -0.05)
    fig.add_pivot('Coin', h + V(0, -0.05, 0.08), 'Hand.R')
    stance = {'Hips': (0, 0, 8), 'Spine': (2, 0, -4), 'Neck': (-6, 0, 6),
              'Shoulder.R': (-35, 0, -10), 'Elbow.R': (-80, 0, 10), 'Hand.R': (20, 0, 0),
              'Shoulder.L': (-5, 0, 20), 'Elbow.L': (-20, 0, 0), 'Thigh.L': (-6, -6, 0), 'Knee.L': (8, 0, 0)}
    coin = fig.part('CoinMesh', cone(0.035, 0.035, 0.008, segs=12), 'gold', 'Coin', h + V(0, -0.05, 0.08))
    an = G.Animator(fig)
    poses, moves = M.humanoid_idle(stance, breath=1.5, bob=0.006, hips=0.0)
    flip = [0.0, 0.10, 0.18, 0.22, 0.18, 0.10, 0.0, 0.0]
    for i, p in enumerate(poses):   # flips a coin and catches it
        p['Elbow.R'] = (-80 - 25 * (flip[i] > 0.15), 0, 10)
        p['Coin'] = (i * 90, 0, 0)
        moves[i]['Coin'] = (0, 0, flip[i])
    an.add('idle', poses, moves)
    return fig, an


NPCS = {
    'seer': (seer, 20.0),
    'merchant': (merchant, 18.0),
    'gambler': (gambler, -22.0),
}

if __name__ == '__main__':
    for what in opt('only', ['backdrop', *NPCS]):
        if what == 'backdrop':
            backdrop()
            continue
        build, angle = NPCS[what]
        G.reset()
        fig, an = build()
        G.render_sprite(f'camp_{what}', fig, an, 112, ['front'], preview=PREVIEW, anchor_frac=0.86, blend_name=f'camp_{what}.blend',
                        px_per_m=PX, angles={'front': angle})
