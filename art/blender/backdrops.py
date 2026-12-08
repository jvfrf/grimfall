"""
Arena backdrops, from the same camera as the sprites, so fighters stand on the ground they're drawn on.

blender --background --python art/blender/backdrops.py -- [--preview] [--only=outer,depths,throne,rotwood,...]
Renders art/renders/arena_<stage>/backdrop.png (a stage: outer, depths, throne; or a zone id for a zone with its own) (640 x 360, the arena's own size) and saves
art/blender/arena_<stage>.blend. The world point (0, 0, 0) lands on arena pixel (320, 230); the middle
of the floor (about 10 x 7 m) is left clear for the fighters, and the light falls off into darkness.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Vector, box, cone, mesh_object, sphere, torus, tube  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args
W, H = 640, 360
GROUND_PX = (320, 230)
V = lambda *a: Vector(a)  # noqa: E731


def opt(name, default):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1].split(',')
    return default


# ---------------------------------------------------------------- props

def ground(mat, size=60, bumps=0.06, cuts=80):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=cuts, y_segments=cuts, size=size / 2)
    ob = mesh_object('Ground', bm, mat, smooth=True)
    tex = bpy.data.textures.new('GroundBumps', 'CLOUDS')
    tex.noise_scale = 1.2
    d = ob.modifiers.new('bumps', 'DISPLACE')
    d.texture = tex
    d.strength = bumps
    return ob


def rock(rng, loc, size, mat='stone'):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size)
    for v in bm.verts:
        v.co *= 1 + rng.uniform(-0.25, 0.25)
        v.co.z *= 0.6
    ob = mesh_object(f'Rock.{len(bpy.data.objects)}', bm, mat, loc=loc, rot=(0, 0, rng.uniform(0, 360)), smooth=True)
    return ob


def tuft(rng, loc, mat='grass', height=0.25):
    bm = bmesh.new()
    for k in range(rng.randint(4, 8)):
        a = rng.uniform(0, 2 * math.pi)
        lean = V(math.cos(a), math.sin(a), 0) * rng.uniform(0.04, 0.12)
        h = height * rng.uniform(0.6, 1.3)
        base = V(rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 0)
        v1 = bm.verts.new(base + V(-0.012, 0, 0))
        v2 = bm.verts.new(base + V(0.012, 0, 0))
        v3 = bm.verts.new(base + lean + V(0, 0, h))
        bm.faces.new((v1, v2, v3))
    return mesh_object(f'Tuft.{len(bpy.data.objects)}', bm, mat, loc=loc, rot=(0, 0, rng.uniform(0, 360)), smooth=False)


def dead_tree(rng, loc, height=4.0):
    """A gnarled dead tree from tubes: a trunk and a few crooked branches."""
    pts = [V(0, 0, 0)]
    for k in range(6):
        pts.append(pts[-1] + V(rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), height / 6))
    mesh_object(f'Trunk.{len(bpy.data.objects)}', tube(pts, 0.22, segs=10, r_end=0.05), 'wood', loc=loc)
    for k in range(5):
        start = pts[rng.randint(2, 5)]
        a = rng.uniform(0, 2 * math.pi)
        d = V(math.cos(a), math.sin(a), rng.uniform(0.3, 0.9)).normalized()
        b = [start]
        for _ in range(4):
            d = (d + V(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(-0.2, 0.3))).normalized()
            b.append(b[-1] + d * rng.uniform(0.3, 0.5))
        mesh_object(f'Branch.{len(bpy.data.objects)}', tube(b, 0.07, segs=6, r_end=0.01), 'wood', loc=loc)


def bones(rng, loc, n=4):
    for k in range(n):
        p = V(*loc) + V(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0.03)
        a = rng.uniform(0, 360)
        ob = mesh_object(f'Bone.{len(bpy.data.objects)}', G.cone(0.025, 0.025, rng.uniform(0.25, 0.45), segs=6), 'bone', loc=p, rot=(90, 0, a))
    mesh_object(f'Skull.{len(bpy.data.objects)}', sphere(0.09, (0.9, 1.05, 0.9)), 'bone', loc=V(*loc) + V(0, 0, 0.07), rot=(0, rng.uniform(-30, 30), rng.uniform(0, 360)))


def pillar(loc, height, r=0.45, mat='stone', broken=0.0, rng=None):
    ob = mesh_object(f'Pillar.{len(bpy.data.objects)}', G.cone(r * 1.05, r, height, segs=12), mat, loc=V(*loc) + V(0, 0, height / 2), smooth=False, bevel=0.03)
    mesh_object(f'Base.{len(bpy.data.objects)}', box((r * 2.6, r * 2.6, 0.3)), mat, loc=V(*loc) + V(0, 0, 0.15), smooth=False, bevel=0.03)
    if not broken:
        mesh_object(f'Cap.{len(bpy.data.objects)}', box((r * 2.6, r * 2.6, 0.3)), mat, loc=V(*loc) + V(0, 0, height + 0.15), smooth=False, bevel=0.03)
    return ob


def fire(loc, power=60, size=0.12, color=(1.0, 0.55, 0.25)):
    """A flame you can see and the light it throws."""
    mesh_object(f'Flame.{len(bpy.data.objects)}', G.cone(size * 0.7, 0.0, size * 2.2, segs=8), 'flame', loc=V(*loc) + V(0, 0, size * 1.1), smooth=True)
    mesh_object(f'Coal.{len(bpy.data.objects)}', sphere(size * 0.9, (1, 1, 0.5)), 'ember', loc=loc)
    li = bpy.data.objects.new('FireLight', bpy.data.lights.new('FireLight', 'POINT'))
    li.data.energy = power
    li.data.color = color
    li.data.shadow_soft_size = 0.3
    li.location = V(*loc) + V(0, 0, size * 3 + 0.3)
    G.scene().collection.objects.link(li)


def brazier(loc, power=120):
    mesh_object(f'BrazierLeg.{len(bpy.data.objects)}', G.cone(0.08, 0.06, 1.0, segs=8), 'blackiron', loc=V(*loc) + V(0, 0, 0.5))
    mesh_object(f'Bowl.{len(bpy.data.objects)}', G.half_sphere(0.35, (1, 1, 0.6)), 'blackiron', loc=V(*loc) + V(0, 0, 1.15), rot=(180, 0, 0))
    fire(V(*loc) + V(0, 0, 1.12), power, size=0.2)


def torch_post(loc, power=50, height=1.8):
    mesh_object(f'Post.{len(bpy.data.objects)}', G.cone(0.06, 0.05, height, segs=6), 'wood', loc=V(*loc) + V(0, 0, height / 2))
    fire(V(*loc) + V(0, 0, height + 0.05), power, size=0.1)


def pool_light(power=900, radius=7.0, color=(1.0, 0.82, 0.62), z=9):
    """The pool of light the fight happens in; everything further out falls into darkness."""
    li = bpy.data.objects.new('Pool', bpy.data.lights.new('Pool', 'SPOT'))
    li.data.energy = power * 20
    li.data.spot_size = math.radians(62)
    li.data.spot_blend = 1.0
    li.data.color = color
    li.data.shadow_soft_size = 2.0
    li.location = (0, 0.5, z)
    G.scene().collection.objects.link(li)


def setup(seed):
    G.reset()
    rng = random.Random(seed)
    G.lights()
    # dim the sprite light rig: backdrops get most of their light from the pool and the fires
    for name, k in (('Key', 0.05), ('Fill', 0.4), ('Rim', 0.0)):
        bpy.data.objects[name].data.energy *= k
    G.scene().world.node_tree.nodes['GlossSky'].inputs['Strength'].default_value = 0.25
    G.MAT['flame'] = G.material('Flame', (1.0, 0.5, 0.15), rough=0.3, emit=(1.0, 0.42, 0.1), emit_strength=3.0)
    cam = G.camera(W, H, (0, 0, 0))
    # put the world origin on arena pixel GROUND_PX instead of the image centre
    cam.data.shift_x = (W / 2 - GROUND_PX[0]) / W
    cam.data.shift_y = (GROUND_PX[1] - H / 2) / W
    G.render_settings(samples=160, preview=False, transparent=False)
    if PREVIEW:
        G.scene().render.resolution_percentage = 100
        G.scene().cycles.samples = 32
    return rng


def clear(p, rx=5.6, ry=3.6):
    """True if a point is outside the fighters' floor (an ellipse around the middle)."""
    return (p.x / rx) ** 2 + (p.y / ry) ** 2 > 1


