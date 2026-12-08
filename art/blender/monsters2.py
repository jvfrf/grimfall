"""
The monsters of the four newer zones, built from the same parts as the first ones (monsters.py) and the
heroes (heroes.py): Rotwood, the Drowned Village, the Ashen Monastery and the Bone Pits.

blender --background --python art/blender/monsters2.py -- [--preview] [--only=rotwood_wolf,tide_witch] [--facings=dl,front]
Renders to art/renders/<monster id>/ and saves art/blender/<monster id>.blend, like monsters.py.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Vector, box, cone, half_sphere, limb, merge, sphere, torus  # noqa: E402
import bpy  # noqa: E402

import heroes as H  # noqa: E402
import monsters as M  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args
FACINGS = M.opt('facings', ['dl', 'front'])
V = lambda *a: Vector(a)  # noqa: E731


def materials():
    H.materials()
    Mt = G.MAT
    if 'drowned' in Mt:
        return
    Mt['drowned'] = G.material('Drowned skin', (0.13, 0.16, 0.16), rough=0.45, grit=0.5, bump=0.5, scale=60, sss=0.05)
    Mt['seaweed'] = G.material('Seaweed', (0.03, 0.06, 0.03), rough=0.6, grit=0.5, bump=0.6, scale=40)
    Mt['brine_robe'] = G.material('Brine robe', (0.04, 0.07, 0.08), rough=0.8, grit=0.5, bump=0.4, scale=70)
    Mt['fungus'] = G.material_mix('Fungal flesh', (0.12, 0.11, 0.07), (0.07, 0.10, 0.05), patch_scale=0.8, rough=0.7, scale=30)
    Mt['mushroom'] = G.material('Mushroom cap', (0.28, 0.08, 0.04), rough=0.5, grit=0.5, bump=0.5, scale=40)
    Mt['stalk'] = G.material('Mushroom stalk', (0.36, 0.32, 0.24), rough=0.7, grit=0.4, bump=0.3, scale=40)
    Mt['wolffur'] = G.material('Wolf fur', (0.08, 0.075, 0.065), rough=0.95, grit=0.6, bump=1.0, scale=160)
    Mt['ash'] = G.material('Ash robe', (0.10, 0.095, 0.09), rough=0.9, grit=0.5, bump=0.4, scale=70)
    Mt['soot'] = G.material('Sooty skin', (0.09, 0.06, 0.045), rough=0.6, grit=0.5, bump=0.4, scale=60)
    Mt['char'] = G.material('Charred', (0.04, 0.03, 0.03), rough=0.8, grit=0.6, bump=0.6, scale=20)


def recolor(prefix, mat):
    for ob in bpy.data.objects:
        if ob.name.startswith(prefix) and ob.type == 'MESH':
            ob.data.materials.clear()
            ob.data.materials.append(G.MAT[mat])


def mushrooms(fig, spots, s=1.0):
    """Caps on stalks growing out of a body: (pivot, x, y, z, size, tilt)."""
    for k, (on, x, y, z, r, tilt) in enumerate(spots):
        p = V(x * s, y * s, z * s)
        fig.part(f'Stalk.{k}', limb(r * 0.9 * s, r * 0.22 * s, r * 0.28 * s), 'stalk', on, p + V(0, 0, r * 0.45 * s), rot=(tilt, 0, tilt * 0.5))
        fig.part(f'Cap.{k}', half_sphere(r * 0.6 * s, (1, 1, 0.55)), 'mushroom', on, p + V(0, 0, r * 0.85 * s), rot=(tilt, 0, tilt * 0.5), subsurf=1)
        fig.part(f'Spot.{k}', sphere(r * 0.10 * s), 'poison', on, p + V(0, -r * 0.3 * s, r * 1.0 * s))


def strands(fig, spots, mat='seaweed', s=1.0):
    """Hanging strands (seaweed, rags): (pivot, x, y, z, length)."""
    for k, (on, x, y, z, ln) in enumerate(spots):
        fig.part(f'Strand.{k}', cone(0.025 * s, 0.004, ln * s, segs=5), mat, on, V(x * s, y * s, (z - ln / 2) * s), rot=(180, 0, 0), shaggy=0.01)


def claw_attack(stance):
    """The ghoul's two-handed rake, for any humanoid with claws."""
    atk = [stance,
           merge(stance, Spine=(18, 0, 25), Shoulder_R=(-150, 20, -20), Elbow_R=(-30, 0, 0), Shoulder_L=(-40, -10, 25)),
           merge(stance, Spine=(14, 0, 30), Shoulder_R=(-170, 20, -20), Elbow_R=(-20, 0, 0), Shoulder_L=(-50, -10, 30)),
           merge(stance, Spine=(45, 0, -10), Shoulder_R=(-60, 10, 20), Elbow_R=(-10, 0, 0), Shoulder_L=(-130, -20, 10), Elbow_L=(-30, 0, 0)),
           merge(stance, Spine=(50, 0, -20), Shoulder_R=(-20, 10, 30), Elbow_R=(-10, 0, 0), Shoulder_L=(-160, -20, 0), Elbow_L=(-20, 0, 0)),
           merge(stance, Spine=(48, 0, 15), Shoulder_R=(-20, 10, 20), Shoulder_L=(-60, -10, -30), Elbow_L=(-10, 0, 0)),
           merge(stance, Spine=(40, 0, 8), Shoulder_L=(-30, -10, -10)),
           stance]
    fwd = [0, 0.03, 0.04, -0.08, -0.12, -0.10, -0.04, 0]
    return atk, fwd


