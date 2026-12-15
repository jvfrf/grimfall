"""
Grimfall's other five classes, built like the Reaver (reaver.py): one body, three armour tiers that
follow the worn body armour (light = Leather Armor, medium = Chain Mail, heavy = Plate Mail), and
idle, attack, hit and death in three facings, plus a camp version.

  huntress     ranged hunter: longbow and quiver; leathers -> hooded studded leather -> scale mail
  pyromancer   elemental caster: staff with a burning crystal, a flame orb; robes, richer by tier
  gravecaller  death magic: bone wand and a glowing skull; rags -> hooded robe -> bone armour
  templar      holy warrior: flanged mace and kite shield; tabard -> mail and helm -> white plate
  shadowblade  assassin: twin katars; black wraps -> leather and mask -> black-iron plate

blender --background --python art/blender/heroes.py -- [--class=huntress,...] [--tier=light,...]
        [--weapon=default,javelin,rod,scepter|all] [--facings=ur,dl,front] [--preview] [--camp] [--lineup]
(options take '=': '--class huntress' is ignored and renders every class)
Renders to art/renders/<class>_<tier>/ (camp: <class>_<tier>_camp/) and saves art/blender/<class>_<tier>.blend.
--lineup renders one still of every class and tier side by side to art/renders/heroes_lineup.png.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Vector, box, cone, half_sphere, limb, merge, slab, sphere, torus, tube  # noqa: E402
import bpy  # noqa: E402

args = G.script_args()
PREVIEW = '--preview' in args


def opt(name, default):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1].split(',')
    return default


CELL = 96
V = lambda *a: Vector(a)  # noqa: E731
PARENT = {'Hips': 'Facing', 'Spine': 'Hips', 'Neck': 'Spine', 'Shoulder.L': 'Spine', 'Elbow.L': 'Shoulder.L', 'Hand.L': 'Elbow.L',
          'Shoulder.R': 'Spine', 'Elbow.R': 'Shoulder.R', 'Hand.R': 'Elbow.R', 'Thigh.L': 'Hips', 'Knee.L': 'Thigh.L',
          'Thigh.R': 'Hips', 'Knee.R': 'Thigh.R'}


def materials():
    M = G.MAT
    if 'forest' in M:
        return
    M['forest'] = G.material('Forest cloth', (0.05, 0.075, 0.035), rough=0.9, grit=0.45, bump=0.35, scale=70)
    M['shadow'] = G.material('Shadow cloth', (0.025, 0.024, 0.03), rough=0.85, grit=0.4, bump=0.3, scale=70)
    M['violet'] = G.material('Violet robe', (0.06, 0.025, 0.08), rough=0.85, grit=0.45, bump=0.35, scale=70)
    M['tabard'] = G.material('White tabard', (0.42, 0.39, 0.32), rough=0.85, grit=0.45, bump=0.3, scale=70)
    M['ember_robe'] = G.material('Ember robe', (0.30, 0.06, 0.02), rough=0.85, grit=0.45, bump=0.3, scale=70)
    M['pale'] = G.material('Pale skin', (0.24, 0.20, 0.17), rough=0.55, grit=0.35, bump=0.3, scale=60, sss=0.05)
    M['fair'] = G.material('Fair skin', (0.30, 0.18, 0.12), rough=0.5, grit=0.3, bump=0.2, scale=60, sss=0.05)
    M['red_hair'] = G.material('Red hair', (0.20, 0.05, 0.02), rough=0.8, grit=0.4, bump=0.5, scale=150)
    M['blond_hair'] = G.material('Blond hair', (0.32, 0.22, 0.10), rough=0.8, grit=0.4, bump=0.5, scale=150)
    M['white_steel'] = G.material('Bright plate', (0.72, 0.71, 0.68), rough=0.35, metal=0.85, grit=0.3, bump=0.12, scale=20)


# ---------------------------------------------------------------- the body

def joints(h=1.0, sw=0.24, hw=0.11):
    """The humanoid frame at height h, shoulders sw and hips hw from the middle."""
    def z(v):
        return v * h
    j = {'Hips': (0, 0, z(1.0)), 'Spine': (0, 0, z(1.12)), 'Neck': (0, -0.01, z(1.60))}
    for side, nm in ((1, 'L'), (-1, 'R')):
        j[f'Shoulder.{nm}'] = (sw * side, 0, z(1.50))
        j[f'Elbow.{nm}'] = ((sw + 0.15) * side, 0.01, z(1.24))
        j[f'Hand.{nm}'] = ((sw + 0.25) * side, -0.02, z(1.02))
    for side, nm in ((1, 'L'), (-1, 'R')):
        j[f'Thigh.{nm}'] = (hw * side, 0, z(0.95))
        j[f'Knee.{nm}'] = ((hw + 0.02) * side, -0.01, z(0.52))
    # parents before children
    order = ['Hips', 'Spine', 'Neck', 'Shoulder.L', 'Elbow.L', 'Hand.L', 'Shoulder.R', 'Elbow.R', 'Hand.R', 'Thigh.L', 'Knee.L', 'Thigh.R', 'Knee.R']
    return {k: j[k] for k in order}


def body(fig, skin, bulk=1.0, limb_r=1.0, female=False, gaunt=False):
    """One smooth body from metaballs. female: narrower shoulders, waist and wider hips, a bust."""
    J = fig.J
    h = J['Neck'].z / 1.60
    chest_r = (0.17 if female else 0.20) * bulk * (0.9 if gaunt else 1)
    b = [
        (V(0, 0.0, 1.40 * h), chest_r, (1.2, 0.75, 1.0)),
        (V(0, 0.02, 1.22 * h), (0.145 if female else 0.18) * bulk * (0.85 if gaunt else 1), (1.0, 0.8, 1.0)),
        (V(0, 0.0, 1.05 * h), (0.19 if female else 0.175) * bulk, (1.15 if female else 1.05, 0.85, 0.8)),
        (V(0, -0.02, 1.76 * h), 0.095 if female else 0.10, (0.95, 1.05, 1.15)),
        (V(0, -0.075, 1.71 * h), 0.045 if female else 0.058, (1.1, 0.8, 0.8)),
    ]
    if female:
        b += [(V(0.065 * s, -0.10, 1.38 * h), 0.07, (1, 0.9, 0.9)) for s in (1, -1)]
    else:
        b += [(V(0.10 * s, -0.06, 1.43 * h), 0.11 * bulk, (1.0, 0.7, 0.8)) for s in (1, -1)]
    b += G.capsule((0, -0.01, 1.55 * h), (0, -0.02, 1.68 * h), 0.06 if female else 0.072)
    lr = limb_r * (0.82 if female else 1.0) * (0.85 if gaunt else 1.0)
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el, hd = J[f'Shoulder.{nm}'], J[f'Elbow.{nm}'], J[f'Hand.{nm}']
        b.append((sh + V(0.01 * side, 0, 0), 0.10 * lr, (1, 1, 1)))
        b += G.capsule(sh, el, 0.08 * lr, taper=0.8)
        b += G.capsule(el, hd, 0.065 * lr, taper=0.75)
        b.append((hd + V(0.01 * side, 0, -0.04), 0.055 * lr, (0.9, 1.0, 1.1)))
        th, kn = J[f'Thigh.{nm}'], J[f'Knee.{nm}']
        ank = kn + V(0, 0, -0.42 * h)
        b += G.capsule(th, kn, 0.115 * lr, taper=0.72)
        b += G.capsule(kn, ank, 0.08 * lr, taper=0.7)
        b += G.capsule(ank, ank + V(0, -0.13, -0.04), 0.05 * lr)
    seg = {'Hips': ((0, 0, 0.86 * h), (0, 0, 1.12 * h)), 'Spine': ((0, 0, 1.12 * h), (0, 0, 1.56 * h)), 'Neck': ((0, 0, 1.56 * h), (0, -0.02, 1.92 * h))}
    for nm in ('L', 'R'):
        seg[f'Shoulder.{nm}'] = (tuple(J[f'Shoulder.{nm}']), tuple(J[f'Elbow.{nm}']))
        seg[f'Elbow.{nm}'] = (tuple(J[f'Elbow.{nm}']), tuple(J[f'Hand.{nm}']))
        seg[f'Hand.{nm}'] = (tuple(J[f'Hand.{nm}']), tuple(J[f'Hand.{nm}'] + V(0, 0, -0.12)))
        seg[f'Thigh.{nm}'] = (tuple(J[f'Thigh.{nm}']), tuple(J[f'Knee.{nm}']))
        seg[f'Knee.{nm}'] = (tuple(J[f'Knee.{nm}']), tuple(J[f'Knee.{nm}'] + V(0, -0.12, -0.52 * h)))
    fig.flesh(b, seg, skin)


# ---------------------------------------------------------------- clothing and armour helpers

def head_z(fig):
    return fig.J['Neck'].z / 1.60 * 1.76


def eyes(fig, mat='eye', glow=False):
    hz = head_z(fig)
    for side in (1, -1):
        fig.part(f'Eye.{side}', sphere(0.012 if glow else 0.01), mat, 'Neck', (0.034 * side, -0.10, hz - 0.005))


def hair_tail(fig, mat, long=False):
    """Hair over the scalp and a tail or braid down the back."""
    hz = head_z(fig)
    fig.part('Hair', sphere(0.105, (1.0, 1.05, 0.95)), mat, 'Neck', (0, 0.012, hz + 0.02), subsurf=1, shaggy=0.01)
    if long:
        fig.part('HairBack', sphere(0.11, (1.05, 0.7, 1.8)), mat, 'Neck', (0, 0.07, hz - 0.12), subsurf=1, shaggy=0.015)
    else:
        fig.part('Braid', tube([(0, 0.09, hz + 0.02), (0, 0.13, hz - 0.08), (0, 0.15, hz - 0.25), (0, 0.14, hz - 0.40)], 0.035, segs=8, r_end=0.018), mat, 'Neck', (0, 0, 0))


def hood(fig, mat, peak=True, mask=None):
    hz = head_z(fig)
    fig.part('Hood', sphere(0.135, (1.0, 1.05, 1.08)), mat, 'Neck', (0, 0.035, hz + 0.01), subsurf=1)
    fig.part('HoodRim', torus(0.105, 0.025, (1.0, 1.0, 1.25), segs=20, ring_segs=6), mat, 'Neck', (0, -0.075, hz - 0.01), rot=(90, 0, 0))
    if peak:
        fig.part('HoodPeak', cone(0.07, 0.005, 0.12, segs=10), mat, 'Neck', (0, 0.03, hz + 0.15), rot=(-25, 0, 0))
    fig.part('Cowl', cone(0.20, 0.12, 0.10, segs=18), mat, 'Neck', (0, 0.0, 1.62 * hz / 1.76), subsurf=1)
    if mask:
        fig.part('Mask', sphere(0.085, (1.0, 0.75, 0.55)), mask, 'Neck', (0, -0.055, hz - 0.055), subsurf=1)


def belt(fig, mat='leather', r=0.23, buckle='iron'):
    z = fig.J['Hips'].z + 0.06
    fig.part('Belt', cone(r + 0.01, r, 0.07, segs=20), mat, 'Hips', (0, 0, z), subsurf=1)
    if buckle:
        fig.part('Buckle', box((0.07, 0.03, 0.06)), buckle, 'Hips', (0, -r - 0.005, z), smooth=False, bevel=0.005)


def skirt(fig, mat, r_top=0.25, r_bottom=0.32, length=0.34, shaggy=0.0):
    z = fig.J['Hips'].z
    fig.part('Skirt', cone(r_bottom, r_top, length, segs=24), mat, 'Hips', (0, 0, z - length / 2 + 0.04), shaggy=shaggy)


def robe(fig, mat, hem_r=0.40, trim=None):
    """A long robe from the hips to the ankles (it moves with the hips)."""
    z = fig.J['Hips'].z
    length = z - 0.06
    fig.part('Robe', cone(hem_r, 0.25, length, segs=28), mat, 'Hips', (0, 0, z - length / 2 + 0.03))
    if trim:
        fig.part('RobeHem', torus(hem_r * 0.98, 0.022, segs=24, ring_segs=6), trim, 'Hips', (0, 0, 0.09))


def chest(fig, mat, r=0.29, sc=(1.08, 0.80, 1.05), z_off=0.0, female=False):
    z = fig.J['Neck'].z / 1.60 * 1.33 + z_off
    fig.part('Chest', sphere(r * (0.9 if female else 1), sc, segs=20, rings=12), mat, 'Spine', (0, -0.005, z), subsurf=1)


def sleeves(fig, mat, r=0.11, length=0.22):
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh, el = fig.J[f'Shoulder.{nm}'], fig.J[f'Elbow.{nm}']
        ang = math.degrees(math.atan2((el - sh).x, -(el - sh).z))
        fig.part(f'Sleeve.{nm}', limb(length, r * 1.1, r * 0.95), mat, f'Shoulder.{nm}', sh + V(0, 0, 0.03), rot=(0, -ang, 0))


def bell_sleeves(fig, mat):
    """Wide caster sleeves over the forearms."""
    for side, nm in ((1, 'L'), (-1, 'R')):
        el, hd = fig.J[f'Elbow.{nm}'], fig.J[f'Hand.{nm}']
        ang = math.degrees(math.atan2((hd - el).x, -(hd - el).z))
        fig.part(f'Bell.{nm}', limb(0.20, 0.075, 0.12), mat, f'Elbow.{nm}', el + V(0, 0, 0.02), rot=(0, -ang, 0))


def pauldrons(fig, mat, r=0.12, layers=1, spike=None, trim=None):
    for side, nm in ((1, 'L'), (-1, 'R')):
        sh = fig.J[f'Shoulder.{nm}']
        for k in range(layers):
            rr = r * (1 - 0.12 * k)
            fig.part(f'Pauldron.{nm}.{k}', half_sphere(rr, (1.15, 1.05, 0.8)), mat, f'Shoulder.{nm}', sh + V(0.03 * side, 0, 0.06 - 0.06 * k), rot=(0, -26 * side, 0), subsurf=1)
        if trim:
            fig.part(f'PauldronTrim.{nm}', torus(r * 1.1, 0.012, (1.15, 1.05, 1), segs=16, ring_segs=5), trim, f'Shoulder.{nm}', sh + V(0.03 * side, 0, 0.055), rot=(0, -26 * side, 0))
        if spike:
            fig.part(f'Spike.{nm}', cone(0.025, 0.003, 0.11, segs=6), spike, f'Shoulder.{nm}', sh + V(0.08 * side, 0, 0.16), rot=(0, -30 * side, 0))


def arms_legs(fig, boot='leather', bracer='leather', shin=None, gloves=None, boot_h=0.26):
    h = fig.J['Neck'].z / 1.60
    for side, nm in ((1, 'L'), (-1, 'R')):
        el, hd = fig.J[f'Elbow.{nm}'], fig.J[f'Hand.{nm}']
        ang = math.degrees(math.atan2((hd - el).x, -(hd - el).z))
        if bracer:
            fig.part(f'Bracer.{nm}', limb(0.13, 0.08, 0.072), bracer, f'Elbow.{nm}', el.lerp(hd, 0.6) + V(0, 0, 0.065), rot=(0, -ang, 0))
        if gloves:
            fig.part(f'Glove.{nm}', sphere(0.058, (0.95, 1.05, 1.1)), gloves, f'Hand.{nm}', hd + V(0.01 * side, 0, -0.04), subsurf=1)
        kn = fig.J[f'Knee.{nm}']
        fig.part(f'Boot.{nm}', limb(boot_h, 0.10, 0.092), boot, f'Knee.{nm}', kn + V(0, 0, -(0.42 * h - boot_h) - 0.02), shaggy=0.03 if boot == 'fur' else 0)
        fig.part(f'Shoe.{nm}', box((0.11, 0.22, 0.07)), boot if boot in ('steel', 'white_steel', 'blackiron') else 'leather', f'Knee.{nm}', kn + V(0, -0.06, -0.44 * h), subsurf=1)
        if shin:
            fig.part(f'Greave.{nm}', limb(0.30, 0.105, 0.09), shin, f'Knee.{nm}', kn + V(0, -0.005, -0.03))
            fig.part(f'Knee.{nm}.cap', sphere(0.055, (1, 0.7, 1)), shin, f'Knee.{nm}', kn + V(0, -0.09, 0), subsurf=1)


def thighs(fig, mat, r=0.13):
    for side, nm in ((1, 'L'), (-1, 'R')):
        th = fig.J[f'Thigh.{nm}']
        fig.part(f'Cuisse.{nm}', limb(0.34, r, r * 0.8), mat, f'Thigh.{nm}', th + V(0.01 * side, -0.01, -0.06))


def cape(fig, mat, length=1.0, width=0.52):
    z = fig.J['Neck'].z / 1.60 * 1.05
    fig.part('Cape', box((width, 0.035, length), taper=(0.75, 1)), mat, 'Spine', (0, 0.24, z), rot=(8, 0, 0), subsurf=2)


def tabard(fig, mat, length=0.50, mark=None):
    z = fig.J['Hips'].z
    fig.part('Tabard', box((0.21, 0.025, length), taper=(1.15, 1)), mat, 'Hips', (0, -0.29, z - 0.20), rot=(-6, 0, 0), subsurf=1)
    if mark:
        fig.part('TabardCross.v', box((0.045, 0.01, length * 0.7)), mark, 'Hips', (0, -0.305, z - 0.16), rot=(-6, 0, 0), smooth=False)
        fig.part('TabardCross.h', box((0.16, 0.01, 0.045)), mark, 'Hips', (0, -0.305, z - 0.10), rot=(-6, 0, 0), smooth=False)


# ---------------------------------------------------------------- weapons

def at_hand(fig, nm, name, offset=(0, 0, -0.04)):
    p = fig.J[f'Hand.{nm}'] + V(*offset)
    fig.add_pivot(name, p, f'Hand.{nm}')
    return p


def longbow(fig):
    """A tall bow in the left fist, its belly toward the enemy (-Y), a nocked arrow while drawn."""
    p = at_hand(fig, 'L', 'Bow')
    pts = [p + V(0, -0.02 - 0.16 * (1 - (t / 0.62) ** 2), t) for t in [i * 0.62 / 8 for i in range(-8, 9)]]
    fig.part('BowStave', tube(pts, 0.018, segs=8), 'wood', 'Bow', (0, 0, 0))
    fig.part('BowGrip', limb(0.10, 0.024, 0.024), 'leather', 'Bow', p + V(0, -0.18, 0.05))
    fig.part('BowString', tube([pts[0], pts[-1]], 0.004, segs=4), 'linen', 'Bow', (0, 0, 0))


def quiver(fig):
    z = fig.J['Neck'].z / 1.60 * 1.32
    fig.part('Quiver', limb(0.50, 0.07, 0.06), 'leather', 'Spine', (-0.10, 0.17, z + 0.30), rot=(12, -18, 0))
    for k in range(4):
        fig.part(f'Fletch.{k}', cone(0.022, 0.004, 0.09, segs=4), 'crimson', 'Spine', (-0.14 + 0.025 * k, 0.21, z + 0.36), rot=(12, -18, 0))
    fig.part('QuiverStrap', box((0.06, 0.44, 0.62)), 'strap', 'Spine', (0, -0.01, z + 0.02), rot=(0, -38, 0), subsurf=1)


def staff(fig, crystal='ember'):
    p = at_hand(fig, 'R', 'Staff')
    fig.part('StaffShaft', limb(1.30, 0.02, 0.026), 'wood', 'Staff', p + V(0, 0, 0.78))
    fig.part('StaffClaw', cone(0.06, 0.035, 0.12, segs=6), 'blackiron', 'Staff', p + V(0, 0, 0.82))
    fig.part('StaffCrystal', sphere(0.055, (0.8, 0.8, 1.4), segs=8, rings=6), crystal, 'Staff', p + V(0, 0, 0.92))


def flame_orb(fig, nm='L'):
    p = at_hand(fig, nm, 'Orb', (0, -0.06, 0.04))
    fig.part('OrbCore', sphere(0.06), 'ember', 'Orb', p + V(0, 0, 0.07))   # floats over the palm, not inside the fist


def bone_wand(fig):
    p = at_hand(fig, 'R', 'Wand')
    # turned so the wand points out past the fist (about 30 degrees off the forearm); with no turn (before
    # 2026-12-13) it pointed back up the forearm and hid inside the sleeve
    fig.grip['Wand'] = (150, 0, 0)
    fig.part('WandShaft', limb(0.42, 0.016, 0.022), 'bone', 'Wand', p + V(0, 0, 0.30))
    fig.part('WandHead', sphere(0.04, (1, 1, 1.3)), 'oldbone', 'Wand', p + V(0, 0, 0.32))
    fig.part('WandGem', sphere(0.018), 'soul', 'Wand', p + V(0, -0.03, 0.33))


def skull(fig, nm='L'):
    # the pivot sits in the palm and is kept upright, so the skull rests on top of the open hand (before
    # 2026-12-13 it sat inside the fist and only its glowing eyes showed)
    p = at_hand(fig, nm, 'Skull', (0, -0.05, 0.03))
    up = V(0, 0, 0.10)
    fig.part('SkullCap', sphere(0.075, (0.9, 1.0, 0.95)), 'bone', 'Skull', p + up)
    fig.part('SkullJaw', box((0.08, 0.06, 0.04)), 'bone', 'Skull', p + up + V(0, -0.025, -0.07), subsurf=1)
    for side in (1, -1):
        fig.part(f'SkullEye.{side}', sphere(0.016), 'soul', 'Skull', p + up + V(0.028 * side, -0.065, 0.0))


def mace(fig):
    """Built upright from the fist, then turned 90 degrees on the pivot so the haft crosses the fist
    (a real grip) instead of lying along the forearm: up in the guard, cocked behind on the wind-up."""
    p = at_hand(fig, 'R', 'Mace')
    fig.grip['Mace'] = (90, 0, 0)
    fig.part('MaceHaft', limb(0.53, 0.02, 0.024), 'wood', 'Mace', p + V(0, 0, 0.44))
    fig.part('MaceGrip', limb(0.14, 0.027, 0.027), 'leather', 'Mace', p + V(0, 0, 0.07))
    fig.part('MaceHead', sphere(0.06, (1, 1, 1.15)), 'iron', 'Mace', p + V(0, 0, 0.47))
    for k in range(6):
        a = math.radians(60 * k)
        fig.part(f'Flange.{k}', box((0.012, 0.06, 0.13)), 'iron', 'Mace', p + V(0.055 * math.cos(a), 0.055 * math.sin(a), 0.47), rot=(0, 0, 60 * k + 90), smooth=False, bevel=0.003)


def javelin(fig):
    """A throwing spear held at its balance point in the right fist; kept level toward the enemy (UPRIGHT_ALT)."""
    p = at_hand(fig, 'R', 'Javelin')
    fig.part('JavShaft', limb(1.10, 0.012, 0.014), 'wood', 'Javelin', p + V(0, 0, 0.62))
    fig.part('JavWrap', limb(0.12, 0.019, 0.019), 'leather', 'Javelin', p + V(0, 0, 0.06))
    fig.part('JavHead', cone(0.028, 0.0, 0.17, segs=6), 'iron', 'Javelin', p + V(0, 0, 0.62))
    fig.part('JavCollar', limb(0.03, 0.02, 0.02), 'blackiron', 'Javelin', p + V(0, 0, 0.63))


def rod(fig):
    """A short one-handed rod with a burning gem in its iron claw, raised like the staff."""
    p = at_hand(fig, 'R', 'Rod')
    fig.part('RodShaft', limb(0.49, 0.016, 0.022), 'wood', 'Rod', p + V(0, 0, 0.40))
    fig.part('RodBand', limb(0.03, 0.026, 0.026), 'gold', 'Rod', p + V(0, 0, 0.12))
    fig.part('RodClaw', cone(0.045, 0.026, 0.09, segs=6), 'blackiron', 'Rod', p + V(0, 0, 0.44))
    fig.part('RodGem', sphere(0.04, (0.85, 0.85, 1.3), segs=8, rings=6), 'ember', 'Rod', p + V(0, 0, 0.52))


def scepter(fig):
    """A holy scepter: a gilded haft and a winged head with a cross, gripped across the fist like the mace."""
    p = at_hand(fig, 'R', 'Scepter')
    fig.grip['Scepter'] = (90, 0, 0)
    fig.part('ScepHaft', limb(0.49, 0.018, 0.022), 'white_steel', 'Scepter', p + V(0, 0, 0.40))
    fig.part('ScepGrip', limb(0.14, 0.025, 0.025), 'leather', 'Scepter', p + V(0, 0, 0.07))
    fig.part('ScepBand', limb(0.03, 0.03, 0.03), 'gold', 'Scepter', p + V(0, 0, 0.30))
    fig.part('ScepHead', sphere(0.05, (1, 1, 1.1)), 'gold', 'Scepter', p + V(0, 0, 0.43))
    for side in (1, -1):
        fig.part(f'ScepWing.{side}', slab([(0, 0, 0), (0.09 * side, 0, 0.05), (0.07 * side, 0, -0.03), (0.02 * side, 0, -0.04)], 0.012), 'gold', 'Scepter', p + V(0.03 * side, 0, 0.42), smooth=False)
    fig.part('ScepCross.v', box((0.022, 0.022, 0.13)), 'gold', 'Scepter', p + V(0, 0, 0.52), smooth=False)
    fig.part('ScepCross.h', box((0.08, 0.022, 0.022)), 'gold', 'Scepter', p + V(0, 0, 0.535), smooth=False)
    fig.part('ScepGem', sphere(0.016), 'ember', 'Scepter', p + V(0, -0.05, 0.43))


GENERIC = ('sword', 'axe', 'dagger', 'mace')   # weapons any class may hold, drawn in the right fist in place of its own


def generic_weapon(fig, kind):
    """A sword, bearded axe or dagger in the right fist (the Reaver's shapes), gripped across the fist like
    the mace and swung the same way (anims_melee)."""
    p = at_hand(fig, 'R', 'Blade')
    fig.grip['Blade'] = (90, 0, 0)
    if kind == 'mace':   # the Templar's flanged mace
        fig.part('BMaceHaft', limb(0.53, 0.02, 0.024), 'wood', 'Blade', p + V(0, 0, 0.44))
        fig.part('BMaceGrip', limb(0.14, 0.027, 0.027), 'leather', 'Blade', p + V(0, 0, 0.07))
        fig.part('BMaceHead', sphere(0.06, (1, 1, 1.15)), 'iron', 'Blade', p + V(0, 0, 0.47))
        for k in range(6):
            a = math.radians(60 * k)
            fig.part(f'BFlange.{k}', box((0.012, 0.06, 0.13)), 'iron', 'Blade', p + V(0.055 * math.cos(a), 0.055 * math.sin(a), 0.47),
                     rot=(0, 0, 60 * k + 90), smooth=False, bevel=0.003)
        return
    if kind == 'axe':
        fig.part('BHaft', limb(0.63, 0.020, 0.024), 'wood', 'Blade', p + V(0, 0, 0.54))
        fig.part('BGrip', limb(0.15, 0.026, 0.026), 'leather', 'Blade', p + V(0, 0, 0.07))
        pts = [(0, 0, 0.10), (0, -0.09, 0.12), (0, -0.22, 0.19), (0, -0.25, 0.02), (0, -0.20, -0.15), (0, -0.11, -0.11), (0, -0.05, -0.05), (0, 0, -0.06)]
        fig.part('BAxeHead', slab(pts, 0.028), 'iron', 'Blade', p + V(0, -0.01, 0.46), smooth=False, bevel=0.004)
        fig.part('BAxeSpike', cone(0.028, 0.002, 0.09, segs=6), 'rust', 'Blade', p + V(0, 0.07, 0.48), rot=(-90, 0, 0))
        fig.part('BPommel', sphere(0.028), 'iron', 'Blade', p + V(0, 0, -0.11))
        return
    length, width = (0.74, 0.032) if kind == 'sword' else (0.30, 0.028)
    fig.part('BBlade', slab([(0, width, 0), (0, width * 0.9, length * 0.85), (0, 0, length), (0, -width * 0.9, length * 0.85), (0, -width, 0)], 0.014),
             'steel', 'Blade', p + V(0, 0, 0.12), smooth=False, bevel=0.003)
    fig.part('BFuller', box((0.016, 0.012, length * 0.7)), 'iron', 'Blade', p + V(0, 0, 0.12 + length * 0.4), smooth=False)
    fig.part('BGuard', box((0.04, 0.10 + length * 0.12, 0.035)), 'blackiron', 'Blade', p + V(0, 0, 0.105), smooth=False, bevel=0.006)
    fig.part('BGrip', limb(0.14, 0.023, 0.025), 'leather', 'Blade', p + V(0, 0, 0.08))
    fig.part('BPommel', sphere(0.03), 'gold', 'Blade', p + V(0, 0, -0.08))


def kite_shield(fig, face='tabard', rim='iron', mark='royal'):
    p = at_hand(fig, 'L', 'Shield', (0.02, -0.06, 0.02))
    pts = [(0, 0, 0.30), (0, -0.20, 0.26), (0, -0.22, 0.05), (0, -0.12, -0.25), (0, 0, -0.38), (0, 0.12, -0.25), (0, 0.22, 0.05), (0, 0.20, 0.26)]
    sh = fig.part('ShieldFace', slab(pts, 0.035), face, 'Shield', p, rot=(0, 0, 90), smooth=False, bevel=0.01)
    fig.part('ShieldCross.v', box((0.06, 0.012, 0.52)), mark, 'Shield', p + V(0, -0.025, -0.03), smooth=False)
    fig.part('ShieldCross.h', box((0.34, 0.012, 0.06)), mark, 'Shield', p + V(0, -0.025, 0.10), smooth=False)
    fig.part('ShieldBoss', sphere(0.04, (1, 0.6, 1)), rim, 'Shield', p + V(0, -0.03, 0.10))
    return sh


def katar(fig, nm):
    p = at_hand(fig, nm, f'Katar.{nm}', (0, -0.02, -0.02))
    fig.part(f'KatarGuard.{nm}', box((0.09, 0.03, 0.03)), 'blackiron', f'Katar.{nm}', p + V(0, -0.02, 0), smooth=False, bevel=0.004)
    pts = [(0, 0.03, 0), (0, 0, -0.30), (0, -0.03, 0)]
    fig.part(f'KatarBlade.{nm}', slab([(0, 0.035, 0.0), (0, 0.0, -0.40), (0, -0.035, 0.0)], 0.016), 'steel', f'Katar.{nm}', p + V(0, -0.03, -0.02), rot=(0, 0, 90), smooth=False, bevel=0.002)
    del pts


# ---------------------------------------------------------------- the classes

def huntress(fig, tier, weapon='default'):
    body(fig, 'fair', bulk=0.95, limb_r=1.0, female=True)
    eyes(fig)
    if tier == 'light':
        hair_tail(fig, 'red_hair')
        chest(fig, 'leather', r=0.25, sc=(1.0, 0.78, 0.7), z_off=0.04, female=True)
        skirt(fig, 'leather', 0.22, 0.27, 0.26)
        belt(fig, 'strap', 0.21)
        fig.part('Mantle', sphere(0.17, (1.15, 0.9, 0.35), segs=20, rings=10), 'fur', 'Spine', (0, 0.06, fig.J['Neck'].z - 0.04), subsurf=1, shaggy=0.035)
        arms_legs(fig, boot='leather', bracer='leather')
    elif tier == 'medium':
        hair_tail(fig, 'red_hair')
        hood(fig, 'forest', peak=True)
        chest(fig, 'leather', r=0.27, female=True)
        for k in range(3):
            fig.part(f'Stud.{k}', sphere(0.018), 'brass', 'Spine', (-0.06 + 0.06 * k, -0.215, fig.J['Neck'].z - 0.22))
        skirt(fig, 'forest', 0.23, 0.30, 0.34)
        belt(fig, 'strap', 0.22)
        sleeves(fig, 'forest', 0.085, 0.18)
        fig.part('Cloak', box((0.46, 0.03, 0.85), taper=(0.7, 1)), 'forest', 'Spine', (0, 0.22, fig.J['Hips'].z + 0.05), rot=(7, 0, 0), subsurf=2)
        arms_legs(fig, boot='leather', bracer='leather', shin='leather')
    else:
        hair_tail(fig, 'red_hair')
        hz = head_z(fig)
        fig.part('Helm', sphere(0.112, (1.0, 1.05, 0.9)), 'steel', 'Neck', (0, -0.005, hz + 0.03), subsurf=1)
        for side in (1, -1):
            fig.part(f'Wing.{side}', slab([(0, 0, 0), (0, 0.10, 0.07), (0, 0.16, 0.16), (0, 0.04, 0.05)], 0.012), 'steel', 'Neck', (0.11 * side, 0.0, hz + 0.04), rot=(0, 0, 0), smooth=False)
        chest(fig, 'chain', r=0.28, female=True)
        chest_scale = sphere(0.24, (1.05, 0.72, 0.95), segs=16, rings=10)
        fig.part('Scales', chest_scale, 'iron', 'Spine', (0, -0.04, fig.J['Neck'].z - 0.24), subsurf=1)
        skirt(fig, 'chain', 0.24, 0.31, 0.32)
        belt(fig, 'leather', 0.23, 'brass')
        pauldrons(fig, 'steel', 0.10)
        fig.part('Cloak', box((0.46, 0.03, 0.85), taper=(0.7, 1)), 'forest', 'Spine', (0, 0.22, fig.J['Hips'].z + 0.05), rot=(7, 0, 0), subsurf=2)
        arms_legs(fig, boot='steel', bracer='steel', shin='steel')
    if weapon == 'javelin':
        javelin(fig)
    elif weapon in GENERIC:
        generic_weapon(fig, weapon)
    else:
        quiver(fig)
        longbow(fig)


def pyromancer(fig, tier, weapon='default'):
    body(fig, 'fair', bulk=0.9, limb_r=0.95, female=True)
    eyes(fig)
    hair_tail(fig, 'hair', long=True)
    hz = head_z(fig)
    if tier == 'light':
        chest(fig, 'ember_robe', r=0.26, female=True)
        robe(fig, 'ember_robe', 0.36)
        belt(fig, 'strap', 0.20, None)
        bell_sleeves(fig, 'ember_robe')
    elif tier == 'medium':
        chest(fig, 'ember_robe', r=0.26, female=True)
        fig.part('Corset', cone(0.2, 0.17, 0.20, segs=18), 'leather', 'Spine', (0, 0, fig.J['Spine'].z + 0.06), subsurf=1)
        robe(fig, 'ember_robe', 0.40, trim='gold')
        fig.part('Mantle', sphere(0.18, (1.15, 0.9, 0.35), segs=20, rings=10), 'crimson', 'Spine', (0, 0.05, fig.J['Neck'].z - 0.03), subsurf=1)
        fig.part('Circlet', torus(0.10, 0.008, segs=20, ring_segs=4), 'gold', 'Neck', (0, -0.01, hz + 0.05))
        fig.part('CircletGem', sphere(0.015), 'ember', 'Neck', (0, -0.105, hz + 0.05))
        bell_sleeves(fig, 'ember_robe')
    else:
        chest(fig, 'ember_robe', r=0.27, female=True)
        robe(fig, 'ember_robe', 0.44, trim='gold')
        fig.part('Collar', cone(0.13, 0.20, 0.20, segs=18), 'crimson', 'Neck', (0, 0.03, fig.J['Neck'].z + 0.03), subsurf=1)
        pauldrons(fig, 'gold', 0.10, trim='ember')
        fig.part('Crown', cone(0.11, 0.09, 0.07, segs=10), 'gold', 'Neck', (0, -0.01, hz + 0.08), smooth=False)
        fig.part('CrownGem', sphere(0.02), 'ember', 'Neck', (0, -0.11, hz + 0.08))
        bell_sleeves(fig, 'crimson')
        cape(fig, 'crimson', 1.05, 0.48)
    arms_legs(fig, boot='leather', bracer=None)
    rod(fig) if weapon == 'rod' else generic_weapon(fig, weapon) if weapon in GENERIC else staff(fig)
    flame_orb(fig)


def gravecaller(fig, tier, weapon='default'):
    body(fig, 'pale', bulk=0.95, limb_r=0.9, gaunt=True)
    eyes(fig, 'soul', glow=True)
    hz = head_z(fig)
    if tier == 'light':
        chest(fig, 'rag', r=0.27)
        robe(fig, 'rag', 0.36)
        belt(fig, 'strap', 0.21, None)
        fig.part('Necklace', torus(0.12, 0.012, segs=16, ring_segs=4), 'bone', 'Spine', (0, -0.03, fig.J['Neck'].z - 0.06), rot=(15, 0, 0))
        bell_sleeves(fig, 'rag')
    elif tier == 'medium':
        hood(fig, 'violet', peak=True)
        chest(fig, 'violet', r=0.28)
        robe(fig, 'violet', 0.40, trim='bone')
        for k in range(4):
            fig.part(f'Rib.{k}', torus(0.20 - 0.015 * k, 0.012, (1.1, 0.75, 1), segs=16, ring_segs=4, arc=160), 'bone', 'Spine', (0, -0.02, fig.J['Neck'].z - 0.16 - 0.06 * k))
        pauldrons(fig, 'oldbone', 0.10)
        bell_sleeves(fig, 'violet')
    else:
        chest(fig, 'violet', r=0.28)
        robe(fig, 'shadow', 0.42, trim='bone')
        fig.part('Ribcage', sphere(0.25, (1.08, 0.78, 1.0), segs=16, rings=10), 'oldbone', 'Spine', (0, -0.03, fig.J['Neck'].z - 0.25), subsurf=1)
        for k in range(4):
            fig.part(f'Rib.{k}', torus(0.21 - 0.015 * k, 0.014, (1.1, 0.8, 1), segs=16, ring_segs=4, arc=170), 'bone', 'Spine', (0, -0.02, fig.J['Neck'].z - 0.14 - 0.06 * k))
        for side, nm in ((1, 'L'), (-1, 'R')):
            sh = fig.J[f'Shoulder.{nm}']
            fig.part(f'SkullPauldron.{nm}', sphere(0.085, (1, 0.95, 0.9)), 'bone', f'Shoulder.{nm}', sh + V(0.04 * side, -0.02, 0.07), subsurf=1)
            fig.part(f'SkullPauldronEye.{nm}', sphere(0.014), 'soul', f'Shoulder.{nm}', sh + V(0.04 * side, -0.10, 0.07))
        fig.part('BoneCrown', cone(0.105, 0.10, 0.04, segs=10), 'bone', 'Neck', (0, -0.005, hz + 0.07), smooth=False)
        for side in (1, -1):
            fig.part(f'CrownHorn.{side}', cone(0.022, 0.003, 0.16, segs=6), 'bone', 'Neck', (0.08 * side, 0.0, hz + 0.14), rot=(0, -20 * side, 0), subsurf=1)
        fig.part('Hair', sphere(0.1, (1.0, 1.05, 0.95)), 'hair', 'Neck', (0, 0.02, hz + 0.01), subsurf=1)
        bell_sleeves(fig, 'shadow')
        cape(fig, 'shadow', 1.0, 0.5)
    arms_legs(fig, boot='strap', bracer=None)
    generic_weapon(fig, weapon) if weapon in GENERIC else bone_wand(fig)
    skull(fig)


def templar(fig, tier, weapon='default'):
    # in plate he wears mail under it from head to foot: what shows between the plates (elbows, knees, hips) is
    # mail, not skin; bare-headed (no helm worn) it reads as a mail coif
    body(fig, 'chain' if tier == 'heavy' else 'skin', bulk=1.05, limb_r=1.05)
    eyes(fig)
    hz = head_z(fig)
    if tier == 'light':
        fig.part('Hair', sphere(0.104, (1.0, 1.05, 0.9)), 'blond_hair', 'Neck', (0, 0.015, hz + 0.025), subsurf=1, shaggy=0.008)
        fig.part('Beard', sphere(0.07, (1.0, 0.75, 1.1)), 'blond_hair', 'Neck', (0, -0.075, hz - 0.08), subsurf=1, shaggy=0.012)
        chest(fig, 'linen', r=0.30)
        skirt(fig, 'linen', 0.25, 0.30, 0.30)
        tabard(fig, 'tabard', 0.55, mark='royal')
        belt(fig, 'leather', 0.24)
        sleeves(fig, 'linen', 0.10, 0.2)
        arms_legs(fig, boot='leather', bracer='leather')
    elif tier == 'medium':
        fig.part('Coif', sphere(0.12, (1.0, 1.0, 1.1)), 'chain', 'Neck', (0, 0.0, hz - 0.03), subsurf=1)
        fig.part('Helm', cone(0.125, 0.115, 0.10, segs=18), 'iron', 'Neck', (0, -0.005, hz + 0.06), subsurf=1)
        fig.part('HelmTop', sphere(0.115, (1, 1, 0.4)), 'iron', 'Neck', (0, -0.005, hz + 0.11), subsurf=1)
        fig.part('NoseGuard', box((0.025, 0.02, 0.09)), 'iron', 'Neck', (0, -0.135, hz - 0.01), smooth=False)
        chest(fig, 'chain', r=0.30)
        skirt(fig, 'chain', 0.26, 0.32, 0.34)
        sleeves(fig, 'chain', 0.11, 0.22)
        tabard(fig, 'tabard', 0.60, mark='royal')
        belt(fig, 'leather', 0.25)
        arms_legs(fig, boot='leather', bracer='iron', shin='iron')
    else:
        fig.part('Helm', sphere(0.13, (1.0, 1.05, 1.15)), 'white_steel', 'Neck', (0, -0.015, hz + 0.01), subsurf=1)
        fig.part('Visor', box((0.16, 0.03, 0.022)), 'blackiron', 'Neck', (0, -0.145, hz + 0.02), smooth=False)
        fig.part('VisorCross', box((0.022, 0.03, 0.12)), 'gold', 'Neck', (0, -0.148, hz - 0.02), smooth=False)
        fig.part('Crest', box((0.025, 0.24, 0.06)), 'royal', 'Neck', (0, -0.01, hz + 0.15), subsurf=1)
        chest(fig, 'white_steel', r=0.31)
        fig.part('ChestCross.v', box((0.04, 0.02, 0.30)), 'gold', 'Spine', (0, -0.255, fig.J['Neck'].z - 0.26), smooth=False)
        fig.part('ChestCross.h', box((0.20, 0.02, 0.04)), 'gold', 'Spine', (0, -0.255, fig.J['Neck'].z - 0.18), smooth=False)
        for i, dz in enumerate((0.10, 0.03)):
            fig.part(f'Fauld.{i}', cone(0.29 + 0.015 * i, 0.275 + 0.015 * i, 0.07, segs=20), 'white_steel', 'Hips', (0, 0, fig.J['Hips'].z + dz), subsurf=1)
        tabard(fig, 'tabard', 0.50, mark='royal')
        pauldrons(fig, 'white_steel', 0.15, layers=2, trim='gold')
        cape(fig, 'royal', 1.05, 0.56)
        sleeves(fig, 'white_steel', 0.115, 0.25)       # rerebraces: plate on the upper arm, no skin between
        thighs(fig, 'white_steel', 0.15)               # cuisses wide enough to cover the thigh
        arms_legs(fig, boot='white_steel', bracer='white_steel', shin='white_steel', gloves='white_steel')
    scepter(fig) if weapon == 'scepter' else generic_weapon(fig, weapon) if weapon in GENERIC else mace(fig)
    kite_shield(fig)


def shadowblade(fig, tier, weapon='default'):
    body(fig, 'fair', bulk=0.9, limb_r=0.95, female=True)
    eyes(fig)
    hz = head_z(fig)
    chest(fig, 'shadow', r=0.27, female=True)
    sleeves(fig, 'shadow', 0.085, 0.20)
    thighs(fig, 'shadow', 0.12)
    if tier == 'light':
        hood(fig, 'shadow', peak=False, mask='shadow')
        fig.part('Wraps', cone(0.20, 0.18, 0.20, segs=16), 'rag', 'Spine', (0, 0, fig.J['Spine'].z + 0.05), subsurf=1)
        skirt(fig, 'shadow', 0.21, 0.26, 0.22)
        belt(fig, 'strap', 0.21, None)
        arms_legs(fig, boot='shadow', bracer='rag')
    elif tier == 'medium':
        hood(fig, 'shadow', peak=True, mask='blackiron')
        chest(fig, 'leather', r=0.27, z_off=0.02, female=True)
        for k in range(3):
            fig.part(f'Strap.{k}', torus(0.19, 0.013, (1.1, 0.8, 1), segs=16, ring_segs=4), 'strap', 'Spine', (0, 0, fig.J['Spine'].z + 0.10 + 0.07 * k))
        skirt(fig, 'leather', 0.22, 0.28, 0.28)
        belt(fig, 'strap', 0.21)
        pauldrons(fig, 'leather', 0.09)
        arms_legs(fig, boot='leather', bracer='blackiron', shin='leather')
    else:
        hood(fig, 'shadow', peak=True)
        fig.part('Mask', sphere(0.10, (1.0, 0.8, 1.05)), 'blackiron', 'Neck', (0, -0.04, hz - 0.01), subsurf=1)
        for side in (1, -1):
            fig.part(f'MaskSlit.{side}', box((0.035, 0.02, 0.01)), 'eye', 'Neck', (0.035 * side, -0.122, hz), smooth=False)
            fig.part(f'MaskHorn.{side}', cone(0.02, 0.003, 0.14, segs=6), 'blackiron', 'Neck', (0.075 * side, -0.02, hz + 0.10), rot=(-15, -25 * side, 0), subsurf=1)
        chest(fig, 'blackiron', r=0.27, z_off=0.02, female=True)
        skirt(fig, 'shadow', 0.23, 0.30, 0.32)
        belt(fig, 'leather', 0.22, 'gold')
        pauldrons(fig, 'blackiron', 0.10, layers=2, spike='blackiron')
        cape(fig, 'shadow', 0.95, 0.46)
        arms_legs(fig, boot='blackiron', bracer='blackiron', shin='blackiron', gloves='blackiron')
    generic_weapon(fig, weapon) if weapon in GENERIC else katar(fig, 'R')
    katar(fig, 'L')


# ---------------------------------------------------------------- stances and attacks

def hips(fwd=0.0, drop=0.0):
    return {'Hips': (0, fwd, drop)}


def anims_huntress():
    stance = {'Hips': (0, 0, -8), 'Spine': (4, 0, 6), 'Neck': (-4, 0, 0),
              'Shoulder.L': (-25, 0, 8), 'Elbow.L': (-20, 0, 0), 'Shoulder.R': (-10, 0, -8), 'Elbow.R': (-25, 0, 0),
              'Thigh.L': (-12, -5, 0), 'Knee.L': (14, 0, 0), 'Thigh.R': (10, 5, 0), 'Knee.R': (12, 0, 0)}
    aim = merge(stance, Spine=(2, 0, -25), Neck=(0, 0, 18), Shoulder_L=(-88, 0, 12), Elbow_L=(-4, 0, 0))
    draw = lambda k: merge(aim, Shoulder_R=(-80 - 8 * k, 0, -10 + 30 * k), Elbow_R=(-40 - 120 * k, 0, 0))  # noqa: E731
    attack = [stance, merge(stance, Shoulder_L=(-60, 0, 10)), aim, draw(0.4), draw(0.8), draw(1.0),
              merge(draw(1.0), Shoulder_R=(-70, 0, 35), Elbow_R=(-60, 0, 0)), merge(aim, Shoulder_R=(-40, 0, 10)), stance]
    moves = [hips(), hips(), hips(0.01), hips(0.02), hips(0.03), hips(0.03), hips(-0.01), hips(), hips()]
    return stance, attack, moves, 6


HIDE = (0, 0, -60)   # a pivot moved this far is out of the frame: the javelin once thrown


def anims_javelin():
    """The Huntress with javelins: drawn back over the shoulder, a step and an overhand throw; a fresh
    one is in her hand again as she settles."""
    stance = {'Hips': (0, 0, -8), 'Spine': (4, 0, 8), 'Neck': (-4, 0, -4),
              'Shoulder.L': (-35, 0, 12), 'Elbow.L': (-40, 0, 0), 'Shoulder.R': (-70, 0, -25), 'Elbow.R': (-95, 0, 0),
              'Thigh.L': (-12, -5, 0), 'Knee.L': (14, 0, 0), 'Thigh.R': (10, 5, 0), 'Knee.R': (12, 0, 0)}
    wind = merge(stance, Spine=(-8, 0, 28), Neck=(0, 0, -22), Shoulder_R=(-150, 0, -35), Elbow_R=(-75, 0, 0),
                 Shoulder_L=(-85, 0, 20), Elbow_L=(-10, 0, 0), Thigh_R=(18, 5, 0), Knee_R=(20, 0, 0))
    release = merge(stance, Spine=(18, 0, -18), Neck=(-10, 0, 14), Shoulder_R=(-125, 0, -10), Elbow_R=(-10, 0, 0),
                    Shoulder_L=(-30, 0, 15), Elbow_L=(-50, 0, 0), Thigh_L=(-30, -6, 0), Knee_L=(30, 0, 0))
    follow = merge(release, Spine=(26, 0, -24), Shoulder_R=(-55, 0, 5), Elbow_R=(-10, 0, 0))
    attack = [stance, blend_pose(stance, wind, 0.5), wind, wind, release, follow, follow, blend_pose(follow, stance, 0.5), stance]
    moves = [hips(), hips(0.02), hips(0.04), hips(0.04), hips(-0.06, -0.03), hips(-0.08, -0.05), hips(-0.08, -0.05), hips(-0.03), hips()]
    for i in (5, 6, 7):
        moves[i] = {**moves[i], 'Javelin': HIDE}
    return stance, attack, moves, 4


def anims_melee(cls):
    """A sword, axe or dagger in a class that doesn't normally swing one: the Templar's overhead blow,
    set on the class's own stance (its left hand keeps its orb, skull, shield or katar)."""
    stance = dict(ANIMS[cls]()[0])
    stance.update({'Shoulder.R': (-25, 0, -10), 'Elbow.R': (-60, 0, 10), 'Hand.R': (15, 0, 0)})
    if cls == 'huntress':   # no bow: the left hand comes in to guard
        stance.update({'Shoulder.L': (-35, 0, 12), 'Elbow.L': (-40, 0, 0)})
    sp = stance.get('Spine', (0, 0, 0))
    wind = merge(stance, Spine=(sp[0] - 10, 0, sp[2] + 14), Shoulder_R=(-160, 0, -5), Elbow_R=(-60, 0, 0), Hand_R=(-10, 0, 0), Neck=(-10, 0, 0))
    strike = merge(stance, Spine=(sp[0] + 20, 0, sp[2] - 14), Shoulder_R=(-55, 0, -8), Elbow_R=(-5, 0, 0), Hand_R=(45, 0, 0),
                   Thigh_L=(-32, -6, 0), Knee_L=(34, 0, 0), Neck=(-18, 0, 0))
    attack = [stance, blend_pose(stance, wind, 0.5), wind, wind, blend_pose(wind, strike, 0.5), strike, strike, blend_pose(strike, stance, 0.5), stance]
    moves = [hips(), hips(0.02), hips(0.03), hips(0.03), hips(-0.04, -0.04), hips(-0.10, -0.10), hips(-0.10, -0.10), hips(-0.04), hips()]
    return stance, attack, moves, 5


def anims_caster(orb_hand='L'):
    """Pyromancer and Gravecaller: the off-hand thrust forward, the staff or wand raised."""
    stance = {'Hips': (0, 0, -6), 'Spine': (3, 0, 4), 'Neck': (-3, 0, 0),
              'Shoulder.L': (-30, 0, 12), 'Elbow.L': (-45, 0, 0), 'Shoulder.R': (-15, 0, -8), 'Elbow.R': (-35, 0, 0),
              'Thigh.L': (-8, -4, 0), 'Knee.L': (8, 0, 0), 'Thigh.R': (6, 4, 0), 'Knee.R': (8, 0, 0)}
    gather = merge(stance, Spine=(-8, 0, 10), Shoulder_L=(-20, 0, 25), Elbow_L=(-90, 0, 0), Shoulder_R=(-70, 0, -15), Elbow_R=(-40, 0, 0), Neck=(-8, 0, 0))
    raise_ = merge(gather, Spine=(-12, 0, 14), Shoulder_R=(-140, 0, -10), Elbow_R=(-20, 0, 0), Shoulder_L=(-40, 0, 30), Elbow_L=(-100, 0, 0))
    thrust = merge(stance, Spine=(16, 0, -6), Shoulder_L=(-95, 0, 5), Elbow_L=(-5, 0, 0), Shoulder_R=(-110, 0, -10), Elbow_R=(-30, 0, 0), Neck=(-12, 0, 0),
                   Thigh_L=(-22, -5, 0), Knee_L=(24, 0, 0))
    attack = [stance, gather, raise_, raise_, thrust, thrust, blend_pose(thrust, stance, 0.5), stance]
    moves = [hips(), hips(0.02), hips(0.03), hips(0.03), hips(-0.06, -0.03), hips(-0.06, -0.03), hips(-0.02), hips()]
    return stance, attack, moves, 4


def anims_templar():
    stance = {'Hips': (0, 0, -10), 'Spine': (6, 0, 8), 'Neck': (-6, 0, 2),
              'Shoulder.L': (-55, 0, 20), 'Elbow.L': (-60, 0, 0), 'Shoulder.R': (-25, 0, -10), 'Elbow.R': (-60, 0, 10), 'Hand.R': (15, 0, 0),
              'Thigh.L': (-16, -6, 0), 'Knee.L': (20, 0, 0), 'Thigh.R': (12, 6, 0), 'Knee.R': (16, 0, 0)}
    wind = merge(stance, Spine=(-6, 0, 20), Shoulder_R=(-160, 0, -5), Elbow_R=(-60, 0, 0), Hand_R=(-10, 0, 0), Neck=(-10, 0, 0))
    strike = merge(stance, Spine=(26, 0, -8), Shoulder_R=(-55, 0, -8), Elbow_R=(-5, 0, 0), Hand_R=(45, 0, 0), Shoulder_L=(-70, 0, 15), Thigh_L=(-32, -6, 0), Knee_L=(34, 0, 0), Neck=(-18, 0, 0))
    attack = [stance, blend_pose(stance, wind, 0.5), wind, wind, blend_pose(wind, strike, 0.5), strike, strike, blend_pose(strike, stance, 0.5), stance]
    moves = [hips(), hips(0.02), hips(0.03), hips(0.03), hips(-0.04, -0.04), hips(-0.10, -0.10), hips(-0.10, -0.10), hips(-0.04), hips()]
    return stance, attack, moves, 5


def anims_shadowblade():
    stance = {'Hips': (0, 0, -12), 'Spine': (12, 0, 6), 'Neck': (-10, 0, 0),
              'Shoulder.L': (-50, 0, 15), 'Elbow.L': (-70, 0, 0), 'Shoulder.R': (-40, 0, -15), 'Elbow.R': (-80, 0, 0),
              'Thigh.L': (-26, -8, 0), 'Knee.L': (34, 0, 0), 'Thigh.R': (18, 8, 0), 'Knee.R': (30, 0, 0)}
    stab_r = merge(stance, Spine=(20, 0, -14), Shoulder_R=(-95, 0, -5), Elbow_R=(-5, 0, 0), Shoulder_L=(-40, 0, 20), Elbow_L=(-90, 0, 0))
    stab_l = merge(stance, Spine=(22, 0, 14), Shoulder_L=(-95, 0, 5), Elbow_L=(-5, 0, 0), Shoulder_R=(-40, 0, -20), Elbow_R=(-90, 0, 0))
    attack = [stance, blend_pose(stance, stab_r, 0.5), stab_r, blend_pose(stab_r, stab_l, 0.5), stab_l, blend_pose(stab_l, stance, 0.5), stance]
    moves = [hips(), hips(-0.04), hips(-0.10, -0.03), hips(-0.08), hips(-0.10, -0.03), hips(-0.04), hips()]
    return stance, attack, moves, 2


def blend_pose(a, b, t):
    return G.blend(a, b, t)


ANIMS_ALT = {('huntress', 'javelin'): anims_javelin,
             **{(c, w): (lambda c=c: anims_melee(c)) for c in ('huntress', 'pyromancer', 'gravecaller', 'shadowblade') for w in GENERIC}}
ANIMS = {'huntress': anims_huntress, 'pyromancer': anims_caster, 'gravecaller': anims_caster, 'templar': anims_templar, 'shadowblade': anims_shadowblade}
BUILD = {'huntress': huntress, 'pyromancer': pyromancer, 'gravecaller': gravecaller, 'templar': templar, 'shadowblade': shadowblade}
SHAPE = {'huntress': dict(h=1.0, sw=0.20, hw=0.115), 'pyromancer': dict(h=0.98, sw=0.20, hw=0.115), 'gravecaller': dict(h=1.03, sw=0.22, hw=0.10),
         'templar': dict(h=1.02, sw=0.25, hw=0.115), 'shadowblade': dict(h=0.97, sw=0.20, hw=0.11)}


# the weapons each class can be drawn with besides its own (rendered as <class>_<tier>_<weapon>)
VARIANTS = {'huntress': ['javelin', *GENERIC], 'pyromancer': ['rod', *GENERIC], 'gravecaller': [*GENERIC], 'templar': ['scepter', *GENERIC],
            'shadowblade': [*GENERIC]}
VARIANTS['templar'] = [w for w in VARIANTS['templar'] if w != 'mace']   # his own sheet is the mace

# pivots kept at a fixed angle against their arm's swing (shield face forward, bow and staff vertical,
# a javelin level toward the enemy): (pivot, hand, share of the arm's turn undone, base turn)
UPRIGHT_ALT = {('huntress', 'javelin'): [('Javelin', 'R', 1.0, 82)], ('pyromancer', 'rod'): [('Rod', 'R', 0.85), ('Orb', 'L', 1.0)],
               **{('huntress', w): [] for w in GENERIC}, **{('pyromancer', w): [('Orb', 'L', 1.0)] for w in GENERIC}}
UPRIGHT = {'huntress': [('Bow', 'L', 1.0)], 'pyromancer': [('Staff', 'R', 0.85), ('Orb', 'L', 1.0)], 'gravecaller': [('Skull', 'L', 1.0)],
           'templar': [('Shield', 'L', 1.0)], 'shadowblade': []}


def keep_upright(pose, cls, weapon='default'):
    out = dict(pose)
    for pivot, nm, k, *base in UPRIGHT_ALT.get((cls, weapon), UPRIGHT[cls]):
        sx = pose.get(f'Shoulder.{nm}', (0, 0, 0))[0] + pose.get(f'Elbow.{nm}', (0, 0, 0))[0] + pose.get(f'Hand.{nm}', (0, 0, 0))[0]
        out[pivot] = ((base[0] if base else 0) - sx * k, 0, 0)
    return out


def animate(fig, cls, weapon='default'):
    an = G.Animator(fig)
    stance, attack, moves, impact = ANIMS_ALT.get((cls, weapon), ANIMS[cls])()
    stance = keep_upright(stance, cls, weapon)
    attack = [keep_upright(p, cls, weapon) for p in attack]
    idle, idle_moves = [], []
    for i in range(8):
        s = math.sin(i / 8 * 2 * math.pi)
        sp = stance.get('Spine', (0, 0, 0))
        idle.append(keep_upright(merge(stance, Spine=(sp[0] + 2 * s, sp[1], sp[2]), Neck=(stance.get('Neck', (0, 0, 0))[0] - 2 * s, 0, 0)), cls, weapon))
        idle_moves.append({'Hips': (0, 0, -0.04 + 0.01 * s)})
    an.add('idle', idle, idle_moves)
    an.add('attack', attack, moves)
    G.humanoid_hit_death(an, stance)
    return an, impact


def build(cls, tier, weapon='default'):
    G.reset()
    materials()
    fig = G.Figure(joints(**SHAPE[cls]), PARENT)
    BUILD[cls](fig, tier, weapon)
    G.skin_hanging_cloth(fig)
    an, impact = animate(fig, cls, weapon)
    return fig, an, impact


def lineup(classes, tiers):
    """One front still of every class and tier, side by side (for checking the designs)."""
    import numpy as np
    out = os.path.join(G.ROOT, 'art', 'renders', 'lineup')
    os.makedirs(out, exist_ok=True)
    tiles = []
    for cls in classes:
        for tier in tiers:
            fig, an, _ = build(cls, tier)
            name = f'lineup_{cls}_{tier}'
            G.render_sprite(name, fig, an, 220, ['front'], preview=False, samples=32, anims=['idle'], px_per_m=95, anchor_frac=0.92)
            tiles.append(os.path.join(G.ROOT, 'art', 'renders', name, 'front_idle_00.png'))
            bpy.ops.wm.read_factory_settings(use_empty=True)
    imgs = [np.array(bpy.data.images.load(t).pixels[:]).reshape(220, 220, 4) for t in tiles]
    rows = []
    for c in range(len(classes)):
        rows.append(np.concatenate(imgs[c * len(tiers):(c + 1) * len(tiers)], axis=1))
    sheet = np.concatenate(rows[::-1], axis=0)
    bg = np.zeros_like(sheet)
    bg[...] = (0.06, 0.05, 0.045, 1)
    a = sheet[..., 3:]
    bg[..., :3] = bg[..., :3] * (1 - a) + sheet[..., :3] * a
    h, w = bg.shape[:2]
    img = bpy.data.images.new('lineup', w, h, alpha=True)
    img.pixels = bg.ravel()
    img.filepath_raw = os.path.join(G.ROOT, 'art', 'renders', 'heroes_lineup.png')
    img.file_format = 'PNG'
    img.save()
    print('lineup ->', img.filepath_raw)


if __name__ == '__main__':
    CLASSES = opt('class', list(BUILD))
    TIERS = opt('tier', ['light', 'medium', 'heavy'])
    FACINGS = opt('facings', ['ur', 'dl', 'front'])
    if '--lineup' in args:
        lineup(CLASSES, TIERS)
        sys.exit(0)
    WEAPONS = opt('weapon', ['default'])   # default, or a class's VARIANTS (javelin, rod, scepter); 'all' for every one
    for cls in CLASSES:
        weapons = ['default', *VARIANTS.get(cls, [])] if WEAPONS == ['all'] else [w for w in WEAPONS if w == 'default' or w in VARIANTS.get(cls, [])]
        for weapon in weapons:
            for tier in TIERS:
                fig, an, impact = build(cls, tier, weapon)
                name = f'{cls}_{tier}' if weapon == 'default' else f'{cls}_{tier}_{weapon}'
                if '--camp' in args:
                    G.render_sprite(f'{name}_camp', fig, an, 112, ['front'], preview=PREVIEW, anchor_frac=0.86, px_per_m=42, anims=['idle'],
                                    angles={'front': -10.0})
                else:
                    G.render_sprite(name, fig, an, CELL, FACINGS, preview=PREVIEW, blend_name=f'{name}.blend')
                print('impact frame', name, impact)