def scatter(rng, n, fn, area=(-11, 11, -6, 12), keep_clear=True):
    for _ in range(n):
        p = V(rng.uniform(area[0], area[1]), rng.uniform(area[2], area[3]), 0)
        if keep_clear and not clear(p):
            continue
        fn(p)


# ---------------------------------------------------------------- the three stages

def outer():
    """The Blighted Moors: wet mud and dead grass, standing stones, a dead tree, old bones."""
    rng = setup(11)
    ground('mud', bumps=0.12)
    scatter(rng, 700, lambda p: tuft(rng, p))
    scatter(rng, 160, lambda p: tuft(rng, p, height=0.15), keep_clear=False)
    scatter(rng, 45, lambda p: rock(rng, p, rng.uniform(0.08, 0.35)))
    for k in range(6):    # black puddles
        p = V(rng.uniform(-10, 10), rng.uniform(-5, 10), 0.03)
        if clear(p):
            mesh_object(f'Puddle.{k}', sphere(rng.uniform(0.5, 1.2), (1, 0.6, 0.01)), 'water', loc=p)
    # a broken ring of standing stones behind the fight
    for k, a in enumerate((-60, -35, -12, 14, 40, 66)):
        r = 8.0
        p = V(math.sin(math.radians(a)) * r * 1.2, math.cos(math.radians(a)) * r, 0)
        h = rng.uniform(1.6, 3.2) if k != 2 else 0.9
        mesh_object(f'Menhir.{k}', box((0.9, 0.6, h), taper=(0.75, 0.8)), 'stone', loc=p + V(0, 0, h / 2), rot=(rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(-20, 20)), smooth=False, bevel=0.06)
    mesh_object('Lintel', box((3.2, 0.6, 0.5)), 'stone', loc=V(-0.4, 8.1, 3.0), rot=(0, 4, 3), smooth=False, bevel=0.05)
    mesh_object('LintelPost', box((0.9, 0.6, 2.9), taper=(0.85, 0.85)), 'stone', loc=V(1.4, 8.2, 1.45), smooth=False, bevel=0.06)
    dead_tree(rng, V(-8.5, 4.5, 0), 4.5)
    dead_tree(rng, V(9.0, 7.5, 0), 3.5)
    for p in (V(6.5, -3.5, 0), V(-6.8, -2.8, 0), V(3.0, 6.0, 0)):
        bones(rng, p, 5)
    torch_post(V(-5.5, 5.2, 0), power=40)
    torch_post(V(6.2, 4.6, 0), power=40)
    pool_light(power=420, color=(0.95, 0.85, 0.7))


