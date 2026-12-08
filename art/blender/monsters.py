"""
Grimfall's monsters, in the same style as the Reaver (see grim.py).

blender --background --python art/blender/monsters.py -- [--preview] [--only=fallen_ghoul,plague_rat] [--facings=dl,front]
Renders to art/renders/<monster id>/ and saves art/blender/<monster id>.blend. Monsters stand on the
opponent's side, so they're rendered facing down-left (dl), plus front for menus.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Vector, box, cone, half_sphere, limb, merge, slab, sphere, torus, tube  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args


def opt(name, default):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1].split(',')
    return default


FACINGS = opt('facings', ['dl', 'front'])
V = lambda *a: Vector(a)  # noqa: E731

# ---------------------------------------------------------------- humanoid frame

HUMAN = {
    'Hips': (0, 0, 1.0), 'Spine': (0, 0, 1.12), 'Neck': (0, -0.01, 1.60),
    'Shoulder.L': (0.24, 0, 1.50), 'Elbow.L': (0.40, 0.01, 1.24), 'Hand.L': (0.50, -0.02, 1.02),
    'Shoulder.R': (-0.24, 0, 1.50), 'Elbow.R': (-0.40, 0.01, 1.24), 'Hand.R': (-0.50, -0.02, 1.02),
    'Thigh.L': (0.11, 0, 0.95), 'Knee.L': (0.13, -0.01, 0.52),
    'Thigh.R': (-0.11, 0, 0.95), 'Knee.R': (-0.13, -0.01, 0.52),
}
HUMAN_PARENT = {'Hips': 'Facing', 'Spine': 'Hips', 'Neck': 'Spine', 'Shoulder.L': 'Spine', 'Elbow.L': 'Shoulder.L', 'Hand.L': 'Elbow.L',
                'Shoulder.R': 'Spine', 'Elbow.R': 'Shoulder.R', 'Hand.R': 'Elbow.R', 'Thigh.L': 'Hips', 'Knee.L': 'Thigh.L',
                'Thigh.R': 'Hips', 'Knee.R': 'Thigh.R'}


def human(s=1.0, width=1.0, arm=1.0):
    """The humanoid joints scaled by s; width spreads shoulders and hips; arm lengthens the arms."""
    out = {}
    for k, (x, y, z) in HUMAN.items():
        p = V(x * width, y, z)
        if k.startswith(('Elbow', 'Hand')):
            sh = V(*HUMAN['Shoulder.' + k[-1]])
            sh.x *= width
            p = sh + (p - sh) * arm
        out[k] = tuple(p * s)
    return out


def ankle(fig, nm, s):
    return fig.J[f'Knee.{nm}'] + V(0, 0, -0.42 * s)


def skin_segments(fig, s):
    J = fig.J
    seg = {'Hips': (V(0, 0, 0.86 * s), J['Spine']), 'Spine': (J['Spine'], V(0, 0, 1.56 * s)), 'Neck': (V(0, 0, 1.56 * s), J['Neck'] + V(0, -0.02, 0.32 * s))}
    for nm in ('L', 'R'):
        seg[f'Shoulder.{nm}'] = (J[f'Shoulder.{nm}'], J[f'Elbow.{nm}'])
        seg[f'Elbow.{nm}'] = (J[f'Elbow.{nm}'], J[f'Hand.{nm}'])
        seg[f'Hand.{nm}'] = (J[f'Hand.{nm}'], J[f'Hand.{nm}'] + V(0, 0, -0.14 * s))
        seg[f'Thigh.{nm}'] = (J[f'Thigh.{nm}'], J[f'Knee.{nm}'])
        seg[f'Knee.{nm}'] = (J[f'Knee.{nm}'], ankle(fig, nm, s) + V(0, -0.1 * s, -0.1 * s))
    return seg


def flesh_humanoid(fig, s, mat, limb_r=1.0, chest=1.0, belly=1.0, head=1.0, neck=1.0, hand=1.0):
    J = fig.J
    sp, nk = J['Spine'], J['Neck']
    b = [
        (V(0, 0.0, 1.40 * s), 0.20 * s * chest, (1.2, 0.75, 1.0)),
        (V(0, 0.02, 1.22 * s), 0.19 * s * belly, (1.0, 0.85 * belly, 1.0)),
        (V(0, 0.0, 1.05 * s), 0.17 * s * max(belly * 0.9, 0.8), (1.05, 0.8, 0.8)),
        (V(0.15 * s, 0.02, 1.48 * s), 0.10 * s * chest, (1, 1, 1)), (V(-0.15 * s, 0.02, 1.48 * s), 0.10 * s * chest, (1, 1, 1)),
        (nk + V(0, -0.02, 0.16 * s * head), 0.10 * s * head, (0.95, 1.05, 1.1)),
    ]
    b += G.capsule(V(0, -0.01, 1.55 * s), nk + V(0, -0.01, 0.08 * s), 0.07 * s * neck)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el, hd = J[f'Shoulder.{nm}'], J[f'Elbow.{nm}'], J[f'Hand.{nm}']
        b.append((sh + V(0.02 * side, 0, 0), 0.10 * s * limb_r, (1, 1, 1)))
        b += G.capsule(sh, el, 0.08 * s * limb_r, taper=0.8)
        b += G.capsule(el, hd, 0.065 * s * limb_r, taper=0.75)
        b.append((hd + V(0.01 * side, 0, -0.05 * s * hand), 0.06 * s * hand, (0.9, 1.0, 1.2)))
        th, kn, an = J[f'Thigh.{nm}'], J[f'Knee.{nm}'], ankle(fig, nm, s)
        b += G.capsule(th, kn, 0.11 * s * limb_r, taper=0.72)
        b += G.capsule(kn, an, 0.08 * s * limb_r, taper=0.7)
        b += G.capsule(an, an + V(0, -0.14 * s, -0.04 * s), 0.05 * s)
    return fig.flesh(b, skin_segments(fig, s), mat)


def claws(fig, nm, s, n=3, length=0.11):
    hd = fig.J[f'Hand.{nm}'] + V(0, 0, -0.08 * s)
    for k in range(n):
        off = (k - (n - 1) / 2) * 0.025 * s
        fig.part(f'Claw.{nm}.{k}', cone(0.012 * s, 0.001, length * s, segs=6), 'claw', f'Hand.{nm}', hd + V(off, -0.02 * s, -0.05 * s), rot=(170, 0, 0))


def glowing_eyes(fig, s, mat='eye', y=-0.09, z=0.17, apart=0.035, r=0.012):
    nk = fig.J['Neck']
    for side in (1, -1):
        fig.part(f'Eye.{side}', sphere(r * s), mat, 'Neck', nk + V(apart * s * side, y * s, z * s))


def skeleton(fig, s, mat, eye_mat='soul', ribs=5):
    """A body of bones: skull, spine, ribcage, pelvis and limb bones, all rigid on the pivots."""
    J = fig.J
    nk = J['Neck']
    skull = nk + V(0, -0.02, 0.16 * s)
    fig.part('Skull', sphere(0.10 * s, (0.88, 1.05, 1.0)), mat, 'Neck', skull, subsurf=1)
    fig.part('Jaw', box((0.11 * s, 0.09 * s, 0.05 * s)), mat, 'Neck', skull + V(0, -0.045 * s, -0.10 * s), subsurf=1)
    for side in (1, -1):
        fig.part(f'Socket.{side}', sphere(0.028 * s), 'blackiron', 'Neck', skull + V(0.036 * side * s, -0.075 * s, 0.0))
        fig.part(f'Eye.{side}', sphere(0.013 * s), eye_mat, 'Neck', skull + V(0.036 * side * s, -0.095 * s, 0.0))
    fig.bone('NeckBone', nk + V(0, 0, -0.06 * s), nk + V(0, -0.01, 0.07 * s), 0.022 * s, mat, 'Neck', knob=1.3)
    # the spine and ribs
    z0, z1 = J['Spine'].z, nk.z - 0.04 * s
    for k in range(8):
        z = z0 + (z1 - z0) * k / 7
        fig.part(f'Vertebra.{k}', sphere(0.032 * s, (1.2, 1, 0.8)), mat, 'Spine', V(0, 0.05 * s, z))
    for k in range(ribs):
        t = k / (ribs - 1)
        z = (1.50 - 0.30 * t) * s
        r = (0.17 - 0.03 * t) * s
        fig.part(f'Rib.{k}', torus(r, 0.014 * s, (1.0, 0.8, 1.0), arc=290, segs=14), mat, 'Spine', V(0, -0.0, z), rot=(0, 0, 180))
    fig.part('Sternum', box((0.04 * s, 0.03 * s, 0.22 * s)), mat, 'Spine', V(0, -0.135 * s, 1.40 * s), subsurf=1)
    fig.part('Pelvis', torus(0.12 * s, 0.03 * s, (1.1, 0.7, 1.0), segs=14), mat, 'Hips', J['Hips'] + V(0, 0, -0.02 * s), rot=(15, 0, 0))
    fig.bone('Clavicle', J['Shoulder.L'] + V(0, -0.02, 0), J['Shoulder.R'] + V(0, -0.02, 0), 0.018 * s, mat, 'Spine', knob=1.4)
    for side, nm in ((1, 'L'), (-1, 'R')):
        fig.bone(f'Humerus.{nm}', J[f'Shoulder.{nm}'], J[f'Elbow.{nm}'], 0.022 * s, mat, f'Shoulder.{nm}')
        fig.bone(f'Radius.{nm}', J[f'Elbow.{nm}'], J[f'Hand.{nm}'], 0.018 * s, mat, f'Elbow.{nm}')
        fig.part(f'HandBone.{nm}', box((0.05 * s, 0.07 * s, 0.09 * s)), mat, f'Hand.{nm}', J[f'Hand.{nm}'] + V(0, 0, -0.05 * s), subsurf=1)
        fig.bone(f'Femur.{nm}', J[f'Thigh.{nm}'], J[f'Knee.{nm}'], 0.027 * s, mat, f'Thigh.{nm}')
        an = ankle(fig, nm, s)
        fig.bone(f'Tibia.{nm}', J[f'Knee.{nm}'], an, 0.022 * s, mat, f'Knee.{nm}')
        fig.part(f'Foot.{nm}', box((0.07 * s, 0.18 * s, 0.04 * s)), mat, f'Knee.{nm}', an + V(0, -0.06 * s, -0.02 * s), subsurf=1)


# ---------------------------------------------------------------- shared poses

def humanoid_idle(stance, n=8, breath=2.0, bob=0.012, hips=-0.04):
    poses, moves = [], []
    for i in range(n):
        s = math.sin(i / n * 2 * math.pi)
        p = dict(stance)
        sx, sy, sz = p.get('Spine', (0, 0, 0))
        p['Spine'] = (sx + breath * s, sy, sz)
        for arm in ('Shoulder.L', 'Shoulder.R'):
            ax, ay, az = p.get(arm, (0, 0, 0))
            p[arm] = (ax - breath * 1.2 * s, ay, az)
        nx, ny, nz = p.get('Neck', (0, 0, 0))
        p['Neck'] = (nx - breath * s, ny, nz)
        poses.append(p)
        moves.append({'Hips': (0, 0, hips + bob * s)})
    return poses, moves


def run(name, build, cell, anchor=0.8):
    G.reset()
    fig, an = build()
    G.render_sprite(name, fig, an, cell, FACINGS, preview=PREVIEW, anchor_frac=anchor, blend_name=f'{name}.blend')


# ---------------------------------------------------------------- the ghouls

def ghoul(s=1.0, mat='ghoul', weapon=None, ears=False):
    def build():
        fig = G.Figure(human(s, width=0.85, arm=1.25), HUMAN_PARENT)
        flesh_humanoid(fig, s, mat, limb_r=0.75, chest=0.8, belly=0.7, head=0.95, neck=0.8, hand=1.1)
        J = fig.J
        nk = J['Neck']
        # a hollow face: brow ridge, jaw with teeth, glowing eyes
        fig.part('Brow', box((0.15 * s, 0.05 * s, 0.03 * s)), mat, 'Neck', nk + V(0, -0.09 * s, 0.20 * s), subsurf=1)
        fig.part('Jaw', box((0.10 * s, 0.08 * s, 0.05 * s)), mat, 'Neck', nk + V(0, -0.08 * s, 0.07 * s), subsurf=1)
        for k in range(4):
            fig.part(f'Tooth.{k}', cone(0.008 * s, 0.001, 0.03 * s, segs=5), 'bone', 'Neck', nk + V((k - 1.5) * 0.022 * s, -0.12 * s, 0.10 * s), rot=(180, 0, 0))
        glowing_eyes(fig, s, 'eye', y=-0.1, z=0.17, apart=0.035, r=0.011)
        if ears:
            for side in (1, -1):
                fig.part(f'Ear.{side}', cone(0.04 * s, 0.003, 0.14 * s, segs=6), mat, 'Neck', nk + V(0.10 * s * side, 0, 0.19 * s), rot=(0, -70 * side, 0), scale=(1, 0.4, 1))
        # ribs showing through the skin, a ragged loincloth, a strip of hair
        for k in range(3):
            fig.part(f'SkinRib.{k}', torus((0.17 - 0.015 * k) * s, 0.012 * s, (1.05, 0.72, 1.0), arc=160, segs=10), mat, 'Spine', V(0, 0.0, (1.40 - 0.07 * k) * s))
        fig.part('Rags', cone(0.22 * s, 0.17 * s, 0.26 * s, segs=14), 'rag', 'Hips', V(0, 0, 0.90 * s), subsurf=1, shaggy=0.04 * s)
        fig.part('Belt', torus(0.18 * s, 0.018 * s, (1, 0.85, 1), segs=16), 'strap', 'Hips', V(0, 0, 1.02 * s))
        fig.part('Hair', sphere(0.07 * s, (0.6, 1.2, 0.5)), 'hair', 'Neck', nk + V(0, 0.02 * s, 0.25 * s), subsurf=1, shaggy=0.02)
        claws(fig, 'L', s, length=0.13)
        if weapon == 'knife':
            h = J['Hand.R'] + V(0, 0, -0.06 * s)
            fig.add_pivot('Blade', h, 'Hand.R')
            fig.part('KnifeGrip', limb(0.12 * s, 0.018 * s, 0.018 * s), 'wood', 'Blade', h + V(0, 0, 0.06 * s))
            fig.part('Knife', slab([(0, 0, 0), (0, -0.025, 0.02), (0, -0.03, 0.22), (0, 0, 0.30), (0, 0.02, 0.20), (0, 0.02, 0.0)], 0.01 * s), 'rust', 'Blade', h + V(0, 0, 0.05 * s), smooth=False, scale=(s, s, s))
        else:
            claws(fig, 'R', s, length=0.13)

        stance = {'Hips': (0, 0, -8), 'Spine': (32, 0, 6), 'Neck': (-38, 0, 0),
                  'Shoulder.L': (-25, -10, 10), 'Elbow.L': (-40, 0, -5), 'Hand.L': (-10, 0, 0),
                  'Shoulder.R': (-35, 10, -10), 'Elbow.R': (-45, 0, 5), 'Hand.R': (30 if weapon else -10, 0, 0),
                  'Thigh.L': (-30, -6, 0), 'Knee.L': (40, 0, 0), 'Thigh.R': (5, 6, 0), 'Knee.R': (30, 0, 0)}
        an = G.Animator(fig)
        an.add('idle', *humanoid_idle(stance, breath=3, bob=0.015, hips=-0.10 * s))
        if weapon == 'knife':
            atk = [stance,
                   merge(stance, Spine=(25, 0, 25), Shoulder_R=(-10, 10, -30), Elbow_R=(-100, 0, 0)),
                   merge(stance, Spine=(20, 0, 32), Shoulder_R=(5, 10, -35), Elbow_R=(-110, 0, 0)),
                   merge(stance, Spine=(42, 0, -15), Shoulder_R=(-85, 5, 10), Elbow_R=(-10, 0, 0), Thigh_L=(-45, -6, 0), Knee_L=(45, 0, 0)),
                   merge(stance, Spine=(45, 0, -20), Shoulder_R=(-90, 5, 15), Elbow_R=(-5, 0, 0), Thigh_L=(-48, -6, 0), Knee_L=(48, 0, 0)),
                   merge(stance, Spine=(40, 0, -10), Shoulder_R=(-70, 8, 5), Elbow_R=(-25, 0, 0)),
                   merge(stance, Spine=(36, 0, 0), Shoulder_R=(-50, 10, -5), Elbow_R=(-40, 0, 0)),
                   stance]
            fwd = [0, 0.02, 0.03, -0.10, -0.12, -0.08, -0.03, 0]
        else:
            atk = [stance,
                   merge(stance, Spine=(18, 0, 25), Shoulder_R=(-150, 20, -20), Elbow_R=(-30, 0, 0), Shoulder_L=(-40, -10, 25)),
                   merge(stance, Spine=(14, 0, 30), Shoulder_R=(-170, 20, -20), Elbow_R=(-20, 0, 0), Shoulder_L=(-50, -10, 30)),
                   merge(stance, Spine=(45, 0, -10), Shoulder_R=(-60, 10, 20), Elbow_R=(-10, 0, 0), Shoulder_L=(-130, -20, 10), Elbow_L=(-30, 0, 0)),
                   merge(stance, Spine=(50, 0, -20), Shoulder_R=(-20, 10, 30), Elbow_R=(-10, 0, 0), Shoulder_L=(-160, -20, 0), Elbow_L=(-20, 0, 0)),
                   merge(stance, Spine=(48, 0, 15), Shoulder_R=(-20, 10, 20), Shoulder_L=(-60, -10, -30), Elbow_L=(-10, 0, 0)),
                   merge(stance, Spine=(40, 0, 8), Shoulder_L=(-30, -10, -10)),
                   stance]
            fwd = [0, 0.03, 0.04, -0.08, -0.12, -0.10, -0.04, 0]
        an.add('attack', atk, [{'Hips': (0, f * s, -0.10 * s)} for f in fwd])
        G.humanoid_hit_death(an, stance, s)
        return fig, an
    return build


# ---------------------------------------------------------------- skeletons

def bone_archer():
    s = 1.0
    fig = G.Figure(human(s, width=0.9), HUMAN_PARENT)
    skeleton(fig, s, 'bone')
    J = fig.J
    # a rag hood, a quiver on the back, a bow in the left hand
    fig.part('Hood', half_sphere(0.125, (1.0, 1.1, 1.05)), 'rag', 'Neck', J['Neck'] + V(0, 0.01, 0.17), rot=(-15, 0, 0), subsurf=1, shaggy=0.015)
    fig.part('Loin', box((0.20, 0.03, 0.30), taper=(1.3, 1)), 'rag', 'Hips', J['Hips'] + V(0, -0.10, -0.15), subsurf=1, shaggy=0.02)
    fig.part('Quiver', limb(0.45, 0.06, 0.05), 'leather', 'Spine', V(0.08, 0.17, 1.62), rot=(20, -15, 0))
    for k in range(3):
        fig.part(f'Fletch.{k}', box((0.02, 0.05, 0.08)), 'royal', 'Spine', V(0.08 + 0.02 * (k - 1), 0.12, 1.67), rot=(20, -15, 0))
    h = J['Hand.L'] + V(0, 0, -0.05)
    fig.add_pivot('Bow', h, 'Hand.L')
    # at rest the bow lies along the arm's forward-back line; raising the arm stands it upright
    R, half = 0.9, math.radians(36)
    arc = [(0, R * math.sin(-half + 2 * half * k / 16), R - R * math.cos(-half + 2 * half * k / 16)) for k in range(17)]
    fig.part('BowArc', tube(arc, 0.032, r_end=0.02), 'oldbone', 'Bow', h)
    fig.part('BowGrip', limb(0.10, 0.024, 0.024), 'leather', 'Bow', h + V(0, 0.05, 0.0), rot=(90, 0, 0))
    fig.part('String', tube([arc[0], arc[-1]], 0.007), 'bone', 'Bow', h)
    stance = {'Hips': (0, 0, -20), 'Spine': (4, 0, 20), 'Neck': (-4, 0, -15),
              'Shoulder.L': (-80, 0, 30), 'Elbow.L': (-5, 0, 0), 'Hand.L': (0, 0, 0),
              'Shoulder.R': (-40, 0, -20), 'Elbow.R': (-60, 0, 0),
              'Thigh.L': (-15, -6, 0), 'Knee.L': (15, 0, 0), 'Thigh.R': (12, 6, 0), 'Knee.R': (10, 0, 0)}
    rest = merge(stance, Shoulder_L=(-30, 0, 15), Elbow_L=(-20, 0, 0))
    an = G.Animator(fig)
    an.add('idle', *humanoid_idle(rest, breath=1.5, bob=0.006, hips=-0.02))
    draw = merge(stance, Shoulder_R=(-85, 0, -60), Elbow_R=(-130, 0, 0))
    atk = [rest, blend_pose(rest, stance, 0.5), stance, merge(stance, Shoulder_R=(-80, 0, -40), Elbow_R=(-100, 0, 0)), draw, draw,
           merge(stance, Shoulder_R=(-60, 0, -80), Elbow_R=(-40, 0, 0), Spine=(0, 0, 24)), blend_pose(stance, rest, 0.5), rest]
    an.add('attack', atk, [{'Hips': (0, 0, -0.02)}] * len(atk))
    G.humanoid_hit_death(an, rest, s)
    return fig, an


def blend_pose(a, b, t):
    return G.blend(a, b, t)


def skeleton_guard():
    s = 1.0
    fig = G.Figure(human(s, width=0.95), HUMAN_PARENT)
    skeleton(fig, s, 'bone')
    J = fig.J
    nk = J['Neck']
    fig.part('Helm', half_sphere(0.115, (1.0, 1.08, 1.0)), 'rust', 'Neck', nk + V(0, -0.02, 0.18), subsurf=1)
    fig.part('HelmRim', torus(0.115, 0.012, (1, 1.08, 1), segs=16), 'rust', 'Neck', nk + V(0, -0.02, 0.18))
    fig.part('Loin', box((0.22, 0.03, 0.30), taper=(1.3, 1)), 'rag', 'Hips', J['Hips'] + V(0, -0.10, -0.15), subsurf=1, shaggy=0.02)
    fig.part('Belt', torus(0.14, 0.02, (1.1, 0.8, 1), segs=16), 'strap', 'Hips', J['Hips'] + V(0, 0, 0.03))
    # a round shield on the left arm, a short sword in the right hand
    el, hd = J['Elbow.L'], J['Hand.L']
    fig.part('Shield', cone(0.24, 0.24, 0.03, segs=20), 'wood', 'Elbow.L', el.lerp(hd, 0.5) + V(0.06, -0.04, 0), rot=(0, 90, 0), subsurf=1)
    fig.part('ShieldRim', torus(0.24, 0.015, segs=20), 'rust', 'Elbow.L', el.lerp(hd, 0.5) + V(0.075, -0.04, 0), rot=(0, 90, 0))
    fig.part('Boss', half_sphere(0.06), 'rust', 'Elbow.L', el.lerp(hd, 0.5) + V(0.09, -0.04, 0), rot=(0, 90, 0))
    h = J['Hand.R'] + V(0, 0, -0.05)
    fig.add_pivot('Sword', h, 'Hand.R')
    fig.part('Hilt', limb(0.12, 0.016, 0.016), 'leather', 'Sword', h + V(0, 0, 0.06))
    fig.part('Guard', box((0.16, 0.03, 0.025)), 'rust', 'Sword', h + V(0, 0, 0.07), smooth=False)
    fig.part('Blade', slab([(0, -0.03, 0), (0, -0.025, 0.55), (0, 0, 0.64), (0, 0.025, 0.55), (0, 0.03, 0)], 0.012), 'rust', 'Sword', h + V(0, 0, 0.08), smooth=False)
    stance = {'Hips': (0, 0, -10), 'Spine': (8, 0, 6), 'Neck': (-8, 0, 0),
              'Shoulder.L': (-45, -10, 20), 'Elbow.L': (-60, 0, -10),
              'Shoulder.R': (-25, 0, -10), 'Elbow.R': (-70, 0, 10), 'Hand.R': (60, 0, 0),
              'Thigh.L': (-18, -6, 0), 'Knee.L': (22, 0, 0), 'Thigh.R': (14, 6, 0), 'Knee.R': (18, 0, 0)}
    an = G.Animator(fig)
    an.add('idle', *humanoid_idle(stance, breath=1.5, bob=0.008, hips=-0.04))
    atk = [stance,
           merge(stance, Spine=(0, 0, 30), Shoulder_R=(-110, 0, -40), Elbow_R=(-60, 0, 0), Hand_R=(20, 0, 0)),
           merge(stance, Spine=(-4, 0, 38), Shoulder_R=(-150, 0, -40), Elbow_R=(-40, 0, 0), Hand_R=(10, 0, 0)),
           merge(stance, Spine=(14, 0, 0), Shoulder_R=(-110, 0, 10), Elbow_R=(-10, 0, 0), Hand_R=(-20, 0, 0), Thigh_L=(-30, -6, 0), Knee_L=(30, 0, 0)),
           merge(stance, Spine=(24, 0, -28), Shoulder_R=(-60, 0, 40), Elbow_R=(-5, 0, 0), Hand_R=(-30, 0, 0), Thigh_L=(-34, -6, 0), Knee_L=(34, 0, 0)),
           merge(stance, Spine=(20, 0, -20), Shoulder_R=(-45, 0, 35), Elbow_R=(-20, 0, 0)),
           merge(stance, Spine=(12, 0, -4), Shoulder_R=(-30, 0, 5), Elbow_R=(-50, 0, 10)),
           stance]
    fwd = [0, 0.02, 0.03, -0.05, -0.09, -0.07, -0.03, 0]
    an.add('attack', atk, [{'Hips': (0, f, -0.04)} for f in fwd])
    G.humanoid_hit_death(an, stance, s)
    return fig, an


def bonelord():
    s = 1.35
    fig = G.Figure(human(s, width=1.1), HUMAN_PARENT)
    skeleton(fig, s, 'oldbone', eye_mat='soul', ribs=6)
    J = fig.J
    nk = J['Neck']
    skull = nk + V(0, -0.02, 0.16 * s)
    # a crown of old gold with spikes, soul fire in the ribcage, tattered royal robes
    fig.part('Crown', cone(0.105 * s, 0.115 * s, 0.07 * s, segs=16), 'gold', 'Neck', skull + V(0, 0, 0.09 * s))
    for k in range(6):
        a = math.radians(k * 60 + 30)
        fig.part(f'CrownSpike.{k}', cone(0.02 * s, 0.002, 0.10 * s, segs=5), 'gold', 'Neck', skull + V(math.cos(a) * 0.10 * s, math.sin(a) * 0.10 * s, 0.16 * s))
    fig.part('SoulFire', sphere(0.09 * s, (1.1, 0.8, 1.2)), 'soul', 'Spine', V(0, -0.01, 1.40 * s))
    fig.part('Robe', cone(0.32 * s, 0.18 * s, 0.70 * s, segs=18), 'royal', 'Hips', J['Hips'] + V(0, 0.02, -0.30 * s), subsurf=1, shaggy=0.05)
    fig.part('Mantle', sphere(0.26 * s, (1.2, 0.95, 0.40), segs=20), 'royal', 'Spine', V(0, 0.07 * s, 1.55 * s), subsurf=1, shaggy=0.04)
    fig.part('Cape', box((0.55 * s, 0.04, 1.2 * s), taper=(0.7, 1)), 'royal', 'Spine', V(0, 0.24 * s, 1.02 * s), rot=(10, 0, 0), subsurf=2)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh = J[f'Shoulder.{nm}']
        fig.part(f'Pauldron.{nm}', half_sphere(0.14 * s, (1.1, 1.0, 0.7)), 'blackiron', f'Shoulder.{nm}', sh + V(0.03 * side, 0, 0.04 * s), rot=(0, -25 * side, 0), subsurf=1)
        for k in range(3):
            fig.part(f'BoneSpike.{nm}.{k}', cone(0.025 * s, 0.002, 0.16 * s, segs=6), 'oldbone', f'Shoulder.{nm}', sh + V((0.06 + 0.04 * k) * side, 0.02 * (k - 1), 0.13 * s), rot=(0, -20 * side - 10 * k * side, 0))
    # a great bone mace with a poison-green head
    h = J['Hand.R'] + V(0, 0, -0.06 * s)
    fig.add_pivot('Mace', h, 'Hand.R')
    fig.part('MaceHaft', limb(1.1 * s, 0.03 * s, 0.035 * s), 'oldbone', 'Mace', h + V(0, 0, 0.75 * s))
    fig.part('MaceHead', sphere(0.13 * s, (1, 1, 1.1), segs=12), 'blackiron', 'Mace', h + V(0, 0, 0.78 * s), subsurf=1)
    for k in range(8):
        a = math.radians(k * 45)
        fig.part(f'MaceSpike.{k}', cone(0.03 * s, 0.002, 0.12 * s, segs=5), 'blackiron', 'Mace', h + V(math.cos(a) * 0.14 * s, math.sin(a) * 0.14 * s, 0.78 * s), rot=(0, 90, k * 45))
    fig.part('MaceGlow', sphere(0.06 * s), 'poison', 'Mace', h + V(0, -0.12 * s, 0.78 * s))
    claws(fig, 'L', s, length=0.10)
    stance = {'Hips': (0, 0, -10), 'Spine': (6, 0, 8), 'Neck': (-10, 0, 0),
              'Shoulder.L': (-30, -10, 25), 'Elbow.L': (-50, 0, -10),
              'Shoulder.R': (-20, 0, -15), 'Elbow.R': (-60, 0, 10), 'Hand.R': (45, 0, 0),
              'Thigh.L': (-14, -6, 0), 'Knee.L': (16, 0, 0), 'Thigh.R': (10, 6, 0), 'Knee.R': (12, 0, 0)}
    an = G.Animator(fig)
    an.add('idle', *humanoid_idle(stance, breath=1.5, bob=0.01, hips=-0.03 * s))
    atk = [stance,
           merge(stance, Spine=(-6, 0, 20), Shoulder_R=(-120, 0, -15), Elbow_R=(-50, 0, 0), Hand_R=(0, 0, 0)),
           merge(stance, Spine=(-14, 0, 26), Shoulder_R=(-170, 0, -10), Elbow_R=(-50, 0, 0), Hand_R=(-20, 0, 0), Neck=(-20, 0, 0)),
           merge(stance, Spine=(-16, 0, 28), Shoulder_R=(-180, 0, -10), Elbow_R=(-60, 0, 0), Hand_R=(-30, 0, 0), Neck=(-22, 0, 0)),
           merge(stance, Spine=(14, 0, 8), Shoulder_R=(-110, 0, -10), Elbow_R=(-10, 0, 0), Hand_R=(-10, 0, 0)),
           merge(stance, Spine=(32, 0, -8), Shoulder_R=(-55, 0, -5), Elbow_R=(-5, 0, 0), Hand_R=(-20, 0, 0), Thigh_L=(-30, -6, 0), Knee_L=(34, 0, 0), Neck=(-24, 0, 0)),
           merge(stance, Spine=(34, 0, -10), Shoulder_R=(-40, 0, -5), Elbow_R=(-5, 0, 0), Hand_R=(-30, 0, 0), Thigh_L=(-32, -6, 0), Knee_L=(34, 0, 0), Neck=(-26, 0, 0)),
           merge(stance, Spine=(24, 0, -2), Shoulder_R=(-35, 0, -10), Elbow_R=(-30, 0, 0)),
           merge(stance, Spine=(12, 0, 4), Shoulder_R=(-25, 0, -15), Elbow_R=(-50, 0, 10)),
           stance]
    drop = [-0.04, -0.03, -0.02, -0.02, -0.06, -0.12, -0.13, -0.10, -0.06, -0.04]
    fwd = [0, 0.02, 0.04, 0.04, -0.04, -0.12, -0.13, -0.09, -0.04, 0]
    an.add('attack', atk, [{'Hips': (0, f * s, d * s)} for f, d in zip(fwd, drop)])
    G.humanoid_hit_death(an, stance, s)
    return fig, an


# ---------------------------------------------------------------- the brute

def brute(s=1.25, skin='blight', club=True, mask=True, eye='poison', sores=True):
    """The Blighted Brute by default; other sizes, skins and options make its kin (the Rotmother, the Corpse Hulk)."""
    fig = G.Figure(human(s, width=1.25, arm=1.1), HUMAN_PARENT)
    flesh_humanoid(fig, s, skin, limb_r=1.45, chest=1.3, belly=1.7, head=1.15, neck=1.4, hand=1.5)
    J = fig.J
    nk = J['Neck']
    # festering sores, a tiny head sunk between the shoulders, a spiked club
    if sores:
        for k, (x, y, z, r) in enumerate([(0.12, -0.27, 1.25, 0.05), (-0.15, -0.24, 1.10, 0.04), (0.05, -0.30, 1.05, 0.035), (0.22, -0.12, 1.42, 0.04), (-0.05, -0.2, 1.48, 0.03)]):
            fig.part(f'Sore.{k}', sphere(r * s, (1, 0.5, 1)), 'sore', 'Spine', V(x * s, y * s, z * s), subsurf=1)
    if mask:
        fig.part('Mask', half_sphere(0.12 * s, (1.0, 1.1, 1.05)), 'rust', 'Neck', nk + V(0, -0.02, 0.20 * s), rot=(-20, 0, 0), subsurf=1)
        fig.part('MaskBand', torus(0.12 * s, 0.012 * s, (1, 1.1, 1), segs=16), 'blackiron', 'Neck', nk + V(0, -0.02, 0.20 * s), rot=(-20, 0, 0))
    glowing_eyes(fig, s, eye, y=-0.12, z=0.17, apart=0.035, r=0.013)
    fig.part('ShoulderStrap', box((0.08 * s, 0.50 * s, 0.70 * s)), 'strap', 'Spine', V(0, 0, 1.33 * s), rot=(0, -38, 0), subsurf=1)
    fig.part('Jaw', box((0.12 * s, 0.07 * s, 0.05 * s)), skin, 'Neck', nk + V(0, -0.08 * s, 0.07 * s), subsurf=1)
    for k in range(3):
        fig.part(f'Tusk.{k}', cone(0.01 * s, 0.001, 0.04 * s, segs=5), 'bone', 'Neck', nk + V((k - 1) * 0.04 * s, -0.12 * s, 0.10 * s))
    fig.part('Loin', cone(0.30 * s, 0.24 * s, 0.24 * s, segs=16), 'rag', 'Hips', V(0, 0, 0.90 * s), subsurf=1, shaggy=0.05)
    fig.part('Belt', torus(0.27 * s, 0.025 * s, (1, 0.9, 1), segs=18), 'strap', 'Hips', V(0, 0, 1.03 * s))
    fig.part('Chain', torus(0.30 * s, 0.015 * s, (1, 0.8, 1), segs=18, arc=200), 'rust', 'Spine', V(0, 0, 1.32 * s), rot=(0, 30, 0))
    if club:
        h = J['Hand.R'] + V(0, 0, -0.07 * s)
        fig.add_pivot('Club', h, 'Hand.R')
        fig.part('ClubBody', limb(1.0 * s, 0.09 * s, 0.035 * s), 'wood', 'Club', h + V(0, 0, 0.78 * s))
        for k in range(7):
            a = math.radians(k * 51)
            z = 0.45 + 0.05 * k
            fig.part(f'Nail.{k}', cone(0.015 * s, 0.001, 0.08 * s, segs=5), 'rust', 'Club', h + V(math.cos(a) * 0.075 * s, math.sin(a) * 0.075 * s, z * s), rot=(0, 90, k * 51))
    else:
        claws(fig, 'R', s, length=0.12)
        claws(fig, 'L', s, length=0.12)
    stance = {'Hips': (0, 0, -8), 'Spine': (26, 0, 6), 'Neck': (-30, 0, 0),
              'Shoulder.L': (-15, -10, 15), 'Elbow.L': (-30, 0, -5),
              'Shoulder.R': (-20, 0, -15), 'Elbow.R': (-45, 0, 10), 'Hand.R': (35, 0, 0),
              'Thigh.L': (-14, -10, 0), 'Knee.L': (18, 0, 0), 'Thigh.R': (10, 10, 0), 'Knee.R': (14, 0, 0)}
    an = G.Animator(fig)
    an.add('idle', *humanoid_idle(stance, breath=3, bob=0.02, hips=-0.04 * s))
    atk = [stance,
           merge(stance, Spine=(0, 0, 15), Shoulder_R=(-110, 0, -10), Elbow_R=(-60, 0, 0)),
           merge(stance, Spine=(-12, 0, 20), Shoulder_R=(-165, 0, -5), Elbow_R=(-60, 0, 0), Hand_R=(0, 0, 0), Shoulder_L=(-60, -10, 10)),
           merge(stance, Spine=(-14, 0, 22), Shoulder_R=(-175, 0, -5), Elbow_R=(-70, 0, 0), Hand_R=(-10, 0, 0), Shoulder_L=(-70, -10, 10)),
           merge(stance, Spine=(20, 0, 6), Shoulder_R=(-110, 0, -8), Elbow_R=(-15, 0, 0)),
           merge(stance, Spine=(38, 0, -6), Shoulder_R=(-50, 0, -8), Elbow_R=(-5, 0, 0), Hand_R=(-20, 0, 0), Thigh_L=(-26, -10, 0), Knee_L=(30, 0, 0)),
           merge(stance, Spine=(40, 0, -8), Shoulder_R=(-35, 0, -8), Elbow_R=(-5, 0, 0), Hand_R=(-30, 0, 0), Thigh_L=(-26, -10, 0), Knee_L=(30, 0, 0)),
           merge(stance, Spine=(30, 0, -2), Shoulder_R=(-30, 0, -10), Elbow_R=(-25, 0, 0)),
           merge(stance, Spine=(22, 0, 4), Shoulder_R=(-22, 0, -15), Elbow_R=(-40, 0, 10)),
           stance]
    drop = [-0.04, -0.03, -0.02, -0.02, -0.06, -0.12, -0.13, -0.10, -0.06, -0.04]
    an.add('attack', atk, [{'Hips': (0, 0, d * s)} for d in drop])
    G.humanoid_hit_death(an, stance, s)
    return fig, an


# ---------------------------------------------------------------- the Gravewarden

def gravewarden():
    s = 1.3
    fig = G.Figure(human(s, width=1.1), HUMAN_PARENT)
    skeleton(fig, s, 'oldbone', eye_mat='frost', ribs=4)
    J = fig.J
    nk = J['Neck']
    skull = nk + V(0, -0.02, 0.16 * s)
    # black iron plate over the bones, frost in the helm, a great sword
    fig.part('Helm', sphere(0.13 * s, (1.0, 1.08, 1.2)), 'blackiron', 'Neck', skull + V(0, 0, 0.01 * s), subsurf=1)
    for side in (1, -1):
        fig.part(f'Slit.{side}', box((0.04 * s, 0.02, 0.013 * s)), 'frost', 'Neck', skull + V(0.04 * side * s, -0.135 * s, 0.0))
        fig.part(f'HelmWing.{side}', slab([(0, 0, 0), (0, 0.10, 0.05), (0, 0.22, 0.20), (0, 0.06, 0.08)], 0.015), 'blackiron', 'Neck', skull + V(0.12 * side * s, 0.0, 0.05 * s), rot=(0, 0, 0), scale=(s, s, s))
    fig.part('Cuirass', sphere(0.30 * s, (1.08, 0.82, 1.05), segs=20, rings=12), 'blackiron', 'Spine', V(0, -0.01, 1.34 * s), subsurf=1)
    fig.part('Rune', box((0.06 * s, 0.02, 0.12 * s)), 'frost', 'Spine', V(0, -0.255 * s, 1.36 * s), subsurf=1)
    fig.part('Faulds', cone(0.30 * s, 0.26 * s, 0.22 * s, segs=20), 'blackiron', 'Hips', V(0, 0, 0.98 * s), subsurf=1)
    fig.part('Cape', box((0.6 * s, 0.04, 1.25 * s), taper=(0.7, 1)), 'rag', 'Spine', V(0, 0.25 * s, 1.0 * s), rot=(10, 0, 0), subsurf=2, shaggy=0.04)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh = J[f'Shoulder.{nm}']
        el, hd = J[f'Elbow.{nm}'], J[f'Hand.{nm}']
        for k, (r, dz) in enumerate(((0.17 * s, 0.08 * s), (0.15 * s, 0.0))):
            fig.part(f'Pauldron.{nm}.{k}', half_sphere(r, (1.15, 1.05, 0.75)), 'blackiron', f'Shoulder.{nm}', sh + V(0.04 * side, 0, dz), rot=(0, -28 * side, 0), subsurf=1)
        ang = math.degrees(math.atan2((hd - el).x, -(hd - el).z))
        fig.part(f'Vambrace.{nm}', limb(0.24 * s, 0.07 * s, 0.06 * s), 'blackiron', f'Elbow.{nm}', el + V(0, 0, -0.03 * s), rot=(0, -ang, 0))
        kn = J[f'Knee.{nm}']
        fig.part(f'Greave.{nm}', limb(0.36 * s, 0.075 * s, 0.065 * s), 'blackiron', f'Knee.{nm}', kn + V(0, 0, -0.04 * s))
        fig.part(f'Kneecop.{nm}', sphere(0.06 * s, (1, 0.7, 1)), 'blackiron', f'Knee.{nm}', kn + V(0, -0.05 * s, 0), subsurf=1)
        th = J[f'Thigh.{nm}']
        fig.part(f'Cuisse.{nm}', limb(0.40 * s, 0.09 * s, 0.075 * s), 'blackiron', f'Thigh.{nm}', th + V(0, -0.01, -0.04 * s))
    fig.part('Tabard', box((0.22 * s, 0.025, 0.55 * s), taper=(1.2, 1)), 'rag', 'Hips', V(0, -0.27 * s, 0.80 * s), rot=(-6, 0, 0), subsurf=1, shaggy=0.02)
    h = J['Hand.R'] + V(0, 0, -0.06 * s)
    fig.add_pivot('Sword', h, 'Hand.R')
    fig.part('Hilt', limb(0.25 * s, 0.02 * s, 0.02 * s), 'leather', 'Sword', h + V(0, 0, 0.10 * s))
    fig.part('Guard', box((0.28 * s, 0.04, 0.035 * s)), 'blackiron', 'Sword', h + V(0, 0, 0.11 * s), smooth=False)
    fig.part('Blade', slab([(0, -0.045, 0), (0, -0.04, 1.0), (0, 0, 1.15), (0, 0.04, 1.0), (0, 0.045, 0)], 0.018), 'steel', 'Sword', h + V(0, 0, 0.12 * s), smooth=False, scale=(s, s, s))
    fig.part('Frost', slab([(0, -0.01, 0.1), (0, -0.01, 0.95), (0, 0.01, 0.95), (0, 0.01, 0.1)], 0.022), 'frost', 'Sword', h + V(0, 0, 0.12 * s), smooth=False, scale=(s, s, s))
    stance = {'Hips': (0, 0, -15), 'Spine': (6, 0, 12), 'Neck': (-6, 0, -4),
              'Shoulder.L': (-35, -8, 25), 'Elbow.L': (-50, 0, -10),
              'Shoulder.R': (-20, 0, -15), 'Elbow.R': (-55, 0, 10), 'Hand.R': (50, 0, 0),
              'Thigh.L': (-18, -6, 0), 'Knee.L': (20, 0, 0), 'Thigh.R': (12, 6, 0), 'Knee.R': (14, 0, 0)}
    an = G.Animator(fig)
    an.add('idle', *humanoid_idle(stance, breath=1.5, bob=0.008, hips=-0.03 * s))
    atk = [stance,
           merge(stance, Spine=(0, 0, 40), Shoulder_R=(-100, 0, -50), Elbow_R=(-50, 0, 0), Hand_R=(20, 0, 0)),
           merge(stance, Spine=(-6, 0, 50), Shoulder_R=(-140, 0, -55), Elbow_R=(-40, 0, 0), Hand_R=(10, 0, 0), Neck=(-10, 0, -20)),
           merge(stance, Spine=(-8, 0, 52), Shoulder_R=(-150, 0, -55), Elbow_R=(-40, 0, 0), Hand_R=(0, 0, 0), Neck=(-10, 0, -22)),
           merge(stance, Spine=(14, 0, 10), Shoulder_R=(-100, 0, 0), Elbow_R=(-10, 0, 0), Hand_R=(-10, 0, 0)),
           merge(stance, Spine=(26, 0, -30), Shoulder_R=(-70, 0, 45), Elbow_R=(-5, 0, 0), Hand_R=(-25, 0, 0), Thigh_L=(-32, -6, 0), Knee_L=(34, 0, 0)),
           merge(stance, Spine=(28, 0, -38), Shoulder_R=(-55, 0, 55), Elbow_R=(-5, 0, 0), Hand_R=(-30, 0, 0), Thigh_L=(-32, -6, 0), Knee_L=(34, 0, 0)),
           merge(stance, Spine=(20, 0, -24), Shoulder_R=(-40, 0, 35), Elbow_R=(-25, 0, 0)),
           merge(stance, Spine=(12, 0, -4), Shoulder_R=(-25, 0, 0), Elbow_R=(-45, 0, 10)),
           stance]
    fwd = [0, 0.02, 0.03, 0.03, -0.04, -0.10, -0.11, -0.08, -0.03, 0]
    an.add('attack', atk, [{'Hips': (0, f * s, -0.03 * s)} for f in fwd])
    G.humanoid_hit_death(an, stance, s)
    return fig, an


# ---------------------------------------------------------------- the plague rat

RAT = {
    'Hips': (0, 0.22, 0.36), 'Spine': (0, 0.02, 0.38), 'Neck': (0, -0.24, 0.38),
    'Tail.0': (0, 0.42, 0.30), 'Tail.1': (0, 0.64, 0.20), 'Tail.2': (0, 0.86, 0.12),
    'FrontLeg.L': (0.11, -0.14, 0.30), 'FrontPaw.L': (0.12, -0.18, 0.14),
    'FrontLeg.R': (-0.11, -0.14, 0.30), 'FrontPaw.R': (-0.12, -0.18, 0.14),
    'BackLeg.L': (0.13, 0.24, 0.30), 'BackPaw.L': (0.14, 0.30, 0.13),
    'BackLeg.R': (-0.13, 0.24, 0.30), 'BackPaw.R': (-0.14, 0.30, 0.13),
}
RAT_PARENT = {'Hips': 'Facing', 'Spine': 'Hips', 'Neck': 'Spine', 'Tail.0': 'Hips', 'Tail.1': 'Tail.0', 'Tail.2': 'Tail.1',
              'FrontLeg.L': 'Spine', 'FrontPaw.L': 'FrontLeg.L', 'FrontLeg.R': 'Spine', 'FrontPaw.R': 'FrontLeg.R',
              'BackLeg.L': 'Hips', 'BackPaw.L': 'BackLeg.L', 'BackLeg.R': 'Hips', 'BackPaw.R': 'BackLeg.R'}


def plague_rat():
    fig = G.Figure(RAT, RAT_PARENT)
    fig.facing.scale = (1.3, 1.3, 1.3)   # a big rat: the whole figure hangs on Facing
    J = fig.J
    b = [(V(0, 0.20, 0.36), 0.17, (1.0, 1.25, 0.95)), (V(0, 0.0, 0.38), 0.15, (1.0, 1.2, 0.95)),
         (V(0, -0.18, 0.38), 0.11, (1.0, 1.1, 1.0))]
    b += G.capsule(V(0, -0.20, 0.40), V(0, -0.40, 0.34), 0.085, taper=0.45)     # head and snout
    for nm in ('L', 'R'):
        b += G.capsule(J[f'FrontLeg.{nm}'], J[f'FrontPaw.{nm}'], 0.05, taper=0.6)
        b += G.capsule(J[f'BackLeg.{nm}'] + V(0, -0.04, 0.02), J[f'BackPaw.{nm}'], 0.08, taper=0.5)
    seg = {'Hips': (V(0, 0.40, 0.34), V(0, 0.10, 0.37)), 'Spine': (V(0, 0.10, 0.37), V(0, -0.12, 0.38)), 'Neck': (V(0, -0.12, 0.38), V(0, -0.45, 0.33))}
    for nm in ('L', 'R'):
        seg[f'FrontLeg.{nm}'] = (J[f'FrontLeg.{nm}'], J[f'FrontPaw.{nm}'])
        seg[f'FrontPaw.{nm}'] = (J[f'FrontPaw.{nm}'], J[f'FrontPaw.{nm}'] + V(0, -0.06, -0.10))
        seg[f'BackLeg.{nm}'] = (J[f'BackLeg.{nm}'], J[f'BackPaw.{nm}'])
        seg[f'BackPaw.{nm}'] = (J[f'BackPaw.{nm}'], J[f'BackPaw.{nm}'] + V(0, -0.08, -0.10))
    body = fig.flesh(b, seg, 'ratfur')
    G.shag(body, 0.025, 0.02)
    # tail, ears, eyes, teeth, claws, a few sores
    for k in range(3):
        a, c = J[f'Tail.{k}'], (J[f'Tail.{k + 1}'] if k < 2 else J['Tail.2'] + V(0, 0.22, -0.06))
        fig.bone(f'TailSeg.{k}', a, c, 0.022 - 0.006 * k, 'ratskin', f'Tail.{k}', knob=1.1)
    for side in (1, -1):
        fig.part(f'Ear.{side}', sphere(0.05, (1, 0.35, 1.1)), 'ratskin', 'Neck', V(0.07 * side, -0.24, 0.48), rot=(0, 0, 20 * side), subsurf=1)
        fig.part(f'Eye.{side}', sphere(0.014), 'ember', 'Neck', V(0.05 * side, -0.33, 0.43))
        fig.part(f'Fang.{side}', cone(0.008, 0.001, 0.04, segs=5), 'bone', 'Neck', V(0.012 * side, -0.47, 0.31), rot=(180, 0, 0))
    fig.part('Nose', sphere(0.02), 'ratskin', 'Neck', V(0, -0.49, 0.335))
    for k, (x, y, z) in enumerate([(0.10, 0.15, 0.50), (-0.08, 0.30, 0.47), (0.12, -0.02, 0.45)]):
        fig.part(f'Sore.{k}', sphere(0.025, (1, 1, 0.5)), 'sore', 'Hips' if y > 0.1 else 'Spine', V(x, y, z))
    an = G.Animator(fig)
    idle, moves = [], []
    for i in range(8):
        s = math.sin(i / 8 * 2 * math.pi)
        c = math.cos(i / 8 * 2 * math.pi)
        idle.append({'Neck': (-4 + 6 * s, 0, 8 * c), 'Spine': (2 * s, 0, 0), 'Tail.0': (5 * s, 0, 15 * c), 'Tail.1': (0, 0, 20 * c), 'Tail.2': (0, 0, 25 * c)})
        moves.append({'Hips': (0, 0, 0.006 * s)})
    an.add('idle', idle, moves)
    atk = [
        {'Neck': (0, 0, 0)},
        {'Neck': (-25, 0, 0), 'Spine': (-12, 0, 0), 'FrontLeg.L': (20, 0, 0), 'FrontLeg.R': (20, 0, 0), 'Tail.0': (-15, 0, 0)},
        {'Neck': (-35, 0, 0), 'Spine': (-18, 0, 0), 'FrontLeg.L': (30, 0, 0), 'FrontLeg.R': (30, 0, 0), 'BackLeg.L': (10, 0, 0), 'BackLeg.R': (10, 0, 0), 'Tail.0': (-25, 0, 0)},
        {'Neck': (15, 0, 0), 'Spine': (6, 0, 0), 'FrontLeg.L': (-45, 0, 0), 'FrontLeg.R': (-45, 0, 0), 'BackLeg.L': (35, 0, 0), 'BackLeg.R': (35, 0, 0), 'Tail.0': (10, 0, 0)},
        {'Neck': (25, 0, 0), 'Spine': (8, 0, 0), 'FrontLeg.L': (-40, 0, 0), 'FrontLeg.R': (-40, 0, 0), 'BackLeg.L': (30, 0, 0), 'BackLeg.R': (30, 0, 0), 'Tail.0': (15, 0, 0)},
        {'Neck': (12, 0, 10), 'Spine': (4, 0, 0), 'FrontLeg.L': (-15, 0, 0), 'FrontLeg.R': (-15, 0, 0), 'BackLeg.L': (12, 0, 0), 'BackLeg.R': (12, 0, 0)},
        {'Neck': (0, 0, 0)},
    ]
    fwd = [0, 0.04, 0.06, -0.10, -0.14, -0.06, 0]
    up = [0, -0.02, -0.03, 0.04, 0.03, 0.0, 0]
    an.add('attack', atk, [{'Hips': (0, f, u)} for f, u in zip(fwd, up)])
    # hit: a squeal and a flinch back; death: a twitch, then over onto its side, legs curled
    an.add('hit', [{'Neck': (-20, 0, 15), 'Spine': (-8, 0, 0), 'Tail.0': (20, 0, 0)}, {'Neck': (-28, 0, 20), 'Spine': (-10, 0, 0), 'Tail.0': (30, 0, 10)},
                   {'Neck': (-12, 0, 8), 'Tail.0': (10, 0, 0)}, {}], [{'Hips': (0, b, 0)} for b in (0.03, 0.05, 0.02, 0)])
    curl = {'FrontLeg.L': (-50, 0, 0), 'FrontLeg.R': (-40, 0, 0), 'BackLeg.L': (50, 0, 0), 'BackLeg.R': (40, 0, 0), 'FrontPaw.L': (60, 0, 0), 'BackPaw.L': (-60, 0, 0)}
    death = [{}, {'Neck': (-30, 0, 20), 'Tail.0': (30, 0, 0)}, {'Neck': (-20, 0, -15), 'Spine': (0, 15, 0)},
             merge(curl, Hips=(0, 35, 0), Neck=(-10, 0, 0)), merge(curl, Hips=(0, 65, 0), Neck=(10, 0, 0), Tail_0=(0, 0, 30)),
             merge(curl, Hips=(0, 85, 0), Neck=(20, 0, 0), Tail_0=(0, 0, 40)), merge(curl, Hips=(0, 92, 0), Neck=(22, 0, 0), Tail_0=(0, 0, 45), Tail_1=(0, 0, 20)),
             merge(curl, Hips=(0, 90, 0), Neck=(20, 0, 0), Tail_0=(0, 0, 45), Tail_1=(0, 0, 25))]
    drop = [0, 0, -0.02, -0.08, -0.15, -0.20, -0.22, -0.22]
    an.add('death', death, [{'Hips': (0, 0, d)} for d in drop])
    return fig, an


MONSTERS = {
    'fallen_ghoul': (ghoul(1.0, 'ghoul'), 96, 0.8),
    'fallen_runt': (ghoul(0.72, 'runt', weapon='knife', ears=True), 96, 0.8),
    'plague_rat': (plague_rat, 96, 0.72),
    'bone_archer': (bone_archer, 96, 0.8),
    'skeleton_guard': (skeleton_guard, 96, 0.8),
    'blighted_brute': (brute, 128, 0.82),
    'the_bonelord': (bonelord, 144, 0.82),
    'gravewarden': (gravewarden, 144, 0.82),
}

if __name__ == '__main__':
    for mid in opt('only', list(MONSTERS)):
        build, cell, anchor = MONSTERS[mid]
        run(mid, build, cell, anchor)