# ---------------------------------------------------------------- four-legged beasts (a wolf frame, after the rat)

WOLF = {
    'Hips': (0, 0.30, 0.62), 'Spine': (0, 0.02, 0.66), 'Neck': (0, -0.26, 0.72),
    'Tail.0': (0, 0.50, 0.64), 'Tail.1': (0, 0.70, 0.56), 'Tail.2': (0, 0.88, 0.46),
    'FrontLeg.L': (0.12, -0.20, 0.58), 'FrontPaw.L': (0.12, -0.24, 0.16),
    'FrontLeg.R': (-0.12, -0.20, 0.58), 'FrontPaw.R': (-0.12, -0.24, 0.16),
    'BackLeg.L': (0.13, 0.32, 0.58), 'BackPaw.L': (0.14, 0.42, 0.18),
    'BackLeg.R': (-0.13, 0.32, 0.58), 'BackPaw.R': (-0.14, 0.42, 0.18),
}


def beast(fur, eye, bony=False, scale=1.0):
    def build():
        materials()
        fig = G.Figure(WOLF, M.RAT_PARENT)
        fig.facing.scale = (scale, scale, scale)
        J = fig.J
        thin = 0.75 if bony else 1.0
        b = [(V(0, -0.10, 0.70), 0.20 * thin, (1.0, 1.25, 1.05)), (V(0, 0.12, 0.66), 0.16 * thin, (1.0, 1.2, 0.9)),
             (V(0, 0.30, 0.64), 0.16 * thin, (1.0, 1.1, 0.95))]
        b += G.capsule(V(0, -0.20, 0.74), V(0, -0.34, 0.82), 0.10 * thin, taper=0.9)        # neck
        b += G.capsule(V(0, -0.34, 0.83), V(0, -0.58, 0.76), 0.10, taper=0.45)           # head and snout
        for nm in ('L', 'R'):
            b += G.capsule(J[f'FrontLeg.{nm}'], J[f'FrontPaw.{nm}'], 0.06 * thin, taper=0.6)
            b += G.capsule(J[f'BackLeg.{nm}'] + V(0, -0.04, 0.02), J[f'BackPaw.{nm}'], 0.085 * thin, taper=0.5)
            b += G.capsule(J[f'FrontPaw.{nm}'], J[f'FrontPaw.{nm}'] + V(0, -0.07, -0.14), 0.04, taper=0.9)
            b += G.capsule(J[f'BackPaw.{nm}'], J[f'BackPaw.{nm}'] + V(0, -0.07, -0.16), 0.042, taper=0.9)
        seg = {'Hips': (V(0, 0.42, 0.62), V(0, 0.12, 0.66)), 'Spine': (V(0, 0.12, 0.66), V(0, -0.16, 0.70)), 'Neck': (V(0, -0.16, 0.70), V(0, -0.62, 0.74))}
        for nm in ('L', 'R'):
            seg[f'FrontLeg.{nm}'] = (J[f'FrontLeg.{nm}'], J[f'FrontPaw.{nm}'])
            seg[f'FrontPaw.{nm}'] = (J[f'FrontPaw.{nm}'], J[f'FrontPaw.{nm}'] + V(0, -0.08, -0.15))
            seg[f'BackLeg.{nm}'] = (J[f'BackLeg.{nm}'], J[f'BackPaw.{nm}'])
            seg[f'BackPaw.{nm}'] = (J[f'BackPaw.{nm}'], J[f'BackPaw.{nm}'] + V(0, -0.08, -0.17))
        bod = fig.flesh(b, seg, fur)
        if not bony:
            G.shag(bod, 0.03, 0.025)
        else:
            # ribs through the hide, a ridge of vertebrae, a bare skull of a head
            for k in range(5):
                fig.part(f'Rib.{k}', torus(0.15, 0.012, (1.0, 1.0, 1.15), arc=200, segs=12), 'bone', 'Spine', V(0, -0.10 + 0.07 * k, 0.66), rot=(90, 0, 180))
            for k in range(7):
                fig.part(f'Vert.{k}', cone(0.02, 0.004, 0.06, segs=5), 'bone', 'Spine' if k < 4 else 'Hips', V(0, -0.15 + 0.09 * k, 0.83 - 0.02 * k))
            fig.part('SkullTop', sphere(0.085, (0.9, 1.3, 0.8)), 'bone', 'Neck', V(0, -0.46, 0.84), subsurf=1)
        for k in range(3):
            a, c = J[f'Tail.{k}'], (J[f'Tail.{k + 1}'] if k < 2 else J['Tail.2'] + V(0, 0.18, -0.08))
            fig.bone(f'TailSeg.{k}', a, c, (0.045 if not bony else 0.02) - 0.008 * k, 'bone' if bony else fur, f'Tail.{k}', knob=1.1)
        for side in (1, -1):
            fig.part(f'Ear.{side}', cone(0.045, 0.004, 0.13, segs=6), fur if not bony else 'oldbone', 'Neck', V(0.07 * side, -0.32, 0.93), rot=(-10, 15 * side, 0), scale=(1, 0.5, 1))
            fig.part(f'Eye.{side}', sphere(0.017), eye, 'Neck', V(0.055 * side, -0.48, 0.86))
            for k in range(2):
                fig.part(f'Fang.{side}.{k}', cone(0.009, 0.001, 0.05, segs=5), 'bone', 'Neck', V((0.02 + 0.02 * k) * side, -0.62 + 0.03 * k, 0.70), rot=(180, 0, 0))
        fig.part('Nose', sphere(0.025), 'claw', 'Neck', V(0, -0.66, 0.77))
        for nm, leg in (('L', 'FrontPaw'), ('R', 'FrontPaw'), ('L', 'BackPaw'), ('R', 'BackPaw')):
            p = J[f'{leg}.{nm}'] + V(0, -0.09, -0.14)
            for k in range(3):
                fig.part(f'Claw.{leg}.{nm}.{k}', cone(0.009, 0.001, 0.05, segs=5), 'claw', f'{leg}.{nm}', p + V((k - 1) * 0.02, -0.03, 0), rot=(100, 0, 0))
        an = G.Animator(fig)
        idle, moves = [], []
        for i in range(8):
            sn = math.sin(i / 8 * 2 * math.pi)
            c = math.cos(i / 8 * 2 * math.pi)
            idle.append({'Neck': (-6 + 4 * sn, 0, 6 * c), 'Spine': (2 * sn, 0, 0), 'Tail.0': (-10 + 4 * sn, 0, 10 * c), 'Tail.1': (0, 0, 12 * c), 'Tail.2': (0, 0, 14 * c)})
            moves.append({'Hips': (0, 0, 0.008 * sn)})
        an.add('idle', idle, moves)
        atk = [
            {'Neck': (-6, 0, 0)},
            {'Neck': (-22, 0, 0), 'Spine': (-10, 0, 0), 'FrontLeg.L': (18, 0, 0), 'FrontLeg.R': (18, 0, 0), 'BackLeg.L': (-10, 0, 0), 'BackLeg.R': (-10, 0, 0)},
            {'Neck': (-30, 0, 0), 'Spine': (-16, 0, 0), 'FrontLeg.L': (26, 0, 0), 'FrontLeg.R': (26, 0, 0), 'BackLeg.L': (-16, 0, 0), 'BackLeg.R': (-16, 0, 0)},
            {'Neck': (18, 0, 0), 'Spine': (8, 0, 0), 'FrontLeg.L': (-50, 0, 0), 'FrontLeg.R': (-50, 0, 0), 'BackLeg.L': (34, 0, 0), 'BackLeg.R': (34, 0, 0), 'Tail.0': (20, 0, 0)},
            {'Neck': (26, 0, 0), 'Spine': (10, 0, 0), 'FrontLeg.L': (-44, 0, 0), 'FrontLeg.R': (-44, 0, 0), 'BackLeg.L': (30, 0, 0), 'BackLeg.R': (30, 0, 0), 'Tail.0': (24, 0, 0)},
            {'Neck': (14, 0, 12), 'Spine': (4, 0, 0), 'FrontLeg.L': (-16, 0, 0), 'FrontLeg.R': (-16, 0, 0), 'BackLeg.L': (12, 0, 0), 'BackLeg.R': (12, 0, 0)},
            {'Neck': (-6, 0, 0)},
        ]
        fwd = [0, 0.05, 0.08, -0.16, -0.20, -0.08, 0]
        up = [0, -0.03, -0.05, 0.08, 0.06, 0.01, 0]
        an.add('attack', atk, [{'Hips': (0, f, u)} for f, u in zip(fwd, up)])
        an.add('hit', [{'Neck': (-20, 0, 15), 'Spine': (-8, 0, 0), 'Tail.0': (-30, 0, 0)}, {'Neck': (-28, 0, 20), 'Spine': (-10, 0, 0), 'Tail.0': (-35, 0, 10)},
                       {'Neck': (-12, 0, 8), 'Tail.0': (-15, 0, 0)}, {}], [{'Hips': (0, b_, 0)} for b_ in (0.04, 0.06, 0.02, 0)])
        curl = {'FrontLeg.L': (-50, 0, 0), 'FrontLeg.R': (-40, 0, 0), 'BackLeg.L': (50, 0, 0), 'BackLeg.R': (40, 0, 0), 'FrontPaw.L': (60, 0, 0), 'BackPaw.L': (-60, 0, 0)}
        death = [{}, {'Neck': (-30, 0, 20)}, {'Neck': (-20, 0, -15), 'Spine': (0, 15, 0)},
                 merge(curl, Hips=(0, 35, 0), Neck=(-10, 0, 0)), merge(curl, Hips=(0, 65, 0), Neck=(10, 0, 0), Tail_0=(0, 0, 30)),
                 merge(curl, Hips=(0, 85, 0), Neck=(20, 0, 0), Tail_0=(0, 0, 40)), merge(curl, Hips=(0, 92, 0), Neck=(22, 0, 0), Tail_0=(0, 0, 45)),
                 merge(curl, Hips=(0, 90, 0), Neck=(20, 0, 0), Tail_0=(0, 0, 45))]
        drop = [0, 0, -0.04, -0.14, -0.28, -0.38, -0.42, -0.42]
        an.add('death', death, [{'Hips': (0, 0, d)} for d in drop])
        return fig, an
    return build


