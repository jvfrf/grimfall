"""
The Reaver, in three armour tiers that follow the worn body armour, like D2:
  light  = Leather Armor: bare chest, fur mantle, horned half-helm
  medium = Chain Mail:    a mail hauberk and coif, nasal helm, leather pauldrons
  heavy  = Plate Mail:    steel cuirass and pauldrons, gauntlets, greaves, horned great helm, a cape

blender --background --python art/blender/reaver.py -- [--preview] [--tier light,medium,heavy] [--facings ur,dl,front] [--camp]
        [--weapon axe,sword,dagger,great_axe,maul|none] [--offhand buckler,kite,tower]
--camp renders the camp version (front idle at the camp's scale) to art/renders/reaver_<tier>_camp/.
Renders to art/renders/reaver_<tier>/ (the axe) or reaver_<tier>_<weapon>/, and saves the matching .blend.
Great axes and mauls are held in both hands and swung overhead; the rest use the one-handed chop.

--offhand renders layers that the game draws over the body: reaver_<tier>_off_<kind>, a shield on the left
forearm (buckler, kite, tower) or a second weapon in the left fist (axe, sword, dagger: dual wielding) on its own, with the body as a holdout (it cuts the layer out wherever the body is in front).
Every frame matches the one-handed body frame for frame, so one layer fits the axe, sword and dagger.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Vector, box, cone, half_sphere, limb, merge, sphere, torus, slab  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args


def opt(name, default):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1].split(',')
    return default


TIERS = opt('tier', ['light', 'medium', 'heavy'])
WEAPONS = opt('weapon', ['axe'])
OFFHANDS = opt('offhand', [])
TWO_HANDED = ('great_axe', 'maul')
FACINGS = opt('facings', ['ur', 'dl', 'front'])
CELL = 96

# joint positions at rest (the figure faces -Y; arms held a little away from the body)
J = {
    'Hips': (0, 0, 1.0), 'Spine': (0, 0, 1.12), 'Neck': (0, -0.01, 1.60),
    'Shoulder.L': (0.24, 0, 1.50), 'Elbow.L': (0.40, 0.01, 1.24), 'Hand.L': (0.50, -0.02, 1.02),
    'Shoulder.R': (-0.24, 0, 1.50), 'Elbow.R': (-0.40, 0.01, 1.24), 'Hand.R': (-0.50, -0.02, 1.02),
    'Thigh.L': (0.11, 0, 0.95), 'Knee.L': (0.13, -0.01, 0.52),
    'Thigh.R': (-0.11, 0, 0.95), 'Knee.R': (-0.13, -0.01, 0.52),
}
PARENT = {'Hips': 'Facing', 'Spine': 'Hips', 'Neck': 'Spine', 'Shoulder.L': 'Spine', 'Elbow.L': 'Shoulder.L', 'Hand.L': 'Elbow.L',
          'Shoulder.R': 'Spine', 'Elbow.R': 'Shoulder.R', 'Hand.R': 'Elbow.R', 'Thigh.L': 'Hips', 'Knee.L': 'Thigh.L',
          'Thigh.R': 'Hips', 'Knee.R': 'Thigh.R'}
V = lambda *a: Vector(a)  # noqa: E731


def body(fig, bulk=1.0):
    """The Reaver's muscular body: barrel chest, broad shoulders, heavy limbs."""
    b = [
        (V(0, 0.0, 1.40), 0.20 * bulk, (1.25, 0.75, 1.0)),
        (V(0.10, -0.06, 1.43), 0.12, (1.0, 0.7, 0.8)), (V(-0.10, -0.06, 1.43), 0.12, (1.0, 0.7, 0.8)),
        (V(0, 0.02, 1.22), 0.19, (1.0, 0.8, 1.0)), (V(0, 0.0, 1.05), 0.18, (1.05, 0.8, 0.8)),
        (V(0.16, 0.02, 1.48), 0.11, (1, 1, 1)), (V(-0.16, 0.02, 1.48), 0.11, (1, 1, 1)),
        (V(0, -0.02, 1.76), 0.10, (0.95, 1.05, 1.15)), (V(0, -0.08, 1.71), 0.06, (1.1, 0.8, 0.8)),
    ]
    b += G.capsule((0, -0.01, 1.55), (0, -0.02, 1.68), 0.075)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el, hd = fig.J[f'Shoulder.{nm}'], fig.J[f'Elbow.{nm}'], fig.J[f'Hand.{nm}']
        b.append((sh + V(0.02 * side, 0, 0), 0.11, (1, 1, 1)))
        b += G.capsule(sh, el, 0.085, taper=0.8)
        b.append((sh.lerp(el, 0.45) + V(0, -0.03, 0), 0.07, (1, 1, 1)))
        b += G.capsule(el, hd, 0.07, taper=0.75)
        b.append((hd + V(0.01 * side, 0, -0.04), 0.06, (0.9, 1.0, 1.1)))
        th, kn = fig.J[f'Thigh.{nm}'], fig.J[f'Knee.{nm}']
        ank = kn + V(0, 0, -0.42)
        b += G.capsule(th, kn, 0.12, taper=0.72)
        b += G.capsule(kn, ank, 0.085, taper=0.7)
        b.append((kn + V(0, 0.02, -0.12), 0.075, (1, 1, 1)))
        b += G.capsule(ank, ank + V(0, -0.14, -0.04), 0.055)
    seg = {'Hips': ((0, 0, 0.86), (0, 0, 1.12)), 'Spine': ((0, 0, 1.12), (0, 0, 1.56)), 'Neck': ((0, 0, 1.56), (0, -0.02, 1.92))}
    for nm in ('L', 'R'):
        seg[f'Shoulder.{nm}'] = (J[f'Shoulder.{nm}'], J[f'Elbow.{nm}'])
        seg[f'Elbow.{nm}'] = (J[f'Elbow.{nm}'], J[f'Hand.{nm}'])
        seg[f'Hand.{nm}'] = (J[f'Hand.{nm}'], tuple(Vector(J[f'Hand.{nm}']) + V(0, 0, -0.12)))
        seg[f'Thigh.{nm}'] = (J[f'Thigh.{nm}'], J[f'Knee.{nm}'])
        seg[f'Knee.{nm}'] = (J[f'Knee.{nm}'], tuple(Vector(J[f'Knee.{nm}']) + V(0, -0.12, -0.52)))
    fig.flesh(b, seg, 'skin')