def depths():
    """The Sunken Catacombs: flagstones, a vaulted back wall with niches, sarcophagi, candles."""
    rng = setup(23)
    ground('darkstone', bumps=0.02, cuts=40)
    # flagstones
    for i in range(-12, 13):
        for j in range(-6, 13):
            if rng.random() < 0.08:
                continue
            p = V(i * 1.0 + rng.uniform(-0.04, 0.04), j * 1.0 + rng.uniform(-0.04, 0.04), 0.0)
            mesh_object(f'Flag.{i}.{j}', box((0.94, 0.94, 0.08)), 'stone' if rng.random() < 0.7 else 'darkstone', loc=p + V(0, 0, rng.uniform(-0.02, 0.02)), rot=(rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(-2, 2)), smooth=False, bevel=0.03)
    # the back wall: arches between pillars, burial niches with skulls
    for k, x in enumerate(range(-12, 13, 4)):
        pillar(V(x, 7.6, 0), 5.0, r=0.5, mat='stone')
    mesh_object('BackWall', box((26, 0.8, 6.0)), 'darkstone', loc=V(0, 8.6, 3.0), smooth=False)
    for k, x in enumerate(range(-10, 11, 4)):
        mesh_object(f'Arch.{k}', torus(1.6, 0.22, (1, 1, 1), segs=16, arc=180), 'stone', loc=V(x, 7.9, 3.6), rot=(90, 0, 0))
        for row in range(2):
            for col in (-1, 1):
                q = V(x + col * 0.7, 8.15, 0.9 + row * 1.2)
                mesh_object(f'Niche.{k}.{row}.{col}', box((0.9, 0.3, 0.6)), 'darkstone', loc=q, smooth=False)
                if rng.random() < 0.7:
                    mesh_object(f'NicheSkull.{k}.{row}.{col}', sphere(0.12, (0.9, 1.05, 0.9)), 'bone', loc=q + V(0, -0.15, -0.12))
    # side walls fading into darkness
    for side in (-1, 1):
        mesh_object(f'SideWall.{side}', box((0.8, 20, 6.0)), 'darkstone', loc=V(13.5 * side, 0, 3.0), smooth=False)
    # sarcophagi, bone piles, black water, candles
    for k, (p, a) in enumerate(((V(-7.5, 3.5, 0), 10), (V(7.8, 2.0, 0), -15), (V(-8.5, -2.5, 0), 80))):
        mesh_object(f'Sarcophagus.{k}', box((1.0, 2.2, 0.8)), 'stone', loc=p + V(0, 0, 0.4), rot=(0, 0, a), smooth=False, bevel=0.05)
        mesh_object(f'Lid.{k}', box((1.1, 2.3, 0.18), taper=(0.85, 0.95)), 'darkstone', loc=p + V(0.1, 0.1, 0.89), rot=(0, 2, a + 8), smooth=False, bevel=0.04)
    for p in (V(5.5, -3.2, 0), V(-4.5, 5.5, 0), V(8.5, 5.5, 0), V(-6.0, -4.5, 0)):
        bones(rng, p, 7)
    for k in range(5):
        p = V(rng.uniform(-10, 10), rng.uniform(-5, 6), 0.06)
        if clear(p):
            mesh_object(f'Pool.{k}', sphere(rng.uniform(0.6, 1.4), (1, 0.6, 0.01)), 'water', loc=p)
    scatter(rng, 40, lambda p: rock(rng, p, rng.uniform(0.06, 0.2), 'darkstone'))
    for p in (V(-3.0, 6.8, 0), V(3.2, 6.9, 0), V(-6.9, 4.8, 0.85), V(7.4, 3.3, 0.85), V(0.5, 7.2, 0)):
        for c in range(3):
            q = p + V(rng.uniform(-0.25, 0.25), rng.uniform(-0.2, 0.2), 0)
            h = rng.uniform(0.15, 0.35)
            mesh_object(f'Candle.{len(bpy.data.objects)}', G.cone(0.04, 0.04, h, segs=8), 'bone', loc=q + V(0, 0, h / 2))
            fire(q + V(0, 0, h), power=6, size=0.025)
    for x in (-6, 6):   # wall torches
        mesh_object(f'Sconce.{x}', box((0.12, 0.3, 0.12)), 'blackiron', loc=V(x, 8.1, 2.6))
        fire(V(x, 7.9, 2.75), power=120, size=0.12)
    pool_light(power=300, color=(0.75, 0.8, 0.95))