# ---------------------------------------------------------------- ghoul kin: the shambler, the drowned

def ghoul_kin(base, extra):
    def build():
        materials()
        fig, an = base()
        extra(fig)
        return fig, an
    return build


def shambler_extra(fig):
    J = fig.J
    s = 1.05
    mushrooms(fig, [('Spine', 0.10, 0.12, 1.48, 0.12, -20), ('Spine', -0.12, 0.10, 1.40, 0.10, 25), ('Spine', 0.02, 0.14, 1.25, 0.08, 10),
                    ('Neck', 0.04, 0.02, 1.86, 0.10, -10), ('Shoulder.L', 0.30, 0.02, 1.58, 0.07, -30), ('Shoulder.R', -0.30, 0.04, 1.56, 0.06, 30)], s)
    for k in range(6):
        a = k * 1.1
        fig.part(f'Spore.{k}', sphere(0.018 * s), 'poison', 'Spine', V(math.cos(a) * 0.22 * s, 0.08 + math.sin(a) * 0.1, (1.1 + 0.08 * k) * s))
    recolor('Eye.', 'poison')
    del J


def thrall_extra(fig):
    strands(fig, [('Neck', 0.07, 0.02, 1.88, 0.30), ('Neck', -0.05, 0.05, 1.88, 0.36), ('Neck', 0.0, 0.08, 1.86, 0.42),
                  ('Shoulder.L', 0.26, 0.0, 1.55, 0.30), ('Shoulder.R', -0.26, 0.02, 1.55, 0.26), ('Spine', 0.12, -0.18, 1.35, 0.30), ('Spine', -0.10, -0.17, 1.30, 0.34)])
    for k, (x, y, z) in enumerate([(0.14, -0.18, 1.30), (-0.16, -0.12, 1.42), (0.08, -0.2, 1.12), (0.25, 0.02, 1.50)]):
        fig.part(f'Barnacle.{k}', cone(0.022, 0.012, 0.025, segs=6), 'stone', 'Spine', V(x, y, z), rot=(80, 0, 0))
    recolor('Eye.', 'frost')
    recolor('Rags', 'seaweed')