def forearm_angle(nm):
    el, hd = Vector(J[f'Elbow.{nm}']), Vector(J[f'Hand.{nm}'])
    return math.degrees(math.atan2((hd - el).x, -(hd - el).z))


# One-handed weapons are held across the fist: turned this far about the hand's x axis, so the haft stands out
# from the fist at about a right angle to the forearm and the edge leads in the chop. With no turn (before
# 2026-12-13) the haft lay along the forearm and the axe struck with its back spike.
MAIN_GRIP = (75.0, 0.0, 0.0)
IDLE_GRIP = (30.0, 0.0, 0.0)   # standing: the weapon more upright, so it reads in the front view and at the camp


def grip_point(nm):
    return Vector(J[f'Hand.{nm}']) + V(-0.01 if nm == 'R' else 0.01, 0, -0.04)


def mace(fig, nm='R', pivot='Mace', pre=''):
    """A flanged mace in the fist (mace, morning star or flail): the Templar's, on the Reaver's grip."""
    h = grip_point(nm)
    fig.add_pivot(pivot, h, f'Hand.{nm}')
    if nm == 'R':
        fig.grip[pivot] = MAIN_GRIP
    fig.part(pre + 'MaceHaft', limb(0.57, 0.021, 0.025), 'wood', pivot, h + V(0, 0, 0.48))
    fig.part(pre + 'MaceGrip', limb(0.15, 0.027, 0.027), 'leather', pivot, h + V(0, 0, 0.08))
    fig.part(pre + 'MaceHead', sphere(0.065, (1, 1, 1.15)), 'iron', pivot, h + V(0, 0, 0.51))
    for k in range(6):
        a = math.radians(60 * k)
        fig.part(f'{pre}MaceFlange.{k}', box((0.013, 0.065, 0.14)), 'iron', pivot, h + V(0.06 * math.cos(a), 0.06 * math.sin(a), 0.51),
                 rot=(0, 0, 60 * k + 90), smooth=False, bevel=0.003)


def axe(fig, nm='R', pivot='Axe', pre=''):
    """A bearded axe in the fist; the blade faces forward (-Y). Held near the butt: the haft ends just below the fist."""
    h = grip_point(nm)
    fig.add_pivot(pivot, h, f'Hand.{nm}')
    if nm == 'R':
        fig.grip[pivot] = MAIN_GRIP
    fig.part(pre + 'Haft', limb(0.72, 0.021, 0.025), 'wood', pivot, h + V(0, 0, 0.62))
    fig.part(pre + 'Grip', limb(0.16, 0.027, 0.027), 'leather', pivot, h + V(0, 0, 0.08))
    pts = [(0, 0, 0.10), (0, -0.10, 0.13), (0, -0.25, 0.21), (0, -0.28, 0.02), (0, -0.23, -0.17), (0, -0.12, -0.12), (0, -0.05, -0.05), (0, 0, -0.06)]
    fig.part(pre + 'AxeHead', slab(pts, 0.03), 'iron', pivot, h + V(0, -0.01, 0.52), smooth=False, bevel=0.004)
    fig.part(pre + 'AxeSpike', cone(0.03, 0.002, 0.10, segs=6), 'rust', pivot, h + V(0, 0.07, 0.54), rot=(-90, 0, 0))
    fig.part(pre + 'Pommel', sphere(0.03), 'iron', pivot, h + V(0, 0, -0.12))