def throne():
    """The Hollow Throne: polished stone, a red runner to a dais, the throne, braziers and banners."""
    rng = setup(37)
    ground('darkstone', bumps=0.01, cuts=40)
    for i in range(-7, 7):
        for j in range(-4, 7):
            p = V(i * 2.0 + 1.0, j * 2.0 + 1.0, 0.0)
            mesh_object(f'Tile.{i}.{j}', box((1.96, 1.96, 0.1)), 'stone' if (i + j) % 2 else 'darkstone', loc=p, smooth=False, bevel=0.02)
    mesh_object('Runner', box((2.6, 22, 0.04)), 'carpet', loc=V(0, 3, 0.07))
    for side in (-1, 1):
        mesh_object(f'RunnerHem.{side}', box((0.12, 22, 0.05)), 'gold', loc=V(1.36 * side, 3, 0.07))
    # the dais and the throne at the back
    for k, (w, d, z) in enumerate(((9, 3.6, 0.25), (7, 2.8, 0.55), (5, 2.0, 0.85))):
        mesh_object(f'Step.{k}', box((w, d, 0.3)), 'stone', loc=V(0, 7.0 - k * 0.3, z - 0.15 + 0.1), smooth=False, bevel=0.03)
    mesh_object('Seat', box((1.6, 1.2, 0.6)), 'blackiron', loc=V(0, 7.3, 1.2), smooth=False, bevel=0.04)
    mesh_object('ThroneBack', box((1.8, 0.35, 3.4), taper=(0.7, 1)), 'blackiron', loc=V(0, 7.9, 2.6), smooth=False, bevel=0.04)
    for k in range(5):
        x = (k - 2) * 0.36
        h = 0.9 - abs(k - 2) * 0.25
        mesh_object(f'ThroneSpike.{k}', G.cone(0.08, 0.0, h, segs=6), 'gold', loc=V(x, 7.9, 4.3 + h / 2))
    for side in (-1, 1):
        mesh_object(f'Armrest.{side}', box((0.25, 1.2, 0.5)), 'gold', loc=V(0.85 * side, 7.3, 1.6), smooth=False, bevel=0.03)
        mesh_object(f'ThroneSkull.{side}', sphere(0.14, (0.9, 1.05, 0.9)), 'bone', loc=V(0.85 * side, 6.75, 1.95))
    # pillars with banners, braziers flanking the floor
    for k, x in enumerate((-9, -5, 5, 9)):
        pillar(V(x, 7.0, 0), 6.0, r=0.55, mat='stone')
        mesh_object(f'Banner.{k}', box((1.3, 0.05, 3.2), taper=(1.0, 1)), 'royal', loc=V(x, 6.5, 3.6), smooth=False)
        mesh_object(f'BannerRod.{k}', G.cone(0.04, 0.04, 1.6, segs=6), 'gold', loc=V(x, 6.45, 5.25), rot=(0, 90, 0))
        mesh_object(f'BannerSigil.{k}', torus(0.3, 0.05, segs=12), 'gold', loc=V(x, 6.44, 3.9), rot=(90, 0, 0))
    mesh_object('BackWall', box((30, 0.8, 7.0)), 'darkstone', loc=V(0, 9.2, 3.5), smooth=False)
    for side in (-1, 1):
        brazier(V(7.0 * side, 2.0, 0), power=150)
        brazier(V(4.2 * side, 5.6, 0), power=110)
        mesh_object(f'SideWall.{side}', box((0.8, 22, 7.0)), 'darkstone', loc=V(14 * side, 0, 3.5), smooth=False)
    for p in (V(-6.5, -3.5, 0), V(7.0, -2.5, 0)):
        bones(rng, p, 6)
    pool_light(power=280, color=(1.0, 0.75, 0.6))