def harpooner_extra(fig):
    thrall_extra(fig)
    for ob in bpy.data.objects:
        if ob.name.startswith(('Knife', 'KnifeGrip')):
            ob.hide_render = True
    h = fig.J['Hand.R'] + V(0, 0, -0.06)
    fig.part('HarpoonShaft', limb(1.5, 0.018, 0.02), 'wood', 'Blade', h + V(0, 0, 0.95))
    fig.part('HarpoonHead', cone(0.035, 0.002, 0.18, segs=6), 'rust', 'Blade', h + V(0, 0, 1.04))
    for side in (1, -1):
        fig.part(f'Barb.{side}', cone(0.012, 0.001, 0.08, segs=5), 'rust', 'Blade', h + V(0.03 * side, 0, 0.93), rot=(0, 150 * side, 0))
    fig.part('HarpoonRope', torus(0.07, 0.01, segs=12), 'linen', 'Blade', h + V(0, 0, 0.20), rot=(70, 0, 0))
    fig.part('FishHat', cone(0.16, 0.08, 0.10, segs=12), 'brine_robe', 'Neck', fig.J['Neck'] + V(0, 0, 0.30), subsurf=1)


# ---------------------------------------------------------------- brute kin: the Rotmother, the Corpse Hulk

def rotmother():
    materials()
    fig, an = M.brute(s=1.5, skin='fungus', club=False, mask=False, eye='poison', sores=False)
    s = 1.5
    mushrooms(fig, [('Spine', 0.16, 0.16, 1.50, 0.16, -25), ('Spine', -0.18, 0.14, 1.45, 0.14, 25), ('Spine', 0.0, 0.20, 1.32, 0.13, 5),
                    ('Spine', 0.20, -0.08, 1.20, 0.09, -40), ('Neck', 0.02, 0.03, 1.80, 0.12, 0), ('Shoulder.L', 0.36, 0.04, 1.58, 0.10, -35),
                    ('Shoulder.R', -0.36, 0.06, 1.55, 0.10, 35), ('Hips', 0.15, 0.12, 1.0, 0.08, -20)], s)
    fig.part('SporeSac', sphere(0.20 * s, (1, 0.8, 1)), 'poison', 'Spine', V(0, 0.22 * s, 1.30 * s), subsurf=1)
    strands(fig, [('Hips', 0.2, -0.1, 0.95, 0.5), ('Hips', -0.2, -0.05, 0.95, 0.45), ('Hips', 0.0, -0.22, 0.92, 0.5)], 'moss', s)
    return fig, an