def sword(fig, nm='R', pivot='Axe', pre='', length=0.80, width=0.034):
    """A straight blade with a crossguard; daggers are the same, short."""
    h = grip_point(nm)
    fig.add_pivot(pivot, h, f'Hand.{nm}')
    if nm == 'R':
        fig.grip[pivot] = MAIN_GRIP
    fig.part(pre + 'Blade', slab([(0, width, 0), (0, width * 0.9, length * 0.85), (0, 0, length), (0, -width * 0.9, length * 0.85), (0, -width, 0)], 0.014),
             'steel', pivot, h + V(0, 0, 0.12), smooth=False, bevel=0.003)
    fig.part(pre + 'Fuller', box((0.016, 0.012, length * 0.7)), 'iron', pivot, h + V(0, 0, 0.12 + length * 0.4), smooth=False)
    fig.part(pre + 'Guard', box((0.04, 0.10 + length * 0.12, 0.035)), 'blackiron', pivot, h + V(0, 0, 0.105), smooth=False, bevel=0.006)
    fig.part(pre + 'Grip', limb(0.15, 0.024, 0.026), 'leather', pivot, h + V(0, 0, 0.08))
    fig.part(pre + 'Pommel', sphere(0.032), 'gold', pivot, h + V(0, 0, -0.085))


def dagger(fig, nm='R', pivot='Axe', pre=''):
    sword(fig, nm, pivot, pre, length=0.32, width=0.03)


SWING_PLANE = 30.0   # degrees from the Axe pivot's x axis to the plane the two-handed overhead swing travels in


def great_axe(fig):
    """A long haft with a crescent blade each side, held low in the right fist (the left hand holds it higher)."""
    h = grip_point('R')
    fig.add_pivot('Axe', h, 'Hand.R')
    fig.part('Haft', limb(1.16, 0.024, 0.028), 'wood', 'Axe', h + V(0, 0, 1.0))
    for k in range(4):
        fig.part(f'Wrap.{k}', limb(0.05, 0.031, 0.031), 'leather', 'Axe', h + V(0, 0, 0.06 + 0.35 * k / 3))
    for side in (1, -1):
        pts = [(0, 0, 0.13), (0, 0.14 * side, 0.20), (0, 0.30 * side, 0.26), (0, 0.33 * side, 0.0), (0, 0.30 * side, -0.24), (0, 0.14 * side, -0.16), (0, 0, -0.10)]
        # the bits stand in the swing's plane (measured: the head travels about 30 degrees off the pivot's x axis),
        # so the overhead chop lands edge first, not flat
        fig.part(f'Bit.{side}', slab(pts, 0.032), 'iron', 'Axe', h + V(0, 0, 0.82), rot=(0, 0, SWING_PLANE - 90), smooth=False, bevel=0.005)
    fig.part('Socket', limb(0.26, 0.04, 0.04), 'blackiron', 'Axe', h + V(0, 0, 0.95))
    fig.part('Spike', cone(0.03, 0.002, 0.16, segs=6), 'iron', 'Axe', h + V(0, 0, 1.06))


def maul(fig):
    """A long haft with an iron-banded block for a head."""
    h = grip_point('R')
    fig.add_pivot('Axe', h, 'Hand.R')
    fig.part('Haft', limb(1.01, 0.025, 0.029), 'wood', 'Axe', h + V(0, 0, 0.86))
    for k in range(4):
        fig.part(f'Wrap.{k}', limb(0.05, 0.032, 0.032), 'leather', 'Axe', h + V(0, 0, 0.06 + 0.35 * k / 3))
    # the head lies along the swing, so it lands face first
    a = math.radians(SWING_PLANE)
    along = V(math.cos(a), math.sin(a), 0)
    fig.part('MaulHead', box((0.34, 0.17, 0.19)), 'blackiron', 'Axe', h + V(0, 0, 0.86), rot=(0, 0, SWING_PLANE), smooth=False, bevel=0.02)
    for d in (-0.11, 0.11):
        fig.part(f'Band.{d}', box((0.035, 0.185, 0.205)), 'iron', 'Axe', h + V(0, 0, 0.86) + along * d, rot=(0, 0, SWING_PLANE), smooth=False, bevel=0.006)
    for d in (-0.17, 0.17):
        fig.part(f'Face.{d}', box((0.02, 0.13, 0.15)), 'iron', 'Axe', h + V(0, 0, 0.86) + along * d * 1.03, rot=(0, 0, SWING_PLANE), smooth=False, bevel=0.01)


MAIN = {'axe': axe, 'sword': sword, 'dagger': dagger, 'mace': mace, 'great_axe': great_axe, 'maul': maul}


# ---------------------------------------------------------------- off-hand layers (shields and a second weapon)

def forearm_mid():
    return Vector(J['Elbow.L']).lerp(Vector(J['Hand.L']), 0.55)