# ---------------------------------------------------------------- the newer zones (one backdrop each, by zone id)

def zone_materials():
    M = G.MAT
    M['cap'] = G.material('Mushroom cap', (0.26, 0.07, 0.04), rough=0.5, grit=0.5, bump=0.5, scale=20)
    M['stalk'] = G.material('Mushroom stalk', (0.34, 0.30, 0.22), rough=0.7, grit=0.4, bump=0.3, scale=30)
    M['glowcap'] = G.material('Glowing cap', (0.25, 0.45, 0.12), rough=0.3, emit=(0.4, 0.9, 0.2), emit_strength=2.0)
    M['silt'] = G.material_mix('Silt', (0.10, 0.10, 0.09), (0.07, 0.085, 0.075), patch_scale=0.3, scale=10)
    M['shallows'] = G.material('Shallows', (0.015, 0.025, 0.028), rough=0.06, grit=0.15, bump=0.08, scale=4)
    M['planks'] = G.material('Wet planks', (0.10, 0.07, 0.05), rough=0.6, grit=0.5, bump=0.3, scale=18)
    M['thatch'] = G.material('Rotten thatch', (0.13, 0.11, 0.06), rough=0.95, grit=0.6, bump=0.8, scale=50)
    M['ashground'] = G.material_mix('Ash', (0.10, 0.095, 0.09), (0.06, 0.055, 0.05), patch_scale=0.35, rough=0.95, scale=14)
    M['char'] = G.material('Charred wood', (0.035, 0.028, 0.025), rough=0.85, grit=0.6, bump=0.7, scale=25)
    M['soulfire'] = M['soul']
    M['firelight'] = G.material('Fire-lit glass', (0.5, 0.18, 0.05), rough=0.5, emit=(1.0, 0.38, 0.1), emit_strength=0.9)


def mushroom(rng, loc, h, glow=False):
    r = h * rng.uniform(0.35, 0.55)
    lean = (rng.uniform(-10, 10), rng.uniform(-10, 10), 0)
    mesh_object(f'Stem.{len(bpy.data.objects)}', G.cone(h * 0.12, h * 0.09, h, segs=10), 'stalk', loc=V(*loc) + V(0, 0, h / 2), rot=lean)
    mesh_object(f'Cap.{len(bpy.data.objects)}', G.half_sphere(r, (1, 1, 0.5)), 'glowcap' if glow else 'cap', loc=V(*loc) + V(0, 0, h * 0.95), rot=lean)


def log_(rng, loc, length, r=0.25, mat='wood'):
    a = rng.uniform(0, 360)
    mesh_object(f'Log.{len(bpy.data.objects)}', G.cone(r, r * 0.8, length, segs=10), mat, loc=V(*loc) + V(0, 0, r * 0.8), rot=(90, 0, a))


def hut(rng, loc, w, d, h, rot, ruin=0.0):
    """A sagging village house: wooden walls, a steep thatch roof, sometimes half-fallen."""
    p = V(*loc)
    mesh_object(f'HutWall.{len(bpy.data.objects)}', box((w, d, h)), 'planks', loc=p + V(0, 0, h / 2), rot=(0, rng.uniform(-3, 3), rot), smooth=False, bevel=0.04)
    roof = box((w * 1.15, d * 1.2, h * 0.9), taper=(0.05, 1.0))
    mesh_object(f'HutRoof.{len(bpy.data.objects)}', roof, 'thatch', loc=p + V(0, 0, h + h * 0.45 - ruin), rot=(0, ruin * 25, rot), smooth=False, bevel=0.03)
    mesh_object(f'HutDoor.{len(bpy.data.objects)}', box((w * 0.25, 0.05, h * 0.7)), 'darkstone', loc=p + V(0, 0, h * 0.35) + V(math.sin(math.radians(rot)) * d * 0.51, -math.cos(math.radians(rot)) * d * 0.51, 0), rot=(0, 0, rot), smooth=False)