def corpse_hulk():
    materials()
    fig, an = M.brute(s=1.35, skin='ghoul', club=True, mask=True, eye='soul', sores=False)
    s = 1.35
    for k, (z, w) in enumerate([(1.45, 0.42), (1.25, 0.46), (1.08, 0.40)]):
        fig.part(f'Stitch.{k}', torus(w * 0.5 * s, 0.008 * s, (1, 0.75, 1), arc=150, segs=14), 'strap', 'Spine', V(0, -0.02, z * s), rot=(0, 0, 195))
    for side in (1, -1):
        for k in range(3):
            fig.part(f'BoneSpike.{side}.{k}', cone(0.03 * s, 0.002, 0.18 * s, segs=6), 'oldbone', 'Spine', V((0.12 + 0.08 * k) * side * s, 0.16 * s, (1.50 - 0.06 * k) * s), rot=(-40, 25 * side, 0))
    recolor('ClubBody', 'oldbone')
    return fig, an


# ---------------------------------------------------------------- robed humans: the Tide Witch, the Ash Monk, the Flame Zealot, the Burning Abbot

def robed(shape, dress, cls_anim, scale=1.0, upright=None):
    def build():
        materials()
        fig = G.Figure(H.joints(**shape), H.PARENT)
        fig.facing.scale = (scale, scale, scale)
        dress(fig)
        an = G.Animator(fig)
        stance, attack, moves, _ = H.ANIMS[cls_anim]()
        keep = upright if upright is not None else H.UPRIGHT[cls_anim]

        def up(p):
            out = dict(p)
            for pivot, nm, k in keep:
                sx = p.get(f'Shoulder.{nm}', (0, 0, 0))[0] + p.get(f'Elbow.{nm}', (0, 0, 0))[0] + p.get(f'Hand.{nm}', (0, 0, 0))[0]
                out[pivot] = (-sx * k, 0, 0)
            return out
        stance = up(stance)
        idle, idle_moves = [], []
        for i in range(8):
            sn = math.sin(i / 8 * 2 * math.pi)
            sp = stance.get('Spine', (0, 0, 0))
            idle.append(up(merge(stance, Spine=(sp[0] + 2 * sn, sp[1], sp[2]), Neck=(stance.get('Neck', (0, 0, 0))[0] - 2 * sn, 0, 0))))
            idle_moves.append({'Hips': (0, 0, -0.04 + 0.01 * sn)})
        an.add('idle', idle, idle_moves)
        an.add('attack', [up(p) for p in attack], moves)
        G.humanoid_hit_death(an, stance)
        return fig, an
    return build


def tide_witch_dress(fig):
    H.body(fig, 'drowned', bulk=0.9, limb_r=0.9, female=True, gaunt=True)
    H.eyes(fig, 'frost', glow=True)
    H.chest(fig, 'brine_robe', r=0.26, female=True)
    H.robe(fig, 'brine_robe', 0.46, trim='seaweed')
    H.hood(fig, 'brine_robe', peak=True)
    H.bell_sleeves(fig, 'brine_robe')
    H.arms_legs(fig, boot='leather', bracer=None)
    hz = H.head_z(fig)
    strands(fig, [('Neck', 0.09, 0.02, hz + 0.05, 0.40), ('Neck', -0.09, 0.03, hz + 0.05, 0.46), ('Spine', 0.15, -0.18, 1.45, 0.35),
                  ('Spine', -0.13, -0.17, 1.40, 0.40), ('Hips', 0.2, -0.25, 0.70, 0.3), ('Hips', -0.22, -0.2, 0.65, 0.3)])
    H.staff(fig, crystal='frost')
    p = H.at_hand(fig, 'L', 'Orb', (0, -0.06, 0.04))
    fig.part('OrbCore', sphere(0.065), 'frost', 'Orb', p)
    for k in range(5):
        fig.part(f'Shell.{k}', cone(0.03, 0.012, 0.03, segs=8), 'linen', 'Spine', V(-0.12 + 0.06 * k, -0.24, 1.52 - 0.02 * abs(k - 2)), rot=(80, 0, 0))


def ash_monk_dress(fig):
    H.body(fig, 'soot', bulk=1.0, limb_r=1.05)
    H.eyes(fig, 'ember', glow=True)
    H.skirt(fig, 'ash', 0.25, 0.36, 0.50, shaggy=0.01)
    H.belt(fig, 'crimson', 0.23, None)
    fig.part('Sash', box((0.10, 0.48, 0.70)), 'ash', 'Spine', (0, -0.01, fig.J['Spine'].z + 0.26), rot=(0, 38, 0), subsurf=1)
    H.arms_legs(fig, boot='strap', bracer='strap', boot_h=0.18)
    hz = H.head_z(fig)
    for k in range(5):
        fig.part(f'Bead.{k}', sphere(0.02), 'wood', 'Spine', (-0.12 + 0.06 * k, -0.20, 1.50 - 0.04 * abs(k - 2)))
    for nm in ('L', 'R'):
        hd = fig.J[f'Hand.{nm}']
        fig.part(f'FistFire.{nm}', sphere(0.055), 'ember', f'Hand.{nm}', hd + V(0, -0.02, -0.06))
    fig.part('Brand', sphere(0.02), 'ember', 'Neck', (0, -0.095, hz + 0.05))