def buckler(fig):
    c = forearm_mid() + V(0.07, -0.01, 0)
    fig.add_pivot('Off', c, 'Elbow.L')
    fig.part('OffDisc', cone(0.19, 0.19, 0.03, segs=28), 'wood', 'Off', c, rot=(0, 90, 0))
    fig.part('OffRim', torus(0.19, 0.016, segs=28, ring_segs=6), 'iron', 'Off', c + V(0.01, 0, 0), rot=(0, 90, 0))
    fig.part('OffBoss', sphere(0.06, (0.6, 1, 1)), 'iron', 'Off', c + V(0.025, 0, 0))


def kite(fig):
    c = forearm_mid() + V(0.07, -0.01, 0.02)
    fig.add_pivot('Off', c, 'Elbow.L')
    pts = [(0, -0.21, 0.30), (0, 0, 0.34), (0, 0.21, 0.30), (0, 0.24, 0.06), (0, 0.13, -0.26), (0, 0, -0.42), (0, -0.13, -0.26), (0, -0.24, 0.06)]
    fig.part('OffFace', slab(pts, 0.035), 'wood', 'Off', c, smooth=False, bevel=0.01)
    fig.part('OffBand.v', box((0.012, 0.06, 0.62)), 'crimson', 'Off', c + V(0.022, 0, -0.03), smooth=False)
    fig.part('OffBand.h', box((0.012, 0.38, 0.06)), 'crimson', 'Off', c + V(0.022, 0, 0.12), smooth=False)
    fig.part('OffBoss', sphere(0.045, (0.6, 1, 1)), 'iron', 'Off', c + V(0.03, 0, 0.12))


def tower(fig):
    c = forearm_mid() + V(0.07, -0.01, -0.02)
    fig.add_pivot('Off', c, 'Elbow.L')
    fig.part('OffFace', box((0.04, 0.46, 0.86)), 'wood', 'Off', c, smooth=False, bevel=0.012)
    for dz in (0.30, 0.0, -0.30):
        fig.part(f'OffBand.{dz}', box((0.05, 0.48, 0.06)), 'blackiron', 'Off', c + V(0.005, 0, dz), smooth=False, bevel=0.004)
    fig.part('OffBoss', sphere(0.05, (0.6, 1, 1)), 'iron', 'Off', c + V(0.03, 0, 0.15))


def off_weapon(make):
    """A second one-handed weapon in the left fist (dual wielding), drawn as a layer like a shield."""
    def build_it(fig):
        make(fig, 'L', 'Off', 'Off')   # raised in the guard hand (turning it across the fist hid it against the chest)
    return build_it


OFF = {'buckler': buckler, 'kite': kite, 'tower': tower,
       'axe': off_weapon(axe), 'sword': off_weapon(sword), 'dagger': off_weapon(dagger), 'mace': off_weapon(mace)}


def holdout_all_but_offhand():
    """Everything but the off-hand item becomes a holdout: it renders nothing, but hides what is behind it."""
    import bpy
    for ob in bpy.data.objects:
        if ob.type in ('MESH', 'META', 'CURVE') and not ob.name.startswith('Off'):
            ob.is_holdout = True


def face(fig, beard=True):
    if beard:
        fig.part('Beard', sphere(0.075, (1.0, 0.75, 1.2)), 'hair', 'Neck', (0, -0.08, 1.67), subsurf=1, shaggy=0.015)
    for side in (1, -1):
        fig.part(f'Eye.{side}', sphere(0.011), 'eye', 'Neck', (0.035 * side, -0.105, 1.755))


def horns(fig, z=1.86, r=0.14, size=0.20):
    for side in (1, -1):
        fig.part(f'Horn.{side}', cone(0.032, 0.005, size, segs=8), 'wood', 'Neck', (r * side, -0.02, z), rot=(0, -55 * side, 0), subsurf=1)


def legs_and_arms(fig, boot='fur', bracer='leather', shin_pad='iron'):
    for side, nm in ((1, 'L'), (-1, 'R')):
        el, hd = Vector(J[f'Elbow.{nm}']), Vector(J[f'Hand.{nm}'])
        mid = el.lerp(hd, 0.6)
        if bracer:
            fig.part(f'Bracer.{nm}', limb(0.14, 0.096, 0.088), bracer, f'Elbow.{nm}', mid + V(0, 0, 0.065), rot=(0, -forearm_angle(nm), 0))
        kn = Vector(J[f'Knee.{nm}'])
        fig.part(f'Boot.{nm}', limb(0.26, 0.112, 0.104), boot, f'Knee.{nm}', kn + V(0, 0, -0.18), shaggy=0.03 if boot == 'fur' else 0)
        fig.part(f'Shoe.{nm}', box((0.12, 0.24, 0.08)), 'leather' if boot != 'steel' else 'steel', f'Knee.{nm}', kn + V(0, -0.06, -0.47), subsurf=1)
        if shin_pad:
            fig.part(f'Kneepad.{nm}', sphere(0.06, (1, 0.7, 1)), shin_pad, f'Knee.{nm}', kn + V(0, -0.10, 0), subsurf=1)