def rotwood():
    """The Rotwood: a forest floor of rot and moss, crowded dead trees, mushrooms taller than men."""
    rng = setup(41)
    zone_materials()
    ground('mud', bumps=0.15)
    scatter(rng, 260, lambda p: mesh_object(f'MossPatch.{len(bpy.data.objects)}', sphere(rng.uniform(0.2, 0.6), (1, 0.8, 0.04)), 'moss', loc=p), keep_clear=False)
    scatter(rng, 500, lambda p: tuft(rng, p, 'moss', height=0.18))
    scatter(rng, 30, lambda p: rock(rng, p, rng.uniform(0.08, 0.3), 'stone'))
    for p, hh in ((V(-9.5, 5.5, 0), 5.5), (V(-6.5, 8.5, 0), 5.0), (V(-2.5, 9.5, 0), 6.0), (V(2.0, 9.0, 0), 5.0), (V(6.0, 8.0, 0), 5.5),
                  (V(9.5, 5.0, 0), 4.8), (V(-11, 0.5, 0), 4.5), (V(11, -1.0, 0), 4.5), (V(-8.0, -5.0, 0), 3.8)):
        dead_tree(rng, p + V(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0), hh)
    for p, hh, g in ((V(-6.5, 4.0, 0), 1.8, False), (V(-5.6, 4.6, 0), 1.0, True), (V(6.8, 3.4, 0), 2.2, False), (V(7.6, 4.2, 0), 1.2, True),
                     (V(-3.2, 6.2, 0), 1.3, True), (V(3.8, 6.4, 0), 1.0, False), (V(-7.5, -2.5, 0), 0.9, True), (V(7.2, -3.0, 0), 1.1, False),
                     (V(0.5, 7.4, 0), 1.6, False)):
        mushroom(rng, p, hh, g)
    scatter(rng, 40, lambda p: mushroom(rng, p, rng.uniform(0.15, 0.4), rng.random() < 0.4))
    log_(rng, V(-5.0, -4.0, 0), 3.5, 0.3)
    log_(rng, V(5.5, 6.0, 0), 4.0, 0.35)
    for p in (V(5.8, -3.8, 0), V(-4.5, 6.5, 0)):
        bones(rng, p, 4)
    torch_post(V(-4.8, 5.0, 0), power=30)
    pool_light(power=380, color=(0.8, 0.95, 0.7))


def drowned_village():
    """The Drowned Village: flooded silt, broken jetties, sagging huts, nets on poles, cold lanterns."""
    rng = setup(53)
    zone_materials()
    ground('silt', bumps=0.05)
    # standing floodwater all round the edges; the silt in the middle is where the fight happens
    for k in range(40):
        p = V(rng.uniform(-14, 14), rng.uniform(-8, 14), 0.03)
        if (p.x / 7.0) ** 2 + (p.y / 4.6) ** 2 > 1:
            mesh_object(f'Flood.{k}', sphere(rng.uniform(1.5, 3.5), (1, 0.65, 0.008)), 'shallows', loc=p)
    for k in range(8):
        p = V(rng.uniform(-6, 6), rng.uniform(-3.5, 3.5), 0.03)
        mesh_object(f'Puddle.{k}', sphere(rng.uniform(0.3, 0.7), (1, 0.6, 0.008)), 'shallows', loc=p)
    scatter(rng, 25, lambda p: rock(rng, p, rng.uniform(0.1, 0.3), 'darkstone'))
    scatter(rng, 200, lambda p: tuft(rng, p, 'grass', height=0.35))
    hut(rng, V(-8.5, 9.0, 0), 2.8, 2.4, 1.8, 8)
    hut(rng, V(-2.5, 10.5, 0), 2.6, 2.2, 1.7, -4, ruin=0.5)
    hut(rng, V(4.5, 10.0, 0), 3.0, 2.4, 1.9, -10)
    hut(rng, V(11.0, 6.0, 0), 2.4, 2.2, 1.7, -30, ruin=0.4)
    # a jetty running off to the side, posts sticking from the water
    for k in range(7):
        mesh_object(f'JettyPlank.{k}', box((1.4, 0.45, 0.08)), 'planks', loc=V(-11.0 + k * 0.05, -1.5 + k * 0.5, 0.45), rot=(0, rng.uniform(-4, 4), 5), smooth=False)
    for k, p in enumerate((V(-11.6, -1.5, 0), V(-10.4, -1.4, 0), V(-11.4, 1.6, 0), V(-10.2, 1.6, 0), V(6.0, -4.8, 0), V(8.5, 1.0, 0), V(-7.0, 2.0, 0))):
        h = rng.uniform(0.8, 1.6)
        mesh_object(f'Post.{k}', G.cone(0.09, 0.07, h, segs=6), 'planks', loc=p + V(0, 0, h / 2), rot=(rng.uniform(-8, 8), rng.uniform(-8, 8), 0))
    for k, (a, b) in enumerate(((V(6.0, -4.8, 1.3), V(8.5, 1.0, 1.2)), (V(-11.4, 1.6, 1.1), V(-7.0, 2.0, 1.0)))):
        mesh_object(f'Rope.{k}', tube([a, (a + b) / 2 + V(0, 0, -0.35), b], 0.02, segs=5), 'rag')
    # an upturned boat and drifting planks
    mesh_object('Boat', G.half_sphere(0.8, (1.0, 2.4, 0.45)), 'planks', loc=V(-6.0, -4.0, 0.05), rot=(180, 0, 30))
    scatter(rng, 10, lambda p: mesh_object(f'Drift.{len(bpy.data.objects)}', box((rng.uniform(0.6, 1.4), 0.2, 0.05)), 'planks', loc=p + V(0, 0, 0.06), rot=(0, 0, rng.uniform(0, 180)), smooth=False))
    for p in (V(-4.5, 5.6, 0), V(3.0, 6.2, 0), V(7.5, 2.5, 0)):
        torch_post(p, power=35)
    for li in [o for o in bpy.data.objects if o.name.startswith('FireLight')]:
        li.data.color = (0.6, 0.85, 1.0)
    pool_light(power=430, color=(0.72, 0.84, 0.95))