def zealot_dress(fig):
    H.body(fig, 'pale', bulk=0.95, limb_r=0.9, gaunt=True)
    H.eyes(fig, 'ember', glow=True)
    H.chest(fig, 'ash', r=0.27)
    H.robe(fig, 'ash', 0.42, trim='ember_robe')
    H.hood(fig, 'ember_robe', peak=True, mask='char')
    H.bell_sleeves(fig, 'ash')
    H.arms_legs(fig, boot='leather', bracer=None)
    H.staff(fig, crystal='ember')
    H.flame_orb(fig)
    fig.part('Censer', sphere(0.05, (1, 1, 1.2)), 'brass', 'Staff', fig.J['Hand.R'] + V(0, 0, 0.70))


def abbot_dress(fig):
    H.body(fig, 'soot', bulk=1.35, limb_r=1.15)
    H.eyes(fig, 'ember', glow=True)
    H.chest(fig, 'ember_robe', r=0.32)
    H.robe(fig, 'ember_robe', 0.50, trim='gold')
    H.bell_sleeves(fig, 'ember_robe')
    H.pauldrons(fig, 'gold', 0.14, trim='ember')
    H.cape(fig, 'char', 1.15, 0.6)
    H.arms_legs(fig, boot='blackiron', bracer=None)
    hz = H.head_z(fig)
    fig.part('Mitre', cone(0.11, 0.05, 0.30, segs=12), 'gold', 'Neck', (0, 0.0, hz + 0.20), subsurf=1)
    fig.part('MitreGem', sphere(0.025), 'ember', 'Neck', (0, -0.09, hz + 0.18))
    fig.part('Stole', box((0.12, 0.03, 0.9)), 'crimson', 'Spine', (0, -0.27, fig.J['Spine'].z - 0.05), rot=(-6, 0, 0), subsurf=1)
    for nm in ('L', 'R'):
        fig.part(f'ShoulderFlame.{nm}', cone(0.06, 0.005, 0.18, segs=8), 'ember', f'Shoulder.{nm}', fig.J[f'Shoulder.{nm}'] + V(0, 0, 0.20))
    H.staff(fig, crystal='ember')
    H.flame_orb(fig)


# ---------------------------------------------------------------- the Bone Mother

def bone_mother():
    materials()
    s = 1.45
    fig = G.Figure(M.human(s, width=0.95, arm=1.2), M.HUMAN_PARENT)
    M.skeleton(fig, s, 'oldbone', eye_mat='soul', ribs=6)
    J = fig.J
    nk = J['Neck']
    skull = nk + V(0, -0.02, 0.16 * s)
    for k in range(9):
        a = math.radians(20 * k - 80)
        fig.part(f'RibCrown.{k}', cone(0.015 * s, 0.002, (0.16 + 0.05 * (k % 2)) * s, segs=5), 'bone', 'Neck', skull + V(math.sin(a) * 0.10 * s, math.cos(a) * 0.04 * s, 0.13 * s), rot=(0, math.degrees(a) * 0.3, 0))
    fig.part('Shroud', cone(0.34 * s, 0.10 * s, 0.98 * s, segs=20), 'rag', 'Hips', J['Hips'] + V(0, 0.02, -0.40 * s), subsurf=1, shaggy=0.05)
    fig.part('Hood', half_sphere(0.15 * s, (1.1, 1.0, 1.25)), 'rag', 'Neck', skull + V(0, 0.07 * s, 0.01 * s), rot=(-100, 0, 0), subsurf=1, shaggy=0.02)
    strands(fig, [('Shoulder.L', 0.22, 0.04, 1.42, 0.45), ('Shoulder.R', -0.22, 0.04, 1.42, 0.40), ('Spine', 0.0, 0.10, 1.38, 0.55)], 'rag', s)
    fig.part('SoulFire', sphere(0.10 * s, (1.1, 0.8, 1.2)), 'soul', 'Spine', V(0, -0.01, 1.40 * s))
    for k in range(6):
        a = k * 1.05
        fig.part(f'Shard.{k}', cone(0.02 * s, 0.002, 0.12 * s, segs=5), 'bone', 'Spine', V(math.cos(a) * 0.40 * s, math.sin(a) * 0.3 * s, (1.6 + 0.08 * (k % 3)) * s), rot=(math.degrees(a), 30, 0))
    M.claws(fig, 'L', s, length=0.16)
    M.claws(fig, 'R', s, length=0.16)
    stance = {'Hips': (0, 0, -6), 'Spine': (14, 0, 6), 'Neck': (-18, 0, 0),
              'Shoulder.L': (-30, -10, 20), 'Elbow.L': (-40, 0, -5), 'Shoulder.R': (-35, 10, -20), 'Elbow.R': (-45, 0, 5),
              'Thigh.L': (-10, -6, 0), 'Knee.L': (12, 0, 0), 'Thigh.R': (8, 6, 0), 'Knee.R': (10, 0, 0)}
    an = G.Animator(fig)
    an.add('idle', *M.humanoid_idle(stance, breath=2, bob=0.015, hips=-0.03 * s))
    atk, fwd = claw_attack(stance)
    an.add('attack', atk, [{'Hips': (0, f * s, -0.03 * s)} for f in fwd])
    G.humanoid_hit_death(an, stance, s)
    return fig, an