def tier_light(fig):
    face(fig)
    fig.part('Helm', sphere(0.118, (1.0, 1.05, 0.85)), 'iron', 'Neck', (0, -0.02, 1.80), subsurf=1)
    fig.part('HelmRim', cone(0.123, 0.118, 0.035, segs=18), 'rust', 'Neck', (0, -0.02, 1.775))
    fig.part('NoseGuard', box((0.025, 0.02, 0.09)), 'iron', 'Neck', (0, -0.14, 1.75), smooth=False)
    horns(fig)
    fig.part('Mantle', sphere(0.21, (1.2, 0.95, 0.42), segs=24, rings=12), 'fur', 'Spine', (0, 0.05, 1.55), subsurf=1, shaggy=0.04)
    fig.part('Belt', cone(0.245, 0.235, 0.08, segs=20), 'leather', 'Hips', (0, 0, 1.06), subsurf=1)
    fig.part('Buckle', box((0.08, 0.03, 0.07)), 'iron', 'Hips', (0, -0.235, 1.06), smooth=False, bevel=0.006)
    fig.part('Loincloth', box((0.17, 0.025, 0.34), taper=(1.3, 1)), 'cloth', 'Hips', (0, -0.25, 0.86), rot=(-8, 0, 0), subsurf=1)
    fig.part('Kilt', cone(0.31, 0.255, 0.22, segs=18), 'fur', 'Hips', (0, 0, 0.93), subsurf=1, shaggy=0.04)
    fig.part('Strap', box((0.07, 0.48, 0.66)), 'strap', 'Spine', (0, -0.01, 1.36), rot=(0, 40, 0), subsurf=1)
    fig.part('Pauldron', sphere(0.09, (1.1, 1.0, 0.7)), 'iron', 'Shoulder.L', Vector(J['Shoulder.L']) + V(0.04, 0, 0.06), rot=(0, -20, 0), subsurf=1)
    legs_and_arms(fig)


def tier_medium(fig):
    face(fig)
    # conical nasal helm over a mail coif
    fig.part('Coif', sphere(0.125, (1.0, 1.0, 1.1)), 'chain', 'Neck', (0, 0.0, 1.73), subsurf=1)
    fig.part('Helm', cone(0.122, 0.02, 0.17, segs=18), 'iron', 'Neck', (0, -0.01, 1.86), subsurf=1)
    fig.part('HelmRim', cone(0.127, 0.124, 0.035, segs=18), 'rust', 'Neck', (0, -0.01, 1.785))
    fig.part('NoseGuard', box((0.028, 0.02, 0.10)), 'iron', 'Neck', (0, -0.14, 1.75), smooth=False)
    # the hauberk: a mail shell over chest and belly, a skirt to mid-thigh, short sleeves
    fig.part('Hauberk', sphere(0.30, (1.08, 0.80, 1.08), segs=20, rings=12), 'chain', 'Spine', (0, 0.0, 1.32), subsurf=1)
    fig.part('MailSkirt', cone(0.33, 0.255, 0.34, segs=20), 'chain', 'Hips', (0, 0, 0.88), subsurf=1)
    fig.part('Belt', cone(0.27, 0.26, 0.08, segs=20), 'leather', 'Hips', (0, 0, 1.06), subsurf=1)
    fig.part('Buckle', box((0.08, 0.03, 0.07)), 'iron', 'Hips', (0, -0.26, 1.06), smooth=False, bevel=0.006)
    fig.part('Tabard', box((0.20, 0.025, 0.40), taper=(1.2, 1)), 'cloth', 'Hips', (0, -0.29, 0.84), rot=(-6, 0, 0), subsurf=1)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el = Vector(J[f'Shoulder.{nm}']), Vector(J[f'Elbow.{nm}'])
        ang = math.degrees(math.atan2((el - sh).x, -(el - sh).z))
        fig.part(f'Sleeve.{nm}', limb(0.22, 0.135, 0.115), 'chain', f'Shoulder.{nm}', sh + V(0, 0, 0.03), rot=(0, -ang, 0))
        fig.part(f'Pauldron.{nm}', half_sphere(0.13, (1.1, 1.0, 0.8)), 'leather', f'Shoulder.{nm}', sh + V(0.03 * side, 0, 0.04), rot=(0, -25 * side, 0), subsurf=1)
        fig.part(f'Rivet.{nm}', sphere(0.025), 'iron', f'Shoulder.{nm}', sh + V(0.07 * side, -0.05, 0.12))
    fig.part('Mantle', sphere(0.19, (1.1, 0.9, 0.35), segs=24, rings=12), 'fur', 'Spine', (0, 0.08, 1.58), subsurf=1, shaggy=0.035)
    legs_and_arms(fig, boot='leather', bracer='leather', shin_pad='iron')