def ashen_monastery():
    """The Ashen Monastery: ash over flagstones, burnt pillars, a fire-lit nave behind, fallen beams, embers."""
    rng = setup(67)
    zone_materials()
    ground('ashground', bumps=0.03, cuts=40)
    for i in range(-12, 13):
        for j in range(-6, 13):
            if rng.random() < 0.25:
                continue
            p = V(i * 1.2 + rng.uniform(-0.05, 0.05), j * 1.2 + rng.uniform(-0.05, 0.05), 0.0)
            mesh_object(f'Flag.{i}.{j}', box((1.12, 1.12, 0.07)), 'stone' if rng.random() < 0.5 else 'darkstone', loc=p, rot=(rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(-2, 2)), smooth=False, bevel=0.03)
    scatter(rng, 160, lambda p: mesh_object(f'Ash.{len(bpy.data.objects)}', sphere(rng.uniform(0.25, 0.7), (1, 0.8, 0.05)), 'ashground', loc=p + V(0, 0, 0.04)), keep_clear=False)
    mesh_object('BackWall', box((26, 0.8, 7.0)), 'darkstone', loc=V(0, 9.0, 3.5), smooth=False)
    for k, x in enumerate(range(-9, 10, 6)):
        # tall arched windows with fire behind them
        mesh_object(f'Window.{k}', box((1.6, 0.3, 3.4)), 'firelight', loc=V(x, 8.62, 3.3), smooth=False)
        mesh_object(f'WinArch.{k}', torus(0.8, 0.15, segs=16, arc=180), 'stone', loc=V(x, 8.5, 5.0), rot=(90, 0, 0))
        for side in (-1, 1):
            mesh_object(f'Mullion.{k}.{side}', box((0.25, 0.4, 3.4)), 'stone', loc=V(x + 0.9 * side, 8.5, 3.3), smooth=False)
        li = bpy.data.objects.new('WindowGlow', bpy.data.lights.new('WindowGlow', 'POINT'))
        li.data.energy = 300
        li.data.color = (1.0, 0.45, 0.15)
        li.location = V(x, 8.0, 3.0)
        G.scene().collection.objects.link(li)
    for k, (x, y, h) in enumerate(((-8, 6.5, 5.5), (-4, 7.2, 3.2), (4, 7.2, 5.5), (8, 6.5, 2.4), (-10.5, 2.0, 1.6), (10.5, 1.5, 4.5))):
        pillar(V(x, y, 0), h, r=0.45, mat='char' if k % 2 else 'stone', broken=h < 4)
    for k, (p, a, ln) in enumerate(((V(-6.5, 3.5, 0), 25, 4.0), (V(7.0, 3.0, 0), -40, 3.5), (V(-3.5, -4.5, 0), 80, 3.0))):
        mesh_object(f'Beam.{k}', box((ln, 0.35, 0.35)), 'char', loc=p + V(0, 0, 0.2), rot=(0, rng.uniform(-6, 6), a), smooth=False, bevel=0.04)
    scatter(rng, 90, lambda p: mesh_object(f'Ember.{len(bpy.data.objects)}', sphere(rng.uniform(0.02, 0.05)), 'ember', loc=p + V(0, 0, 0.05)), keep_clear=False)
    mesh_object('Altar', box((2.4, 1.0, 1.0)), 'stone', loc=V(0, 7.4, 0.5), smooth=False, bevel=0.05)
    fire(V(0, 7.4, 1.05), power=90, size=0.25)
    brazier(V(-5.5, 5.0, 0), power=130)
    brazier(V(5.5, 5.0, 0), power=130)
    for side in (-1, 1):
        mesh_object(f'SideWall.{side}', box((0.8, 22, 7.0)), 'darkstone', loc=V(13.5 * side, 0, 3.5), smooth=False)
    pool_light(power=300, color=(1.0, 0.72, 0.5))


