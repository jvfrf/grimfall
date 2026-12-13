"""
Grimfall's cosmetic art: the loot chests (the plain one and every chest look in the Ash shop, shut and open), the camp
fire's flames (a looping strip the fire cosmetics recolour), the logs under the store's fire preview, the Ash ember
and the banners (heraldic shields with raised emblems), rendered with the game's materials and light.

blender --background --python art/blender/cosmetics.py              all of them
blender --background --python art/blender/cosmetics.py -- --only=chests,fire,ash,banners

Writes packages/client/src/cosmetics/*.png:
  chest_<look>.png, chest_<look>_open.png   200 x 180, the chest seen like the camp (look: plain or a shop id)
  fire.png                                  8 frames of 64 x 80 side by side, the flames only (looping)
  fire_logs.png                             64 x 40, the logs and stones under the store's fire
  ash.png                                   48 x 48, a glowing ember of Ash
  banner_<id>.png                           80 x 96, each banner's shield
Colours come from data/shop.json (the chests' colours and the banners' field and charge). These keep their hue
(like the orbs), so they are banded and dithered rather than reduced to the shared palette.
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Euler, Vector, box, cone, mesh_object, sphere, torus  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import ui  # noqa: E402  (grime, posterize, save)

OUT = os.path.join(G.ROOT, 'packages', 'client', 'src', 'cosmetics')
SHOP = json.load(open(os.path.join(G.ROOT, 'data', 'shop.json'), encoding='utf-8'))['cosmetics']
SS = 2  # rendered at twice the size, then scaled down for clean edges
args = G.script_args()
ONLY = next((a.split('=', 1)[1].split(',') for a in args if a.startswith('--only=')), None)


def lin(hex_or_rgb):
    """sRGB hex -> linear rgb."""
    if isinstance(hex_or_rgb, str):
        h = hex_or_rgb.lstrip('#')
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        c = list(hex_or_rgb)
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def is_metal(hex_):
    """Bands and locks read as metal unless they're bone-pale and unsaturated (the bonewood chest's bone bands)."""
    r, g, b = (int(hex_.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
    return not (min(r, g, b) > 170 and max(r, g, b) - min(r, g, b) < 50)


def shoot(name, w, h, target, px_per_m, samples=96, levels=28, dirt=0.25, elevation=None, keep=False):
    """Renders the scene with the game's isometric camera (or a straight-on one for elevation=0) at SS times
    the size, scales it down, grimes it and saves it banded (hue kept)."""
    sc = G.scene()
    for ob in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        bpy.data.objects.remove(ob, do_unlink=True)
    if elevation is None:
        G.camera(w * SS, h * SS, target, px_per_m * SS)
    else:
        cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
        sc.collection.objects.link(cam)
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = max(w, h) / px_per_m
        el = math.radians(elevation)
        cam.location = Vector(target) + Vector((0, -math.cos(el), math.sin(el))) * 20
        cam.rotation_euler = Euler((math.radians(90 - elevation), 0, 0))
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = w * SS, h * SS
    G.render_settings(samples=samples, transparent=True)
    sc.render.filter_size = 1.2
    path = os.path.join('/tmp' if os.name != 'nt' else os.environ.get('TEMP', '.'), f'grimfall_cos_{name}.png')
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h * SS, w * SS, 4)
    bpy.data.images.remove(img)
    px = np.flipud(px)
    # scale down: average SS x SS blocks, colour weighted by alpha
    a = px[..., 3:4]
    rgb = (px[..., :3] * a).reshape(h, SS, w, SS, 3).mean((1, 3))
    al = a.reshape(h, SS, w, SS, 1).mean((1, 3))
    small = np.dstack([rgb / np.maximum(al, 1e-4), al])
    small = ui.grime(small, sum(map(ord, name)), dirt) if dirt else small
    if keep:
        return small
    ui.OUT = OUT
    ui.save(name, ui.posterize(small, levels=levels, alpha_cut=0.45))


def fresh():
    G.reset()
    G.lights()


# ---------------------------------------------------------------- chests

CHEST_W, CHEST_D, BOX_H, LID_H = 0.92, 0.56, 0.44, 0.22
LOOKS = {  # plain: the chest everyone has
    'plain': {'top': '#6a4624', 'bottom': '#3a2410', 'band': '#4a4038', 'lock': '#b0904a', 'rim': '#1a0f06', 'body': 'wood'},
}
for cid, c in SHOP.items():
    if c['kind'] == 'chest':
        body = {'chest_bonewood': 'bone', 'chest_obsidian': 'stone', 'chest_reliquary': 'ivory'}.get(cid, 'wood')
        LOOKS[cid] = dict(c['colors'], body=body)


def chest_materials(look):
    L = LOOKS[look]
    kind = L['body']
    if kind == 'wood':
        G.MAT['c_top'] = G.material_mix('Lid wood', lin(L['top']), [x * 0.7 for x in lin(L['top'])], patch_scale=3.0, rough=0.75, bump=0.5, grit=0.5, scale=22)
        G.MAT['c_bottom'] = G.material_mix('Box wood', lin(L['bottom']), [x * 0.75 for x in lin(L['bottom'])], patch_scale=3.0, rough=0.8, bump=0.5, grit=0.5, scale=22)
    elif kind == 'stone':
        G.MAT['c_top'] = G.material('Obsidian', lin(L['top']), rough=0.18, grit=0.2, bump=0.15, scale=12)
        G.MAT['c_bottom'] = G.material('Obsidian dark', lin(L['bottom']), rough=0.15, grit=0.2, bump=0.15, scale=12)
    else:  # bone, ivory: pale, smooth, a little translucent
        G.MAT['c_top'] = G.material('Bone lid', lin(L['top']), rough=0.55, grit=0.45, bump=0.35, scale=30, sss=0.1)
        G.MAT['c_bottom'] = G.material('Bone box', lin(L['bottom']), rough=0.6, grit=0.5, bump=0.35, scale=30, sss=0.1)
    metal = is_metal(L['band'])
    G.MAT['c_band'] = G.material('Bands', lin(L['band']), rough=0.4 if metal else 0.6, metal=0.85 if metal else 0.0, grit=0.5, bump=0.3, scale=40)
    G.MAT['c_lock'] = G.material('Lock', lin(L['lock']), rough=0.35, metal=0.9 if is_metal(L['lock']) else 0.1, grit=0.4, bump=0.2, scale=40)
    G.MAT['c_rim'] = G.material('Rim', lin(L['rim']), rough=0.5, metal=0.6, grit=0.5, bump=0.3, scale=40)
    G.MAT['c_inside'] = G.material('Inside', (0.012, 0.008, 0.006), rough=0.9)
    G.MAT['c_glow'] = G.material('Glow', (0.4, 0.25, 0.08), rough=0.5, emit=(1.0, 0.62, 0.22), emit_strength=2.5)


def chest(look, opened):
    fresh()
    chest_materials(look)
    W, D, H, LH = CHEST_W, CHEST_D, BOX_H, LID_H
    kind = LOOKS[look]['body']
    # the box: planks (wood) or one block, a hollow so the open chest shows its inside
    if kind == 'wood':
        n = 4
        for i in range(n):
            z = H * (i + 0.5) / n
            mesh_object(f'PlankF{i}', box((W, 0.03, H / n - 0.008)), 'c_bottom', loc=(0, -D / 2 + 0.015, z), bevel=0.006, smooth=False)
            mesh_object(f'PlankB{i}', box((W, 0.03, H / n - 0.008)), 'c_bottom', loc=(0, D / 2 - 0.015, z), bevel=0.006, smooth=False)
            mesh_object(f'PlankL{i}', box((0.03, D, H / n - 0.008)), 'c_bottom', loc=(-W / 2 + 0.015, 0, z), bevel=0.006, smooth=False)
            mesh_object(f'PlankR{i}', box((0.03, D, H / n - 0.008)), 'c_bottom', loc=(W / 2 - 0.015, 0, z), bevel=0.006, smooth=False)
        mesh_object('Floor', box((W, D, 0.03)), 'c_bottom', loc=(0, 0, 0.015))
    else:
        for nm, size, loc in (('F', (W, 0.04, H), (0, -D / 2 + 0.02, H / 2)), ('B', (W, 0.04, H), (0, D / 2 - 0.02, H / 2)),
                              ('L', (0.04, D, H), (-W / 2 + 0.02, 0, H / 2)), ('R', (0.04, D, H), (W / 2 - 0.02, 0, H / 2))):
            mesh_object(f'Wall{nm}', box(size), 'c_bottom', loc=loc, bevel=0.012, smooth=False)
        mesh_object('Floor', box((W, D, 0.03)), 'c_bottom', loc=(0, 0, 0.015))
    mesh_object('Inside', box((W - 0.07, D - 0.07, 0.02)), 'c_inside', loc=(0, 0, H - 0.06))
    # rim bands around the box's top and bottom, two upright bands, corner brackets
    for z in (0.025, H - 0.02):
        for nm, size, loc in (('F', (W + 0.02, 0.012, 0.045), (0, -D / 2 - 0.004, z)), ('B', (W + 0.02, 0.012, 0.045), (0, D / 2 + 0.004, z)),
                              ('L', (0.012, D + 0.02, 0.045), (-W / 2 - 0.004, 0, z)), ('R', (0.012, D + 0.02, 0.045), (W / 2 + 0.004, 0, z))):
            mesh_object(f'Rim{nm}{z:.2f}', box(size), 'c_rim', loc=loc, bevel=0.004, smooth=False)
    for x in (-W * 0.3, W * 0.3):
        mesh_object(f'BandF{x:.2f}', box((0.06, 0.014, H)), 'c_band', loc=(x, -D / 2 - 0.006, H / 2), bevel=0.004, smooth=False)
        for z in (0.09, H * 0.5, H - 0.09):
            mesh_object(f'Rivet{x:.2f}{z:.2f}', sphere(0.011, (1, 0.6, 1), segs=8, rings=5), 'c_lock', loc=(x, -D / 2 - 0.014, z))
    for sx in (-1, 1):
        for z in (0.06, H - 0.06):
            mesh_object(f'Corner{sx}{z:.2f}', box((0.075, 0.016, 0.075)), 'c_band', loc=(sx * (W / 2 - 0.03), -D / 2 - 0.008, z), bevel=0.004, smooth=False)
    # the lock plate and its keyhole
    mesh_object('LockPlate', box((0.12, 0.02, 0.13)), 'c_lock', loc=(0, -D / 2 - 0.012, H - 0.07), bevel=0.01)
    mesh_object('Keyhole', box((0.016, 0.01, 0.04)), 'c_inside', loc=(0, -D / 2 - 0.024, H - 0.085), smooth=False)

    # the lid: a rounded top made of staves, on a hinge at the back edge
    hinge = bpy.data.objects.new('Hinge', None)
    G.scene().collection.objects.link(hinge)
    hinge.location = (0, D / 2, H)
    bpy.context.view_layer.update()  # so the lid's pieces hang on the hinge where they stand
    lid_parts = [mesh_object('Lid', half_disc(D / 2, LH, W - 0.01), 'c_top', loc=(0, 0, H), smooth=True)]
    for i in range(1, 6):  # plank seams along the lid
        am = math.pi * i / 6
        lid_parts.append(mesh_object(f'Seam{i}', box((W - 0.02, 0.008, 0.008)), 'c_inside',
                                     loc=(0, -math.cos(am) * (D / 2 + 0.001), H + math.sin(am) * (LH + 0.001))))
    for x in (-W * 0.3, W * 0.3):  # bands over the lid
        lid_parts.append(mesh_object(f'LidBand{x:.2f}', half_disc(D / 2 + 0.012, LH + 0.012, 0.062), 'c_band', loc=(x, 0, H - 0.001), smooth=True))
    for side in (-1, 1):  # iron edges on the lid's ends
        lid_parts.append(mesh_object(f'LidEdge{side}', half_disc(D / 2 + 0.008, LH + 0.008, 0.02), 'c_rim', loc=(side * (W / 2 - 0.01), 0, H - 0.001), smooth=True))
    for ob in lid_parts:
        ob.parent = hinge
        ob.matrix_parent_inverse = hinge.matrix_world.inverted()
    hasp = mesh_object('Hasp', box((0.07, 0.014, 0.1)), 'c_lock', loc=(0, -D / 2 - 0.02, H + 0.02), bevel=0.006)
    hasp.parent = hinge
    hasp.matrix_parent_inverse = hinge.matrix_world.inverted()
    if opened:
        hinge.rotation_euler = (math.radians(-78), 0, 0)
        # a warm glow from what's inside
        li = bpy.data.objects.new('Treasure', bpy.data.lights.new('Treasure', 'POINT'))
        li.data.energy = 6
        li.data.color = (1.0, 0.7, 0.35)
        li.data.shadow_soft_size = 0.2
        li.location = (0, 0, H - 0.02)
        G.scene().collection.objects.link(li)
        for i, (x, y) in enumerate(((-0.18, -0.05), (0.0, 0.04), (0.16, -0.06), (-0.06, -0.1), (0.1, 0.08))):
            mesh_object(f'Coin{i}', sphere(0.05, (1, 1, 0.3), segs=10, rings=5), 'gold', loc=(x, y, H - 0.04))
    name = f'chest_{"plain" if look == "plain" else look[len("chest_"):]}' + ('_open' if opened else '')
    shoot(name, 200, 180, (0, 0.05, 0.5), 145, samples=96, levels=30)


def half_disc(r_y, r_z, thick, segs=16):
    """A half ellipse standing up (the lid's end), thick along x."""
    import bmesh
    bm = bmesh.new()
    pts = [(math.cos(math.pi * i / segs) * r_y, math.sin(math.pi * i / segs) * r_z) for i in range(segs + 1)]
    for x in (-thick / 2, thick / 2):
        for y, z in pts:
            bm.verts.new((x, -y, z))
    bm.verts.ensure_lookup_table()
    n = len(pts)
    bm.faces.new([bm.verts[i] for i in range(n)])
    bm.faces.new([bm.verts[n + i] for i in reversed(range(n))])
    for i in range(n - 1):
        bm.faces.new([bm.verts[i], bm.verts[i + 1], bm.verts[n + i + 1], bm.verts[n + i]])
    bm.faces.new([bm.verts[n - 1], bm.verts[0], bm.verts[n], bm.verts[2 * n - 1]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------- fire

FRAMES = 8


def flame_material(name, core, mid, edge, strength):
    """An emissive flame: white-yellow at the core fading to red at the edge and to nothing at the tips."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')  # colour by height
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*core, 1)
    els[1].position, els[1].color = 0.75, (*edge, 1)
    e = els.new(0.35)
    e.color = (*mid, 1)
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    fade = nt.nodes.new('ShaderNodeValToRGB')  # transparent towards the tip
    fade.color_ramp.elements[0].position, fade.color_ramp.elements[0].color = 0.55, (1, 1, 1, 1)
    fade.color_ramp.elements[1].position, fade.color_ramp.elements[1].color = 1.0, (0, 0, 0, 1)
    nt.links.new(sep.outputs['Z'], fade.inputs['Fac'])
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = strength
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(fade.outputs['Color'], mix.inputs['Fac'])
    nt.links.new(tr.outputs['BSDF'], mix.inputs[1])
    nt.links.new(em.outputs['Emission'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    return m


def tongue(r, h, segs=14, rings=14):
    """A flame tongue: a teardrop drawn up into a point."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts:
        z = v.co.z  # -1..1
        t = (z + 1) / 2
        k = (1 - t) ** 0.7 * (0.35 + 0.65 * math.sin(math.pi * min(1, t * 1.4)))
        v.co.x *= r * max(0.02, k + 0.15 * (1 - t))
        v.co.y *= r * max(0.02, k + 0.15 * (1 - t))
        v.co.z = t * h
    return bm


def fire_frames():
    """8 looping frames of flames: each tongue sways and breathes on its own period, which divides 8."""
    strip = []
    tongues = [  # x, y, radius, height, phase, sway
        (0.0, 0.0, 0.11, 0.48, 0.0, 0.03), (-0.08, 0.03, 0.07, 0.32, 0.3, 0.04), (0.08, -0.02, 0.07, 0.34, 0.6, 0.04),
        (-0.03, -0.06, 0.06, 0.26, 0.15, 0.05), (0.04, 0.06, 0.055, 0.28, 0.8, 0.05), (0.0, 0.0, 0.05, 0.6, 0.45, 0.02),
    ]
    for f in range(FRAMES):
        fresh()
        for ob in [o for o in bpy.data.objects if o.type == 'LIGHT']:
            bpy.data.objects.remove(ob, do_unlink=True)
        outer = flame_material('Flame', (1.0, 0.62, 0.18), (0.95, 0.28, 0.03), (0.45, 0.04, 0.0), 1.6)
        inner = flame_material('Core', (1.0, 0.88, 0.55), (1.0, 0.6, 0.15), (0.9, 0.3, 0.03), 2.6)
        G.MAT['flame'], G.MAT['core'] = outer, inner
        t = f / FRAMES * 2 * math.pi
        for i, (x, y, r, h, ph, sway) in enumerate(tongues):
            breathe = 1 + 0.18 * math.sin(t * (1 + i % 2) + ph * 6.28)
            lean = sway * math.sin(t * (2 if i % 3 else 1) + ph * 6.28)
            ob = mesh_object(f'Tongue{i}', tongue(r, h * breathe), 'flame', loc=(x, y, 0), rot=(0, math.degrees(lean * 3), 0))
            if i in (0, 5):
                mesh_object(f'Core{i}', tongue(r * 0.5, h * 0.55 * breathe), 'core', loc=(x, y - 0.03, 0), rot=(0, math.degrees(lean * 3), 0))
        strip.append(shoot(f'fire_{f}', 64, 80, (0, 0, 0.3), 140, samples=48, dirt=0, keep=True))
    frames = np.concatenate(strip, axis=1)
    ui.OUT = OUT
    ui.save('fire', ui.posterize(frames, levels=28, alpha_cut=0.3))


def fire_logs():
    fresh()
    G.MAT['log'] = G.material_mix('Charred log', (0.06, 0.035, 0.02), (0.015, 0.01, 0.008), patch_scale=4, rough=0.9, scale=30)
    G.MAT['ember'] = G.material('Embers', (0.1, 0.02, 0.0), rough=0.8, emit=(1.0, 0.3, 0.05), emit_strength=3.0)
    for i, a in enumerate((20, 80, 140, 200, 260, 320)):
        r = math.radians(a)
        mesh_object(f'Stone{i}', sphere(0.05, (1.3, 1, 0.8), segs=8, rings=6), 'stone', loc=(math.cos(r) * 0.2, math.sin(r) * 0.16, 0.03))
    for i, (a, tilt) in enumerate(((15, 12), (95, 10), (170, 14), (250, 11))):
        r = math.radians(a)
        mesh_object(f'Log{i}', cone(0.03, 0.026, 0.34, segs=8), 'log', loc=(math.cos(r) * 0.04, math.sin(r) * 0.04, 0.06),
                    rot=(90 - tilt, 0, a + 90), bevel=0.004)
    mesh_object('Embers', sphere(0.1, (1.2, 1, 0.25), segs=10, rings=6), 'ember', loc=(0, 0, 0.02))
    shoot('fire_logs', 64, 40, (0, 0, 0.05), 140, samples=64, levels=26)


# ---------------------------------------------------------------- Ash

def ash_icon():
    """A lump of Ash: charcoal cracked open on a living ember."""
    fresh()
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.2)
    rng = np.random.default_rng(7)
    for v in bm.verts:
        n = 1 + 0.12 * math.sin(v.co.x * 31 + 1) * math.cos(v.co.y * 27) + 0.06 * rng.standard_normal()
        v.co *= n
        v.co.z *= 0.8
    m = bpy.data.materials.new('Ash ember')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.09, 0.075, 0.065, 1)
    bsdf.inputs['Roughness'].default_value = 0.8
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 3.2
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.0, (1.0, 0.38, 0.06, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.035, (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 4.0
    G.MAT['ashstone'] = m
    mesh_object('Ash', bm, 'ashstone', loc=(0, 0, 0.16), rot=(15, -10, 40))
    li = bpy.data.objects.new('Under', bpy.data.lights.new('Under', 'POINT'))
    li.data.energy = 6
    li.data.color = (1.0, 0.5, 0.15)
    li.location = (0.05, -0.25, 0.02)
    G.scene().collection.objects.link(li)
    shoot('ash', 48, 48, (0, 0, 0.16), 82, samples=96, levels=30, dirt=0.1)


# ---------------------------------------------------------------- banners

SHIELD = 'M3 3h34v20c0 13-9 19-17 23C12 42 3 36 3 23z'
SIGNS = {}
_src = open(os.path.join(G.ROOT, 'packages', 'client', 'src', 'cosmetics.ts'), encoding='utf-8').read()
for k, v in re.findall(r"^\s+(\w+): '(<[^']+)',$", _src, re.M):
    SIGNS[k] = v


def svg_curves(markup, name):
    """Imports SVG markup (in the banners' 40 x 48 viewBox) as curves; returns the new curve objects."""
    path = os.path.join('/tmp' if os.name != 'nt' else os.environ.get('TEMP', '.'), f'grimfall_{name}.svg')
    with open(path, 'w') as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 48" width="40" height="48">{markup}</svg>')
    before = set(bpy.data.objects)
    import addon_utils
    addon_utils.enable('io_curve_svg', default_set=True)
    bpy.ops.import_curve.svg(filepath=path)
    return [o for o in bpy.data.objects if o not in before and o.type == 'CURVE']


def banner(cid):
    b = SHOP[cid]['banner']
    fresh()
    field = G.material_mix('Field', lin(b['field']), [x * 0.7 for x in lin(b['field'])], patch_scale=2.5, rough=0.7, bump=0.35, grit=0.5, scale=40)
    pale = sum(int(b['charge'].lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) / 3
    charge = G.material('Charge', lin(b['charge']), rough=0.35, metal=0.85 if pale > 60 else 0.3, grit=0.4, bump=0.2, scale=60)
    rim = G.material('Rim', lin('#3a3430'), rough=0.4, metal=0.85, grit=0.5, bump=0.3, scale=60)
    # the shield, its iron rim, and the emblem raised from it. The importer's units vary, so measure one SVG
    # unit (the shield is 34 units wide) and size every depth in those units.
    import mathutils
    shield = svg_curves(f'<path d="{SHIELD}"/>', f'{cid}_shield')
    pts = [ob.matrix_world @ mathutils.Vector(c) for ob in shield for c in ob.bound_box]
    u = (max(p.x for p in pts) - min(p.x for p in pts)) / 34

    def dress(objs, mat, extrude=0.0, bevel=0.0, z=0.0, fill=True):
        for ob in objs:
            if not fill:
                ob.data.dimensions = '3D'
                ob.data.fill_mode = 'FULL'
            ob.data.extrude = extrude * u
            ob.data.bevel_depth = bevel * u
            ob.data.materials.clear()
            ob.data.materials.append(mat)
            ob.location.z += z * u

    dress(shield, field, extrude=0.8)
    dress(svg_curves(f'<path d="{SHIELD}" fill="none"/>', f'{cid}_rim'), rim, bevel=0.9, z=0.8, fill=False)
    dress(svg_curves('<path d="M5.5 5.5h29v17.5c0 11-7.6 16.2-14.5 19.6C13.1 39.2 5.5 34 5.5 23z" fill="none"/>', f'{cid}_line'),
          charge, bevel=0.22, z=0.8, fill=False)
    sign = SIGNS.get(b['sign'], '').replace('fill="FIELD"', 'class="hole"')
    # holes (the skull's eyes, the moon's bite) are the field showing through: raised a little above the emblem
    holes = re.findall(r'<[^>]*class="hole"[^>]*/>', sign)
    solid = sign
    for h in holes:
        solid = solid.replace(h, '')
    dress(svg_curves(solid, f'{cid}_sign'), charge, extrude=0.45, bevel=0.15, z=1.2)
    if holes:
        dress(svg_curves(''.join(h.replace(' class="hole"', '') for h in holes), f'{cid}_holes'), field, extrude=0.5, z=1.7)
    group = [o for o in bpy.data.objects if o.type == 'CURVE']
    pts = [ob.matrix_world @ mathutils.Vector(c) for ob in group for c in ob.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    centre = (lo + hi) / 2
    size = max((hi.x - lo.x) * 96 / 80, hi.y - lo.y)
    # seen straight on from the front, lit from the upper left
    for ob in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        bpy.data.objects.remove(ob, do_unlink=True)
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    G.scene().collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size * 1.06
    cam.location = (centre.x, centre.y, hi.z + 1)
    cam.data.clip_start = 0.001
    cam.rotation_euler = (0, 0, 0)
    cam.data.clip_end = 10
    G.scene().camera = cam
    key = bpy.data.objects['Key']
    key.rotation_euler = Euler((math.radians(35), math.radians(-30), 0))
    key.data.energy = 3.0
    bpy.data.objects['Rim'].data.energy = 0.0
    sc = G.scene()
    G.render_settings(samples=96, transparent=True)
    sc.render.resolution_x, sc.render.resolution_y = 80 * SS, 96 * SS
    sc.render.filter_size = 1.2
    path = os.path.join('/tmp', f'grimfall_cos_{cid}.png')
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.flipud(np.array(img.pixels[:], dtype=np.float32).reshape(96 * SS, 80 * SS, 4))
    bpy.data.images.remove(img)
    a = px[..., 3:4]
    rgb = (px[..., :3] * a).reshape(96, SS, 80, SS, 3).mean((1, 3))
    al = a.reshape(96, SS, 80, SS, 1).mean((1, 3))
    small = ui.grime(np.dstack([rgb / np.maximum(al, 1e-4), al]), sum(map(ord, cid)), 0.25)
    ui.OUT = OUT
    ui.save(cid, ui.posterize(small, levels=30, alpha_cut=0.45))


def main():
    jobs = ONLY or ['chests', 'fire', 'ash', 'banners']
    if 'chests' in jobs:
        for look in LOOKS:
            for opened in (False, True):
                chest(look, opened)
    if 'fire' in jobs:
        fire_frames()
        fire_logs()
    if 'ash' in jobs:
        ash_icon()
    if 'banners' in jobs:
        for cid, c in SHOP.items():
            if c['kind'] == 'banner':
                banner(cid)


main()