def tier_heavy(fig):
    # a closed great helm with a glowing eye slit and horns
    fig.part('Helm', sphere(0.135, (1.0, 1.05, 1.15)), 'steel', 'Neck', (0, -0.02, 1.77), subsurf=1)
    fig.part('Visor', box((0.17, 0.03, 0.025)), 'blackiron', 'Neck', (0, -0.15, 1.78), smooth=False)
    for side in (1, -1):
        fig.part(f'Slit.{side}', box((0.04, 0.02, 0.012)), 'eye', 'Neck', (0.04 * side, -0.162, 1.78), smooth=False)
    fig.part('HelmCrest', box((0.03, 0.26, 0.05)), 'gold', 'Neck', (0, -0.02, 1.915), subsurf=1)
    horns(fig, z=1.85, r=0.15, size=0.26)
    fig.part('Gorget', cone(0.16, 0.12, 0.09, segs=18), 'steel', 'Neck', (0, -0.01, 1.62), subsurf=1)
    # cuirass, faulds, tassets
    fig.part('Cuirass', sphere(0.31, (1.08, 0.82, 1.05), segs=20, rings=12), 'steel', 'Spine', (0, -0.01, 1.34), subsurf=1)
    fig.part('Ridge', box((0.03, 0.06, 0.40)), 'steel', 'Spine', (0, -0.255, 1.33), subsurf=1)
    for i, z in enumerate((1.12, 1.05)):
        fig.part(f'Fauld.{i}', cone(0.285 + i * 0.015, 0.27 + i * 0.015, 0.07, segs=20), 'steel', 'Hips', (0, 0, z), subsurf=1)
    for side in (1, -1):
        fig.part(f'Tasset.{side}', box((0.17, 0.04, 0.22)), 'steel', 'Hips', (0.15 * side, -0.20, 0.90), rot=(-10, 6 * side, 0), subsurf=1)
    fig.part('Tabard', box((0.20, 0.025, 0.50), taper=(1.15, 1)), 'royal', 'Hips', (0, -0.30, 0.80), rot=(-6, 0, 0), subsurf=1)
    # cape from the shoulders, hanging behind
    fig.part('Cape', box((0.56, 0.04, 1.05), taper=(0.75, 1)), 'royal', 'Spine', (0, 0.25, 1.05), rot=(8, 0, 0), subsurf=2)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el = Vector(J[f'Shoulder.{nm}']), Vector(J[f'Elbow.{nm}'])
        ang = math.degrees(math.atan2((el - sh).x, -(el - sh).z))
        fig.part(f'Rerebrace.{nm}', limb(0.24, 0.13, 0.105), 'steel', f'Shoulder.{nm}', sh + V(0.02 * side, 0, -0.03), rot=(0, -ang, 0))
        for k, (r, dz) in enumerate(((0.16, 0.07), (0.14, 0.0))):
            fig.part(f'Pauldron.{nm}.{k}', half_sphere(r, (1.15, 1.05, 0.75)), 'steel', f'Shoulder.{nm}', sh + V(0.04 * side, 0, dz), rot=(0, -28 * side, 0), subsurf=1)
        fig.part(f'Spike.{nm}', cone(0.03, 0.003, 0.12, segs=6), 'blackiron', f'Shoulder.{nm}', sh + V(0.09 * side, 0, 0.18), rot=(0, -30 * side, 0))
    legs_and_arms(fig, boot='steel', bracer='steel', shin_pad='steel')
    for side, nm in ((1, 'L'), (-1, 'R')):
        hd = Vector(J[f'Hand.{nm}'])
        fig.part(f'Gauntlet.{nm}', sphere(0.068, (0.95, 1.05, 1.1)), 'steel', f'Hand.{nm}', hd + V(0.01 * side, 0, -0.04), subsurf=1)
        kn = Vector(J[f'Knee.{nm}'])
        fig.part(f'Greave.{nm}', limb(0.32, 0.118, 0.10), 'steel', f'Knee.{nm}', kn + V(0, -0.005, -0.03))
        th = Vector(J[f'Thigh.{nm}'])
        fig.part(f'Cuisse.{nm}', limb(0.36, 0.15, 0.118), 'steel', f'Thigh.{nm}', th + V(0.01 * side, -0.01, -0.06))


STANCE = {
    'Hips': (0, 0, -12), 'Spine': (6, 0, 8), 'Neck': (-6, 0, 4),
    'Shoulder.R': (-30, 0, -10), 'Elbow.R': (-70, 0, 10), 'Hand.R': (55, 0, 0),
    'Shoulder.L': (-20, -8, 15), 'Elbow.L': (-50, 0, -10),
    'Thigh.L': (-18, -6, 0), 'Knee.L': (22, 0, 0),
    'Thigh.R': (14, 6, 0), 'Knee.R': (18, 0, 0),
}