# ---------------------------------------------------------------- the last bosses: the Rat King, Grimfang, Old Gullet, the Pale Regent

def rat_king():
    materials()
    fig, an = M.plague_rat()
    fig.facing.scale = (2.5, 2.5, 2.5)
    # a crown of finger bones on the head, a cloak of rags, sores along the back
    head = V(0, -0.27, 0.50)
    for k in range(7):
        a = math.radians(-60 + 20 * k)
        fig.part(f'CrownBone.{k}', cone(0.008, 0.002, 0.06 + 0.02 * (k % 2), segs=5), 'oldbone', 'Neck',
                 head + V(math.sin(a) * 0.055, math.cos(a) * 0.03, 0.02), rot=(0, math.degrees(a) * 0.4, 0))
    fig.part('CrownBand', torus(0.062, 0.009, (1, 0.7, 1), segs=16), 'gold', 'Neck', head + V(0, 0, -0.005))
    fig.part('Cloak', sphere(0.17, (1.1, 1.5, 0.55)), 'rag', 'Spine', V(0, 0.08, 0.50), subsurf=1, shaggy=0.02)
    for k in range(5):
        fig.part(f'Sore.{k}', sphere(0.018), 'poison', 'Hips', V(0.06 * (-1) ** k, 0.14 + 0.05 * k, 0.49 - 0.01 * k))
    return fig, an


def grimfang():
    materials()
    fig, an = beast('wolffur', 'ember', scale=1.7)()
    J = fig.J
    # a bone collar with hooks, scars, a ridge of bristles down the back
    fig.part('Collar', torus(0.13, 0.025, (1, 1.2, 1), segs=16), 'oldbone', 'Neck', V(0, -0.24, 0.76), rot=(70, 0, 0))
    for k in range(6):
        a = math.radians(60 * k)
        fig.part(f'Hook.{k}', cone(0.012, 0.001, 0.06, segs=5), 'bone', 'Neck', V(math.cos(a) * 0.13, -0.24 + math.sin(a) * 0.04, 0.76 + math.sin(a) * 0.1), rot=(0, 90, math.degrees(a)))
    for k in range(8):
        fig.part(f'Bristle.{k}', cone(0.02, 0.002, 0.09, segs=5), 'wolffur', 'Spine' if k < 5 else 'Hips', V(0, -0.14 + 0.07 * k, 0.86 - 0.01 * k), rot=(15, 0, 0))
    fig.part('Scar', box((0.012, 0.14, 0.01)), 'sore', 'Spine', V(0.17, 0.0, 0.74), rot=(0, 30, 20))
    del J
    return fig, an


def old_gullet():
    materials()
    fig, an = M.brute(s=1.6, skin='drowned', club=True, mask=False, eye='frost', sores=False)
    s = 1.6
    strands(fig, [('Neck', 0.1, 0.02, 1.7, 0.4), ('Neck', -0.08, 0.04, 1.7, 0.45), ('Spine', 0.2, -0.16, 1.45, 0.4),
                  ('Spine', -0.18, -0.14, 1.4, 0.45), ('Hips', 0.22, -0.1, 0.95, 0.35), ('Shoulder.L', 0.3, 0.0, 1.5, 0.35)], 'seaweed', s)
    for k, (x, y, z) in enumerate([(0.16, -0.2, 1.3), (-0.2, -0.16, 1.4), (0.08, -0.24, 1.15), (0.3, 0.0, 1.5), (-0.28, 0.02, 1.25), (0.0, -0.26, 1.0)]):
        fig.part(f'Barnacle.{k}', cone(0.03 * s, 0.016 * s, 0.03 * s, segs=6), 'stone', 'Spine', V(x * s, y * s, z * s), rot=(80, 0, 0))
    fig.part('Net', sphere(0.32 * s, (1.1, 0.5, 0.9)), 'rag', 'Spine', V(0, 0.18 * s, 1.35 * s), subsurf=1, shaggy=0.04)
    recolor('ClubBody', 'rust')
    return fig, an