def bone_pits():
    """The Bone Pits: a pit floor ringed by rock walls, drifts of bones, a giant ribcage, soul-fire on spikes."""
    rng = setup(79)
    zone_materials()
    ground('dirt', bumps=0.12)
    # the pit walls: a ring of boulders stacked high behind and to the sides
    for k in range(70):
        a = math.radians(rng.uniform(-110, 110))
        r = rng.uniform(9.5, 12.5)
        p = V(math.sin(a) * r * 1.25, math.cos(a) * r, rng.uniform(0, 2.5))
        rock(rng, p, rng.uniform(0.8, 1.8), 'darkstone' if rng.random() < 0.6 else 'stone')
    # drifts of bones and skulls
    scatter(rng, 50, lambda p: bones(rng, p, rng.randint(3, 8)))
    scatter(rng, 25, lambda p: bones(rng, p, 3), keep_clear=False)
    # a huge ribcage arching behind the fight
    for k in range(6):
        y = 6.0 + k * 0.7
        mesh_object(f'GiantRib.{k}', torus(3.0 - k * 0.15, 0.16, (1.0, 1.0, 1.25), segs=20, arc=180), 'oldbone', loc=V(1.5, y, 0), rot=(-90, 0, 0))
    mesh_object('GiantSpine', G.cone(0.35, 0.25, 5.0, segs=10), 'oldbone', loc=V(1.5, 7.8, 3.7), rot=(90, 0, 0))
    mesh_object('GiantSkull', sphere(1.2, (1.0, 1.3, 0.85)), 'oldbone', loc=V(-6.5, 6.5, 0.7), rot=(0, 15, 30))
    for side in (-1, 1):
        mesh_object(f'GiantEye.{side}', sphere(0.28), 'darkstone', loc=V(-6.5 + 0.45 * side, 5.4, 0.95))
    # skulls on spikes with soul-fire
    for k, p in enumerate((V(-5.0, 4.8, 0), V(5.5, 4.5, 0), V(-8.5, 0.5, 0), V(8.8, -0.5, 0))):
        mesh_object(f'Spike.{k}', G.cone(0.06, 0.02, 1.8, segs=6), 'wood', loc=p + V(0, 0, 0.9))
        mesh_object(f'SpikeSkull.{k}', sphere(0.13, (0.9, 1.05, 0.9)), 'bone', loc=p + V(0, 0, 1.85))
        fire(p + V(0, 0, 2.0), power=45, size=0.08, color=(0.4, 1.0, 0.45))
    for o in [o for o in bpy.data.objects if o.name.startswith('Flame')]:
        o.data.materials.clear()
        o.data.materials.append(G.MAT['soul'])
    pool_light(power=330, color=(0.8, 0.95, 0.8))


STAGES = {'outer': outer, 'depths': depths, 'throne': throne, 'rotwood': rotwood, 'drowned_village': drowned_village,
          'ashen_monastery': ashen_monastery, 'bone_pits': bone_pits}

if __name__ == '__main__':
    for stage in opt('only', list(STAGES)):
        STAGES[stage]()
        name = f'arena_{stage}'
        out = os.path.join(G.ROOT, 'art', 'renders', 'preview' if PREVIEW else '', name)
        os.makedirs(out, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(G.ROOT, 'art', 'blender', f'{name}.blend'))
        G.scene().render.filepath = os.path.join(out, 'backdrop.png')
        bpy.ops.render.render(write_still=True)
        print('rendered', name)