# Two-handed poses, solved so both fists stay on the haft (see the note in animate_two).
TWO_STANCE = {
    'Thigh.L': (-20, -6, 0),
    'Knee.L': (24, 0, 0),
    'Thigh.R': (16, 6, 0),
    'Knee.R': (20, 0, 0),
    'Hips': (0, 0, -14),
    'Spine': (8, 0, 22),
    'Neck': (-6, 0, -12),
    'Shoulder.R': (-18, -25, 6),
    'Hand.R': (112, 45, 35),
    'Elbow.R': (-49, 0, 30),
    'Shoulder.L': (-89, 2, -63),
    'Elbow.L': (-2, 0, -15),
}

TWO_LIFT = {
    'Thigh.L': (-20, -6, 0),
    'Knee.L': (24, 0, 0),
    'Thigh.R': (16, 6, 0),
    'Knee.R': (20, 0, 0),
    'Hips': (0, 0, -14),
    'Spine': (-2, 0, 16),
    'Neck': (-10, 0, -6),
    'Shoulder.R': (-43, 44, 44),
    'Elbow.R': (-114, 0, 30),
    'Hand.R': (146, 51, -9),
    'Shoulder.L': (-125, -5, -89),
    'Elbow.L': (-10, 0, -19),
}

TWO_UP = {
    'Thigh.L': (-20, -6, 0),
    'Knee.L': (24, 0, 0),
    'Thigh.R': (16, 6, 0),
    'Knee.R': (20, 0, 0),
    'Hips': (0, 0, -14),
    'Spine': (-12, 0, 8),
    'Neck': (-16, 0, 0),
    'Shoulder.R': (-139, 47, 9),
    'Elbow.R': (-23, 0, 4),
    'Hand.R': (117, 30, -28),
    'Shoulder.L': (-141, -29, -75),
    'Elbow.L': (0, 0, 11),
}

TWO_SWING = {
    'Thigh.L': (-28, -6, 0),
    'Knee.L': (30, 0, 0),
    'Thigh.R': (16, 6, 0),
    'Knee.R': (20, 0, 0),
    'Hips': (0, 0, -14),
    'Spine': (10, 0, 6),
    'Neck': (-10, 0, 0),
    'Shoulder.R': (-136, 50, 33),
    'Elbow.R': (0, 0, -29),
    'Hand.R': (140, 38, -61),
    'Shoulder.L': (-135, -28, -47),
    'Elbow.L': (-2, 0, 22),
}

TWO_DOWN = {
    'Thigh.L': (-36, -6, 0),
    'Knee.L': (38, 0, 0),
    'Thigh.R': (16, 6, 0),
    'Knee.R': (20, 0, 0),
    'Hips': (0, 0, -14),
    'Spine': (32, 0, 4),
    'Neck': (-24, 0, 0),
    'Shoulder.R': (-76, -6, 60),
    'Elbow.R': (0, 0, -25),
    'Hand.R': (128, 14, -49),
    'Shoulder.L': (-112, 60, -55),
    'Elbow.L': (-18, 0, 45),
}


def animate_two(fig):
    """Great axe and maul: held across the body in both hands, swung overhead in both hands.
    The key poses were found by a small search (fist on the grip, weapon pointing the right way, the
    left fist on the haft), then pasted here; the in-between frames are blends of neighbours."""
    an = G.Animator(fig)
    idle, idle_moves = [], []
    for i in range(8):
        s = math.sin(i / 8 * 2 * math.pi)
        idle.append(merge(TWO_STANCE, Spine=(8 + 1.5 * s, 0, 22), Neck=(-6 - 2 * s, 0, -12)))
        idle_moves.append({'Hips': (0, 0, -0.07 + 0.012 * s)})
    an.add('idle', idle, idle_moves)
    attack = [TWO_STANCE, TWO_LIFT, TWO_UP, TWO_UP, TWO_SWING, TWO_DOWN, TWO_DOWN,
              G.blend(TWO_DOWN, TWO_STANCE, 0.5), G.blend(TWO_DOWN, TWO_STANCE, 0.8), TWO_STANCE]
    drop = [-0.07, -0.05, -0.03, -0.03, -0.08, -0.15, -0.15, -0.12, -0.09, -0.07]
    fwd = [0, 0.03, 0.05, 0.05, -0.04, -0.12, -0.12, -0.08, -0.03, 0]
    an.add('attack', attack, [{'Hips': (0, f, d)} for f, d in zip(fwd, drop)])
    G.humanoid_hit_death(an, TWO_STANCE)
    return an