def pale_regent():
    materials()
    s = 1.4
    fig = G.Figure(M.human(s, width=1.0, arm=1.1), M.HUMAN_PARENT)
    M.skeleton(fig, s, 'oldbone', eye_mat='frost', ribs=5)
    J = fig.J
    skull = J['Neck'] + V(0, -0.02, 0.16 * s)
    # a tall crown, a royal mantle, frost in the ribs, a staff of office
    fig.part('Crown', cone(0.11 * s, 0.08 * s, 0.12 * s, segs=12), 'gold', 'Neck', skull + V(0, 0.01, 0.12 * s))
    for k in range(6):
        a = math.radians(60 * k)
        fig.part(f'CrownSpike.{k}', cone(0.015 * s, 0.002, 0.08 * s, segs=5), 'gold', 'Neck', skull + V(math.cos(a) * 0.09 * s, math.sin(a) * 0.07 * s, 0.22 * s))
    fig.part('CrownGem', sphere(0.022 * s), 'frost', 'Neck', skull + V(0, -0.10 * s, 0.13 * s))
    fig.part('Mantle', cone(0.36 * s, 0.14 * s, 0.85 * s, segs=20), 'royal', 'Hips', J['Hips'] + V(0, 0.04, -0.30 * s), subsurf=1, shaggy=0.03)
    fig.part('Cape', box((0.5 * s, 0.05 * s, 0.9 * s)), 'royal', 'Spine', V(0, 0.16 * s, 1.15 * s), rot=(8, 0, 0), subsurf=1)
    for side in (1, -1):
        fig.part(f'Pauldron.{side}', half_sphere(0.09 * s), 'gold', f'Shoulder.{"L" if side > 0 else "R"}', J[f'Shoulder.{"L" if side > 0 else "R"}'] + V(0, 0, 0.03))
    fig.part('Heart', sphere(0.045 * s, (1, 0.8, 1.1)), 'frost', 'Spine', V(0, -0.01, 1.38 * s))
    h = J['Hand.R']
    # a frost orb held in the right hand, ringed with gold claws
    fig.part('HeldOrb', sphere(0.055 * s), 'frost', 'Hand.R', h + V(0, -0.03, -0.07 * s))
    for k in range(3):
        a = math.radians(120 * k)
        fig.part(f'OrbClaw.{k}', cone(0.01 * s, 0.002, 0.07 * s, segs=5), 'gold', 'Hand.R', h + V(math.cos(a) * 0.05 * s, -0.03 + math.sin(a) * 0.05 * s, -0.07 * s), rot=(180, 0, 0))
    M.claws(fig, 'L', s, length=0.12)
    stance = {'Hips': (0, 0, -4), 'Spine': (8, 0, 4), 'Neck': (-10, 0, 0),
              'Shoulder.L': (-30, -10, 20), 'Elbow.L': (-40, 0, -5), 'Shoulder.R': (-25, 10, -15), 'Elbow.R': (-55, 0, 5),
              'Thigh.L': (-8, -6, 0), 'Knee.L': (10, 0, 0), 'Thigh.R': (6, 6, 0), 'Knee.R': (8, 0, 0)}
    an = G.Animator(fig)
    an.add('idle', *M.humanoid_idle(stance, breath=2, bob=0.012, hips=-0.02 * s))
    atk, fwd = claw_attack(stance)
    an.add('attack', atk, [{'Hips': (0, f * s, -0.02 * s)} for f in fwd])
    G.humanoid_hit_death(an, stance, s)
    return fig, an


# (build, cell, anchor): sizes like monsters.py (mobs 96, the big ones 128, bosses and elites 144)
MONSTERS = {
    'rotwood_wolf': (beast('wolffur', 'ember', scale=1.1), 96, 0.78),
    'grave_hound': (beast('ghoul', 'soul', bony=True, scale=1.15), 96, 0.78),
    'fungal_shambler': (ghoul_kin(M.ghoul(1.05, 'fungus'), shambler_extra), 96, 0.8),
    'drowned_thrall': (ghoul_kin(M.ghoul(1.0, 'drowned'), thrall_extra), 96, 0.8),
    'drowned_harpooner': (ghoul_kin(M.ghoul(1.0, 'drowned', weapon='knife'), harpooner_extra), 128, 0.82),
    'rotmother': (rotmother, 144, 0.82),
    'corpse_hulk': (corpse_hulk, 128, 0.82),
    'tide_witch': (robed(dict(h=1.05, sw=0.20, hw=0.115), tide_witch_dress, 'pyromancer', scale=1.2), 144, 0.82),
    'ash_monk': (robed(dict(h=1.0, sw=0.24, hw=0.11), ash_monk_dress, 'shadowblade'), 96, 0.8),
    'flame_zealot': (robed(dict(h=1.0, sw=0.21, hw=0.11), zealot_dress, 'pyromancer'), 96, 0.8),
    'burning_abbot': (robed(dict(h=1.05, sw=0.27, hw=0.13), abbot_dress, 'pyromancer', scale=1.3), 144, 0.82),
    'bone_mother': (bone_mother, 144, 0.82),
    'rat_king': (rat_king, 144, 0.72),
    'grimfang': (grimfang, 144, 0.78),
    'old_gullet': (old_gullet, 144, 0.82),
    'pale_regent': (pale_regent, 144, 0.82),
}

if __name__ == '__main__':
    for mid in M.opt('only', list(MONSTERS)):
        build, cell, anchor = MONSTERS[mid]
        G.reset()
        fig, an = build()
        G.render_sprite(mid, fig, an, cell, FACINGS, preview=PREVIEW, anchor_frac=anchor, blend_name=f'{mid}.blend')