def animate(fig):
    an = G.Animator(fig)
    idle, idle_moves = [], []
    for i in range(8):
        s = math.sin(i / 8 * 2 * math.pi)
        idle.append(merge(STANCE, Spine=(6 + 2 * s, 0, 8), Shoulder_R=(-30 - 3 * s, 0, -10), Shoulder_L=(-20 - 2 * s, -8, 15), Neck=(-6 - 2 * s, 0, 4),
                          Axe=IDLE_GRIP, Mace=IDLE_GRIP))
        idle_moves.append({'Hips': (0, 0, -0.06 + 0.012 * s)})
    an.add('idle', idle, idle_moves)
    held = merge(STANCE, Axe=IDLE_GRIP, Mace=IDLE_GRIP)
    attack = [
        held,
        merge(STANCE, Spine=(-4, 0, 22), Shoulder_R=(-120, 0, -10), Elbow_R=(-60, 0, 0), Hand_R=(-20, 0, 0)),
        merge(STANCE, Spine=(-10, 0, 30), Shoulder_R=(-165, 0, -5), Elbow_R=(-55, 0, 0), Hand_R=(-35, 0, 0), Shoulder_L=(-40, -8, 20), Neck=(-14, 0, 0)),
        merge(STANCE, Spine=(-12, 0, 32), Shoulder_R=(-175, 0, -5), Elbow_R=(-70, 0, 0), Hand_R=(-40, 0, 0), Shoulder_L=(-45, -8, 20), Neck=(-15, 0, 0)),
        merge(STANCE, Spine=(10, 0, 10), Shoulder_R=(-120, 0, -8), Elbow_R=(-15, 0, 0), Hand_R=(-10, 0, 0), Thigh_L=(-30, -6, 0), Knee_L=(30, 0, 0)),
        merge(STANCE, Spine=(28, 0, -10), Shoulder_R=(-60, 0, -8), Elbow_R=(-5, 0, 0), Hand_R=(15, 0, 0), Shoulder_L=(10, -8, 10), Thigh_L=(-34, -6, 0), Knee_L=(36, 0, 0), Neck=(-20, 0, 0)),
        merge(STANCE, Spine=(30, 0, -14), Shoulder_R=(-35, 0, -8), Elbow_R=(-10, 0, 0), Hand_R=(10, 0, 0), Shoulder_L=(15, -8, 10), Thigh_L=(-34, -6, 0), Knee_L=(36, 0, 0), Neck=(-22, 0, 0)),
        merge(STANCE, Spine=(22, 0, -6), Shoulder_R=(-35, 0, -8), Elbow_R=(-30, 0, 0), Hand_R=(-20, 0, 0), Thigh_L=(-28, -6, 0), Knee_L=(30, 0, 0), Neck=(-14, 0, 0)),
        merge(STANCE, Spine=(12, 0, 2), Shoulder_R=(-32, 0, -10), Elbow_R=(-55, 0, 5), Hand_R=(5, 0, 0)),
        held,
    ]
    drop = [-0.06, -0.05, -0.04, -0.04, -0.07, -0.12, -0.13, -0.11, -0.08, -0.06]
    fwd = [0, 0.02, 0.03, 0.03, -0.04, -0.10, -0.11, -0.08, -0.03, 0]
    an.add('attack', attack, [{'Hips': (0, f, d)} for f, d in zip(fwd, drop)])
    G.humanoid_hit_death(an, held)
    return an


if __name__ != '__main__':
    TIERS = []   # imported (to measure or reuse the body): build nothing

TIER_BUILD = {'light': tier_light, 'medium': tier_medium, 'heavy': tier_heavy}


def build(tier, weapon=None, off=None):
    G.reset()
    fig = G.Figure(J, PARENT)
    body(fig)
    TIER_BUILD[tier](fig)
    G.skin_hanging_cloth(fig)
    if weapon:
        MAIN[weapon](fig)
    if off:
        OFF[off](fig)
    an = animate_two(fig) if weapon in TWO_HANDED else animate(fig)
    return fig, an


for tier in TIERS:
    for weapon in WEAPONS:
        if weapon == 'none':   # --weapon=none: only the --offhand layers
            continue
        fig, an = build(tier, weapon)
        name = f'reaver_{tier}' if weapon == 'axe' else f'reaver_{tier}_{weapon}'
        if '--camp' in args:
            # standing in camp: facing the camera, idle only, at the camp's larger scale (see camp.py)
            G.render_sprite(f'{name}_camp', fig, an, 112, ['front'], preview=PREVIEW, anchor_frac=0.86, px_per_m=42, anims=['idle'],
                            angles={'front': -10.0})
        else:
            # a two-hander raised overhead reaches past the usual cell: a taller cell, the feet the same distance from its bottom
            cell, frac = (112, 93 / 112) if weapon in TWO_HANDED else (CELL, 0.8)
            G.render_sprite(name, fig, an, cell, FACINGS, preview=PREVIEW, blend_name=f'{name}.blend', anchor_frac=frac)
    for off in OFFHANDS:
        fig, an = build(tier, None, off)
        holdout_all_but_offhand()
        G.render_sprite(f'reaver_{tier}_off_{off}', fig, an, CELL, FACINGS, preview=PREVIEW)
