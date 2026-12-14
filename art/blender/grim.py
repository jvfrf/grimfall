"""
Grimfall's Blender style kit: everything every sprite and backdrop shares, so they all match.

- One camera: orthographic, looking down 30 degrees (a 2:1 isometric floor), 34 px per metre.
- One light rig: a warm torch-like key from the upper left of the screen, a weak cool fill, a hard rim.
- One family of gritty materials (noise-varied colour and bump), rendered with Cycles at final size
  with soft edges; tools/sprites/pack.mjs then maps everything to the shared 256-colour palette.
- Figures are jointed: empties ("pivots") with world-aligned axes at each joint. Animation rotates
  the pivots. Flesh is one metaball body bent by an armature that follows the pivots; armour, bone
  and weapons hang on the pivots rigidly.

Model scripts (reaver.py, monsters.py, backdrops.py) import this module. Run them with Blender 5.x
(`blender --background --python art/blender/<script>.py -- [options]`) or with the bpy module.
"""
import json
import math
import os
import sys

import bpy  # first: with the bpy module, bmesh and mathutils come with it
import bmesh
from mathutils import Euler, Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PX_PER_M = 34
ELEVATION = 30
# The model faces -Y at 0 degrees. ur faces screen up-right (the player's side), dl faces screen
# down-left (the opponent's side), front faces the camera (menus).
FACING_DEG = {'ur': 128.7, 'dl': -51.3, 'front': 0.0}


def script_args():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]


# ---------------------------------------------------------------- scene

def reset():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.metaballs,
                 bpy.data.armatures, bpy.data.textures, bpy.data.curves):
        for block in list(coll):
            coll.remove(block)
    _world.clear()
    MAT.clear()
    _make_materials()


def scene():
    return bpy.context.scene


# ---------------------------------------------------------------- materials

def material(name, color, rough=0.6, metal=0.0, grit=0.35, bump=0.25, scale=40.0, sss=0.0, emit=None, emit_strength=0.0):
    """Principled BSDF with a noise-driven colour variation and bump: the soft, gritty D2 surface."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 8
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    dark = [c * (1 - grit) for c in color]
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].color = (*color, 1)
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if sss:
        bsdf.inputs['Subsurface Weight'].default_value = sss
    if emit:
        bsdf.inputs['Emission Color'].default_value = (*emit, 1)
        bsdf.inputs['Emission Strength'].default_value = emit_strength
    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = bump
    nt.links.new(noise.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def material_mix(name, color_a, color_b, patch_scale=0.35, rough=0.85, bump=0.6, grit=0.5, scale=10.0, vary=0.0):
    """Two colours blended in large organic patches (mud and grass), with fine grit on top.
    vary > 0 also shifts each object's brightness at random (flagstones that aren't all alike)."""
    m = material(name, color_a, rough=rough, grit=grit, bump=bump, scale=scale)
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    ramp = [n for n in nt.nodes if n.type == 'VALTORGB'][0]
    patches = nt.nodes.new('ShaderNodeTexNoise')
    patches.inputs['Scale'].default_value = patch_scale
    patches.inputs['Detail'].default_value = 4
    pr = nt.nodes.new('ShaderNodeValToRGB')
    pr.color_ramp.elements[0].position = 0.45
    pr.color_ramp.elements[1].position = 0.6
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    tint = nt.nodes.new('ShaderNodeMix')
    tint.data_type = 'RGBA'
    tint.blend_type = 'MULTIPLY'
    tint.inputs['Factor'].default_value = 1.0
    tint.inputs[7].default_value = (*color_b, 1)
    nt.links.new(patches.outputs['Fac'], pr.inputs['Fac'])
    nt.links.new(pr.outputs['Color'], mix.inputs['Factor'])
    nt.links.new(ramp.outputs['Color'], mix.inputs[6])
    # colour b keeps the same grit: the grit ramp divided back to grey, tinted by b
    grey = nt.nodes.new('ShaderNodeRGBToBW')
    nt.links.new(ramp.outputs['Color'], grey.inputs['Color'])
    scale_b = nt.nodes.new('ShaderNodeMath')
    scale_b.operation = 'DIVIDE'
    nt.links.new(grey.outputs['Val'], scale_b.inputs[0])
    scale_b.inputs[1].default_value = max(1e-3, sum(color_a) / 3)
    nt.links.new(scale_b.outputs['Value'], tint.inputs[6])
    nt.links.new(tint.outputs[2], mix.inputs[7])
    out = mix.outputs[2]
    if vary:
        info = nt.nodes.new('ShaderNodeObjectInfo')
        rng = nt.nodes.new('ShaderNodeMapRange')
        rng.inputs['To Min'].default_value = 1 - vary
        rng.inputs['To Max'].default_value = 1 + vary
        nt.links.new(info.outputs['Random'], rng.inputs['Value'])
        mul = nt.nodes.new('ShaderNodeMix')
        mul.data_type = 'RGBA'
        mul.blend_type = 'MULTIPLY'
        mul.inputs['Factor'].default_value = 1.0
        comb = nt.nodes.new('ShaderNodeCombineColor')
        for k in ('Red', 'Green', 'Blue'):
            nt.links.new(rng.outputs['Result'], comb.inputs[k])
        nt.links.new(out, mul.inputs[6])
        nt.links.new(comb.outputs['Color'], mul.inputs[7])
        out = mul.outputs[2]
    nt.links.new(out, bsdf.inputs['Base Color'])
    return m


MAT = {}


def _make_materials():
    M = MAT
    # flesh
    M['skin'] = material('Skin', (0.21, 0.115, 0.07), rough=0.5, grit=0.3, bump=0.2, scale=60, sss=0.05)
    M['ghoul'] = material('Ghoul skin', (0.13, 0.13, 0.10), rough=0.55, grit=0.45, bump=0.45, scale=70)
    M['runt'] = material('Runt skin', (0.16, 0.10, 0.08), rough=0.55, grit=0.45, bump=0.45, scale=70)
    M['blight'] = material('Blighted flesh', (0.17, 0.16, 0.09), rough=0.45, grit=0.5, bump=0.6, scale=35, sss=0.05)
    M['sore'] = material('Sores', (0.25, 0.08, 0.05), rough=0.3, grit=0.5, bump=0.8, scale=90)
    M['ratfur'] = material('Rat fur', (0.10, 0.085, 0.07), rough=0.95, grit=0.6, bump=1.0, scale=160)
    M['ratskin'] = material('Rat skin', (0.22, 0.12, 0.11), rough=0.5, grit=0.3, bump=0.3, scale=60)
    M['bone'] = material('Bone', (0.42, 0.38, 0.30), rough=0.65, grit=0.45, bump=0.5, scale=45)
    M['oldbone'] = material('Old bone', (0.30, 0.27, 0.20), rough=0.75, grit=0.55, bump=0.6, scale=45)
    M['hair'] = material('Hair', (0.05, 0.035, 0.025), rough=0.8, grit=0.4, bump=0.5, scale=150)
    M['claw'] = material('Claw', (0.08, 0.07, 0.06), rough=0.35, grit=0.3, scale=40)
    # leather, cloth, wood
    M['leather'] = material('Leather', (0.13, 0.075, 0.04), rough=0.7, grit=0.45, bump=0.35)
    M['strap'] = material('Strap', (0.07, 0.045, 0.03), rough=0.65, grit=0.3)
    M['fur'] = material('Fur', (0.22, 0.18, 0.13), rough=0.95, grit=0.6, bump=0.9, scale=120)
    M['cloth'] = material('Cloth', (0.18, 0.05, 0.04), rough=0.9, grit=0.45, bump=0.3, scale=70)
    M['rag'] = material('Rags', (0.10, 0.09, 0.07), rough=0.95, grit=0.55, bump=0.5, scale=60)
    M['royal'] = material('Royal cloth', (0.20, 0.03, 0.03), rough=0.8, grit=0.4, bump=0.3, scale=70)
    M['wood'] = material('Wood', (0.16, 0.09, 0.05), rough=0.7, grit=0.5, bump=0.2, scale=25)
    # metal
    M['iron'] = material('Iron', (0.34, 0.33, 0.31), rough=0.55, metal=0.75, grit=0.55, bump=0.3, scale=30)
    M['steel'] = material('Steel plate', (0.55, 0.54, 0.52), rough=0.42, metal=0.8, grit=0.35, bump=0.15, scale=20)
    M['chain'] = material('Chain mail', (0.38, 0.37, 0.35), rough=0.6, metal=0.7, grit=0.75, bump=1.0, scale=260)
    M['rust'] = material('Rusted iron', (0.24, 0.14, 0.08), rough=0.7, metal=0.5, grit=0.5, bump=0.4, scale=50)
    M['gold'] = material('Old gold', (0.45, 0.32, 0.12), rough=0.4, metal=0.9, grit=0.45, bump=0.2, scale=30)
    M['blackiron'] = material('Black iron', (0.17, 0.17, 0.18), rough=0.5, metal=0.8, grit=0.4, bump=0.25, scale=30)
    # glows
    M['eye'] = material('Eye', (0.9, 0.5, 0.2), rough=0.3, emit=(1.0, 0.45, 0.1), emit_strength=3.0)
    M['soul'] = material('Soul fire', (0.3, 0.9, 0.4), rough=0.3, emit=(0.35, 1.0, 0.3), emit_strength=6.0)
    M['frost'] = material('Frost glow', (0.5, 0.8, 1.0), rough=0.3, emit=(0.45, 0.75, 1.0), emit_strength=5.0)
    M['ember'] = material('Ember', (1.0, 0.4, 0.1), rough=0.3, emit=(1.0, 0.35, 0.08), emit_strength=8.0)
    M['poison'] = material('Poison', (0.25, 0.5, 0.1), rough=0.2, emit=(0.4, 0.9, 0.15), emit_strength=2.5)
    # ground
    M['mud'] = material_mix('Mud', (0.055, 0.045, 0.035), (0.10, 0.095, 0.05), patch_scale=0.25, scale=9)
    M['grass'] = material('Dead grass', (0.13, 0.12, 0.06), rough=0.9, grit=0.55, bump=0.5, scale=30)
    M['stone'] = material_mix('Stone', (0.11, 0.10, 0.095), (0.07, 0.08, 0.06), patch_scale=0.6, rough=0.8, scale=12, vary=0.35)
    M['darkstone'] = material_mix('Dark stone', (0.06, 0.06, 0.065), (0.05, 0.06, 0.04), patch_scale=0.5, rough=0.8, scale=12, vary=0.35)
    M['moss'] = material('Moss', (0.08, 0.10, 0.05), rough=0.95, grit=0.5, bump=0.6, scale=40)
    M['water'] = material('Black water', (0.01, 0.012, 0.014), rough=0.12, grit=0.2, bump=0.05, scale=5)
    # camp
    M['canvas'] = material_mix('Canvas', (0.20, 0.165, 0.11), (0.13, 0.11, 0.08), patch_scale=1.5, rough=0.9, grit=0.5, bump=0.5, scale=60)
    M['robe'] = material('Seer robe', (0.07, 0.06, 0.14), rough=0.85, grit=0.4, bump=0.35, scale=70)
    M['crimson'] = material('Crimson coat', (0.17, 0.03, 0.045), rough=0.8, grit=0.4, bump=0.3, scale=70)
    M['linen'] = material('Linen', (0.36, 0.32, 0.25), rough=0.9, grit=0.35, bump=0.3, scale=70)
    M['apron'] = material('Apron', (0.12, 0.08, 0.05), rough=0.85, grit=0.45, bump=0.3, scale=60)
    M['brass'] = material('Brass', (0.45, 0.33, 0.14), rough=0.35, metal=0.9, grit=0.35, bump=0.15, scale=30)
    M['paper'] = material('Paper', (0.55, 0.50, 0.38), rough=0.9, grit=0.25, bump=0.1, scale=80)
    M['dirt'] = material_mix('Dirt path', (0.09, 0.07, 0.05), (0.07, 0.065, 0.04), patch_scale=0.4, scale=14)
    M['carpet'] = material_mix('Throne carpet', (0.09, 0.012, 0.015), (0.05, 0.03, 0.02), patch_scale=0.8, rough=0.95, grit=0.5, bump=0.4, scale=90)


# ---------------------------------------------------------------- meshes

def box(size, taper=(1.0, 1.0)):
    """A box (x, y, z sizes) whose top is scaled by taper=(x, y) relative to its bottom."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if v.co.z > 0:
            v.co.x *= taper[0]
            v.co.y *= taper[1]
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    return bm


def sphere(r, scale=(1, 1, 1), segs=16, rings=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    return bm


def half_sphere(r, scale=(1, 1, 1), segs=16, rings=10):
    """The top half of a sphere (helmets, pauldrons)."""
    bm = sphere(r, scale, segs, rings)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    return bm


def limb(length, r_top, r_bottom, segs=16):
    """A tapered cylinder hanging down from the origin (top at 0, bottom at -length). Don't subdivide
    it: subdivision pulls a capped cylinder well inside its radius."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r_bottom, radius2=r_top, depth=length)
    for v in bm.verts:
        v.co.z -= length / 2
    return bm


def cone(r1, r2, depth, segs=10):
    """A cone or tube centred on the origin, r1 at the bottom, r2 at the top."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=depth)
    return bm


def torus(r_major, r_minor, scale=(1, 1, 1), segs=16, ring_segs=6, arc=360.0):
    """A ring in the XY plane (ribs, belts, crowns); arc < 360 leaves it open at the back (+Y)."""
    bm = bmesh.new()
    rings = []
    n = segs if arc >= 360 else segs + 1
    for i in range(n):
        a = math.radians(-90 - arc / 2 + arc * i / segs)
        centre = Vector((math.cos(a) * r_major, math.sin(a) * r_major, 0))
        out = Vector((math.cos(a), math.sin(a), 0))
        ring = []
        for j in range(ring_segs):
            b = 2 * math.pi * j / ring_segs
            p = centre + out * math.cos(b) * r_minor + Vector((0, 0, math.sin(b) * r_minor))
            ring.append(bm.verts.new((p.x * scale[0], p.y * scale[1], p.z * scale[2])))
        rings.append(ring)
    count = segs if arc >= 360 else segs
    for i in range(count):
        a, b = rings[i], rings[(i + 1) % len(rings)]
        for j in range(ring_segs):
            bm.faces.new((a[j], a[(j + 1) % ring_segs], b[(j + 1) % ring_segs], b[j]))
    return bm


def tube(points, r, segs=8, r_end=None):
    """A tube through a list of points (bows, tails, chains), radius r tapering to r_end."""
    pts = [Vector(p) for p in points]
    r_end = r if r_end is None else r_end
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(t)
        rad = r + (r_end - r) * i / max(1, len(pts) - 1)
        rings.append([bm.verts.new(p + (side * math.cos(a) + up * math.sin(a)) * rad)
                      for a in (2 * math.pi * k / segs for k in range(segs))])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return bm


def slab(points, thickness):
    """A flat polygon (points in the XZ plane at y=0... given as (x, y, z)) extruded along X by thickness."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new(p) for p in points])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.x += thickness
    for v in bm.verts:
        v.co.x -= thickness / 2
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def shag(ob, strength, size=0.03):
    """Shaggy displacement for fur, hair and rags."""
    tex = bpy.data.textures.new(ob.name + 'Shag', 'CLOUDS')
    tex.noise_scale = size
    d = ob.modifiers.new('shag', 'DISPLACE')
    d.texture = tex
    d.strength = strength
    d.mid_level = 0.5
    return ob


def mesh_object(name, bm, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, subsurf=0, bevel=0.0, scale=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    scene().collection.objects.link(ob)
    me.materials.append(MAT[mat])
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    if scale:
        ob.scale = scale
    if parent is not None:
        ob.parent = parent
        ob.location = Vector(loc) - world_of(parent)
    else:
        ob.location = loc
    if bevel:
        mod = ob.modifiers.new('bevel', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
    if subsurf:
        mod = ob.modifiers.new('subsurf', 'SUBSURF')
        mod.levels = subsurf
        mod.render_levels = subsurf
    return ob


def bone_between(name, a, b, r, mat, parent, knob=1.6, segs=8):
    """A long bone from a to b with knobby ends, hung on a pivot."""
    a, b = Vector(a), Vector(b)
    d = b - a
    length = d.length
    bm = cone(r * 0.8, r * 0.8, length, segs)
    for v in bm.verts:
        v.co.z += length / 2
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=6, radius=r * knob)
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=6, radius=r * knob, matrix=Matrix.Translation((0, 0, length)))
    ob = mesh_object(name, bm, mat, parent, a, subsurf=1)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return ob


# ---------------------------------------------------------------- figures

_world = {}


def world_of(ob):
    return _world[ob.name]


class Figure:
    """A jointed figure: pivots at the joints (world-aligned axes), a 'Facing' root to turn it."""

    def __init__(self, joints, parents):
        self.J = {k: Vector(v) for k, v in joints.items()}
        self.facing = self._pivot('Facing', (0, 0, 0), None)
        self.P = {'Facing': self.facing}
        self.grip = {}                # pivot -> fixed (x, y, z) turn in degrees, used when a pose leaves it out
        for name in joints:           # parents must come before children in `joints`
            parent = parents[name]
            self.P[name] = self._pivot(name, joints[name], self.P[parent])

    def _pivot(self, name, loc, parent):
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.06
        scene().collection.objects.link(e)
        if parent is not None:
            e.parent = parent
            e.location = Vector(loc) - world_of(parent)
        else:
            e.location = loc
        e.rotation_mode = 'XYZ'
        _world[name] = Vector(loc)
        e['rest_loc'] = list(e.location)
        return e

    def add_pivot(self, name, loc, parent):
        self.items = getattr(self, 'items', []) + [name]     # held things (weapons, shields): see ground_items
        self.P[name] = self._pivot(name, loc, self.P[parent])
        self.J[name] = Vector(loc)
        return self.P[name]

    def part(self, name, bm, mat, on, loc, rot=(0, 0, 0), smooth=True, subsurf=0, bevel=0.0, shaggy=0.0, scale=None):
        ob = mesh_object(name, bm, mat, self.P[on], loc, rot, smooth, subsurf, bevel, scale)
        if shaggy:
            shag(ob, shaggy)
        return ob

    def bone(self, name, a, b, r, mat, on, knob=1.6):
        return bone_between(name, a, b, r, mat, self.P[on], knob)

    def flesh(self, balls, segments, mat, resolution=0.022, ball_scale=1.75):
        """One smooth body from metaballs, bent by an armature whose bones follow the pivots.

        balls: list of (centre, radius, (sx, sy, sz)) in metres; segments: {pivot: (a, b)} that
        the body's skin weights are measured against (the nearest two win)."""
        mb_data = bpy.data.metaballs.new('BodyBalls')
        mb_data.resolution = resolution
        mb_data.render_resolution = resolution
        mb_data.threshold = 0.6
        mb = bpy.data.objects.new('BodyBalls', mb_data)
        scene().collection.objects.link(mb)
        for centre, r, sc in balls:
            el = mb_data.elements.new()
            el.type = 'ELLIPSOID'
            el.co = centre
            el.radius = r * ball_scale
            el.size_x, el.size_y, el.size_z = sc
            el.stiffness = 2.0
        depsgraph = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(mb.evaluated_get(depsgraph))
        me.name = 'Body'
        bpy.data.objects.remove(mb, do_unlink=True)
        body = bpy.data.objects.new('Body', me)
        scene().collection.objects.link(body)
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(MAT[mat])

        arm_data = bpy.data.armatures.new('Rig')
        rig = bpy.data.objects.new('Rig', arm_data)
        scene().collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        for name, (a, b) in segments.items():
            bone = arm_data.edit_bones.new(name)
            bone.head, bone.tail = Vector(a), Vector(b)
        bpy.ops.object.mode_set(mode='OBJECT')
        for name in segments:
            con = rig.pose.bones[name].constraints.new('CHILD_OF')
            con.target = self.P[name]
            con.inverse_matrix = Matrix.Translation(self.J[name]).inverted()

        groups = {name: body.vertex_groups.new(name=name) for name in segments}
        segs = [(name, Vector(a), Vector(b)) for name, (a, b) in segments.items()]
        for v in me.vertices:
            d = sorted((_seg_dist(v.co, a, b), name) for name, a, b in segs)[:2]
            w = [1 / max(dist, 0.01) ** 5 for dist, _ in d]
            total = sum(w)
            for (dist, name), wi in zip(d, w):
                if wi / total > 0.02:
                    groups[name].add([v.index], wi / total, 'REPLACE')
        mod = body.modifiers.new('Rig', 'ARMATURE')
        mod.object = rig
        self.rig = rig
        self.segments = {name: (Vector(a), Vector(b)) for name, (a, b) in segments.items()}
        return body

    def skin_cloth(self, pattern, segments, piece):
        """Cloth that hangs (robes, skirts, tabards, capes) bends with the legs instead of staying a rigid shape:
        each matching object is taken off its pivot and skinned to the rig, every vertex weighted to the nearest two
        of `segments` like the body. Before 2026-12-13 robes were rigid cones (knees came through them in a lunge,
        a dead caster lay inside a hollow cone) and capes stuck straight out from a corpse's back.
        `piece` is the layered piece the object belongs to (art/blender/pieces.py reads it)."""
        import re
        segs = [(n, *self.segments[n]) for n in segments if n in self.segments]
        bpy.context.view_layer.update()      # world matrices of parts just made are stale until this
        for ob in [o for o in bpy.data.objects if o.type == 'MESH' and re.match(pattern, o.name) and o.parent is not None]:
            mw = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = mw
            groups = {n: ob.vertex_groups.new(name=n) for n, _, _ in segs}
            for v in ob.data.vertices:
                p = mw @ v.co
                d = sorted((_seg_dist(p, a, b), n) for n, a, b in segs)[:2]
                w = [1 / max(dist, 0.02) ** 4 for dist, _ in d]
                total = sum(w)
                for (dist, n), wi in zip(d, w):
                    groups[n].add([v.index], wi / total, 'REPLACE')
            mod = ob.modifiers.new('Rig', 'ARMATURE')
            mod.object = self.rig
            ob.modifiers.move(len(ob.modifiers) - 1, 0)     # bend first, then smooth (subsurf, bevel)
            ob['piece'] = piece
            if piece == 'legs':
                # a shape the cloth falls into when the figure lies down: drawn in to the legs, so a dead caster's
                # robe lies along the legs instead of standing open like a cone (keyed in collapse_cloth)
                ob.shape_key_add(name='Basis', from_mix=False)
                key = ob.shape_key_add(name='Collapsed', from_mix=False)
                inv = mw.inverted()
                for v, kv in zip(ob.data.vertices, key.data):
                    p = mw @ v.co
                    kv.co = inv @ Vector((p.x * 0.45, p.y * 0.45, p.z))
                self.cloth = getattr(self, 'cloth', []) + [ob]


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def capsule(a, b, r, taper=1.0, scale=(1, 1, 1)):
    """Metaball centres in a run from a to b (radius r at a, r*taper at b)."""
    a, b = Vector(a), Vector(b)
    n = max(2, int((b - a).length / (r * 0.6)) + 1)
    return [(a.lerp(b, i / (n - 1)), r * (1 + (taper - 1) * i / (n - 1)), scale) for i in range(n)]


# ---------------------------------------------------------------- animation

class Animator:
    """Keys whole poses frame by frame. A pose maps pivot names to (x, y, z) rotations in degrees;
    pivots left out are at rest, or at their fixed turn in fig.grip (a weapon held across the fist).
    `moves` maps pivot names to location offsets in metres."""

    def __init__(self, fig):
        self.fig = fig
        self.anims = {}
        self.next_frame = 1

    def add(self, name, poses, moves=None):
        start = self.next_frame
        for i, pose in enumerate(poses):
            f = start + i
            for pname, ob in self.fig.P.items():
                if pname == 'Facing':
                    continue
                rot = pose.get(pname, self.fig.grip.get(pname, (0, 0, 0)))
                ob.rotation_euler = Euler([math.radians(a) for a in rot])
                ob.keyframe_insert('rotation_euler', frame=f)
                off = (moves[i].get(pname, (0, 0, 0)) if moves else (0, 0, 0))
                ob.location = Vector(ob['rest_loc']) + Vector(off)
                ob.keyframe_insert('location', frame=f)
        self.anims[name] = (start, start + len(poses) - 1)
        self.next_frame = start + len(poses) + 10


def blend(a, b, t):
    """A pose between two poses."""
    out = {}
    for k in set(a) | set(b):
        pa, pb = a.get(k, (0, 0, 0)), b.get(k, (0, 0, 0))
        out[k] = tuple(x + (y - x) * t for x, y in zip(pa, pb))
    return out


def merge(base, **changes):
    """A copy of a pose with some pivots changed (use '_' for '.' in names: Shoulder_R)."""
    p = dict(base)
    for k, v in changes.items():
        p[k.replace('_', '.')] = v
    return p


def humanoid_hit_death(an, stance, s=1.0):
    """Adds 'hit' (a 4-frame flinch) and 'death' (10 frames: buckle, kneel, fall forward, lie still)
    for any figure on the humanoid frame. s is the figure's scale (for how far the hips drop)."""
    def flinch(k):
        return merge(stance, Spine=(stance.get('Spine', (0, 0, 0))[0] - 18 * k, 0, stance.get('Spine', (0, 0, 0))[2]),
                     Neck=(-20 * k, 0, 0),
                     Shoulder_L=(stance.get('Shoulder.L', (0, 0, 0))[0] + 15 * k, *stance.get('Shoulder.L', (0, 0, 0))[1:]),
                     Shoulder_R=(stance.get('Shoulder.R', (0, 0, 0))[0] + 10 * k, *stance.get('Shoulder.R', (0, 0, 0))[1:]))
    hit = [flinch(0.6), flinch(1.0), flinch(0.6), stance]
    back = [0.04, 0.07, 0.04, 0]
    an.add('hit', hit, [{'Hips': (0, b * s, -0.04 * s)} for b in back])

    def lay(hips_x, thigh, knee, spine, drop, arms=-20, neck=-10):
        return {'Hips': (hips_x, 0, 0), 'Spine': (spine, 0, 0), 'Neck': (neck, 0, 0),
                'Shoulder.L': (arms, 0, 20), 'Shoulder.R': (arms, 0, -20), 'Elbow.L': (-20, 0, 0), 'Elbow.R': (-20, 0, 0),
                'Thigh.L': (thigh, -4, 0), 'Thigh.R': (thigh, 4, 0), 'Knee.L': (knee, 0, 0), 'Knee.R': (knee, 0, 0)}, drop
    frames = [
        (stance, -0.04),
        (flinch(1.0), -0.05),
        lay(0, -40, 70, 10, -0.17, arms=-10, neck=-15),
        lay(0, -78, 125, 22, -0.42, arms=0, neck=10),
        lay(5, -85, 135, 38, -0.50, arms=5, neck=20),
        lay(30, -60, 100, 30, -0.58, arms=-30, neck=10),
        lay(55, -35, 60, 20, -0.68, arms=-60, neck=0),
        lay(75, -15, 30, 10, -0.76, arms=-90, neck=-10),
        lay(86, -5, 15, 4, -0.80, arms=-95, neck=-15),
        lay(88, -5, 12, 2, -0.81, arms=-100, neck=-18),
    ]
    poses = [p for p, _ in frames]
    moves = [{'Hips': (0, 0, d * s)} for _, d in frames]
    an.add('death', poses, moves)
    ground_items(an.fig, an.anims['death'])
    lay_shields_flat(an.fig, an.anims['death'])
    collapse_cloth(an.fig, an.anims['death'])


def collapse_cloth(fig, frames):
    """Robes and skirts draw in to the legs as the figure falls (death frames 3 to 7), and stay so while it lies."""
    for ob in getattr(fig, 'cloth', []):
        key = ob.data.shape_keys.key_blocks['Collapsed']
        for f, v in ((1, 0.0), (frames[0] + 2, 0.0), (frames[0] + 6, 1.0), (frames[1], 1.0), (frames[1] + 1, 0.0)):
            key.value = v
            key.keyframe_insert('value', frame=f)


def _lowest(obs, dg=None):
    low = 9.0
    for ob in obs:
        if dg is not None:
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            low = min(low, min((ev.matrix_world @ v.co).z for v in me.vertices))
            ev.to_mesh_clear()
        else:
            mw = ob.matrix_world
            low = min(low, min((mw @ v.co).z for v in ob.data.vertices))
    return low


# cloth that hangs from the hips (legs piece) and from the shoulders (torso piece); plates (faulds, tassets) stay rigid
SKIRTS = r'^(Robe|RobeHem|Skirt|Kilt|Loincloth|MailSkirt|Tabard|TabardCross)'
CAPES = r'^(Cape|Cloak)'


def skin_hanging_cloth(fig):
    """Robes, skirts, tabards and capes bend with the body (see Figure.skin_cloth)."""
    if not hasattr(fig, 'rig'):
        return
    legs = ('Hips', 'Thigh.L', 'Thigh.R', 'Knee.L', 'Knee.R')
    fig.skin_cloth(SKIRTS, legs, 'legs')
    fig.skin_cloth(CAPES, ('Spine',) + legs, 'torso')


def lay_shields_flat(fig, frames, last=4):
    """A shield on a corpse's forearm stood on its edge under him (before 2026-12-13): over the last `last` death
    frames (lying still) each shield pivot is turned, by the smallest 15-degree steps about x and y, to lie as flat
    as it can without going through the floor."""
    shields = [n for n in getattr(fig, 'items', []) if any(c.name.endswith(('Face', 'Disc')) for c in fig.P[n].children)]
    body = bpy.data.objects.get('Body')
    if not shields or body is None:
        return
    offsets = [(dx, dy) for dx in range(-120, 121, 15) for dy in range(-120, 121, 15)]
    sc = scene()
    for f in range(frames[1] - last + 1, frames[1] + 1):
        sc.frame_set(f)
        floor = _lowest([body], bpy.context.evaluated_depsgraph_get()) - 0.03
        for name in shields:
            piv = fig.P[name]
            obs = [c for c in piv.children_recursive if c.type == 'MESH']
            base = piv.rotation_euler.copy()
            best, best_score = (0, 0), None
            for dx, dy in offsets:
                piv.rotation_euler = Euler((base.x + math.radians(dx), base.y + math.radians(dy), base.z))
                bpy.context.view_layer.update()
                low = _lowest(obs)
                if low < floor:
                    continue
                top = max(max((c.matrix_world @ v.co).z for v in c.data.vertices) for c in obs)
                score = (top - low) + 0.0005 * math.hypot(dx, dy)     # flattest; then the smallest turn
                if best_score is None or score < best_score:
                    best, best_score = (dx, dy), score
            piv.rotation_euler = Euler((base.x + math.radians(best[0]), base.y + math.radians(best[1]), base.z))
            piv.keyframe_insert('rotation_euler', frame=f)
            bpy.context.view_layer.update()


def ground_items(fig, frames, slack=0.03):
    """Keeps held things (weapons, shields, bows) out of the ground while the figure falls and lies dead:
    on each frame where an item reaches more than `slack` below the body's lowest point, its pivot is turned
    by the smallest amount (in 15-degree steps about x and y) that lifts it clear, and that turn is keyed.
    Before 2026-12-13 a bow, staff, katar or tower shield could stab 0.3-0.4 m into the floor under a corpse."""
    items = getattr(fig, 'items', [])
    body = bpy.data.objects.get('Body')
    if not items or body is None:
        return
    offsets = sorted(((dx, dy) for dx in range(-120, 121, 15) for dy in range(-120, 121, 15)), key=lambda o: math.hypot(*o))
    sc = scene()
    for f in range(frames[0], frames[1] + 1):
        sc.frame_set(f)
        floor = _lowest([body], bpy.context.evaluated_depsgraph_get()) - slack
        for name in items:
            piv = fig.P[name]
            obs = [c for c in piv.children_recursive if c.type == 'MESH']
            if not obs or _lowest(obs) >= floor:
                continue
            base = piv.rotation_euler.copy()
            best, best_low = (0, 0), _lowest(obs)
            for dx, dy in offsets[1:]:
                piv.rotation_euler = Euler((base.x + math.radians(dx), base.y + math.radians(dy), base.z))
                bpy.context.view_layer.update()
                low = _lowest(obs)
                if low > best_low + 1e-4:
                    best, best_low = (dx, dy), low
                if low >= floor:
                    break
            piv.rotation_euler = Euler((base.x + math.radians(best[0]), base.y + math.radians(best[1]), base.z))
            piv.keyframe_insert('rotation_euler', frame=f)
            bpy.context.view_layer.update()


# ---------------------------------------------------------------- camera, lights, render

def lights():
    def light(name, energy, rot, color, angle=10):
        li = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN'))
        li.data.energy = energy
        li.data.color = color
        li.data.angle = math.radians(angle)
        li.rotation_euler = Euler([math.radians(a) for a in rot])
        scene().collection.objects.link(li)
        return li

    # key from the upper left of the screen (warm, like a torch), cool fill, a hard rim from behind
    light('Key', 4.0, (50, 0, -40), (1.0, 0.80, 0.58))
    light('Fill', 0.35, (70, 0, 60), (0.5, 0.58, 0.8))
    light('Rim', 4.0, (-60, 0, 20), (1.0, 0.88, 0.75))
    sc = scene()
    world = sc.world or bpy.data.worlds.new('World')
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes['Background']
    bg.inputs['Color'].default_value = (0.006, 0.005, 0.005, 1)
    bg.inputs['Strength'].default_value = 1.0
    # Metal needs something to reflect: glossy rays see a dim warm-to-cool sky, nothing else does.
    if 'GlossSky' not in nt.nodes:
        path = nt.nodes.new('ShaderNodeLightPath')
        sky = nt.nodes.new('ShaderNodeBackground')
        sky.name = 'GlossSky'
        grad = nt.nodes.new('ShaderNodeTexGradient')
        geo = nt.nodes.new('ShaderNodeTexCoord')
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (0.02, 0.025, 0.035, 1)
        ramp.color_ramp.elements[1].color = (0.30, 0.24, 0.18, 1)
        nt.links.new(geo.outputs['Generated'], sep.inputs['Vector'])
        nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], sky.inputs['Color'])
        mix = nt.nodes.new('ShaderNodeMixShader')
        out = nt.nodes['World Output']
        nt.links.new(path.outputs['Is Glossy Ray'], mix.inputs['Fac'])
        nt.links.new(bg.outputs['Background'], mix.inputs[1])
        nt.links.new(sky.outputs['Background'], mix.inputs[2])
        nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])


def camera(width_px, height_px, target, px_per_m=None):
    """The fixed isometric camera framing width x height px around a target point."""
    sc = scene()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(width_px, height_px) / (px_per_m or PX_PER_M)
    el = math.radians(ELEVATION)
    cam.location = Vector(target) + Vector((0, -math.cos(el), math.sin(el))) * 40
    cam.rotation_euler = Euler((math.radians(90 - ELEVATION), 0, 0))
    cam.data.clip_end = 200
    sc.camera = cam
    r = sc.render
    r.resolution_x, r.resolution_y = width_px, height_px
    return cam


def render_settings(samples=96, preview=False, transparent=True):
    sc = scene()
    r = sc.render
    r.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 24 if preview else samples
    sc.cycles.use_denoising = True
    r.film_transparent = transparent
    r.filter_size = 1.5            # soft edges, like D2's renders
    r.resolution_percentage = 400 if preview else 100
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'Standard'


def render_sprite(name, fig, animator, cell, facings=('ur', 'dl', 'front'), preview=False, samples=96, anchor_frac=0.8, blend_name=None,
                  px_per_m=None, anims=None, angles=None):
    """Renders every frame of every animation in each facing to art/renders/<name>/ and writes
    meta.json (cell size, where the feet land, frame counts). Preview: a few big frames instead.
    px_per_m: another scale (the camp is drawn larger than the arena); anims: only these animations;
    angles: facing angles that differ from FACING_DEG (a camp NPC turned towards the fire)."""
    px = px_per_m or PX_PER_M
    if anims:
        animator.anims = {k: v for k, v in animator.anims.items() if k in anims}
    out = os.path.join(ROOT, 'art', 'renders', 'preview' if preview else '', name)
    os.makedirs(out, exist_ok=True)
    el = math.radians(ELEVATION)
    anchor_y = round(cell * anchor_frac)
    target_z = (anchor_y - cell / 2) / (math.cos(el) * px)
    lights()
    camera(cell, cell, (0, 0, target_z), px)
    render_settings(samples, preview)
    sc = scene()
    sc['grimfall_anims'] = json.dumps(animator.anims)   # the frame range of each animation (art/blender/pieces.py)
    if blend_name:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'art', 'blender', blend_name))
    for facing in facings:
        for anim, (s, e) in animator.anims.items():
            for f in range(s, e + 1):
                if preview and (f - s) not in ((0,) if anim == 'idle' else (0, (e - s) // 2 - 1, (e - s) // 2 + 1)):
                    continue
                sc.frame_set(f)
                fig.facing.rotation_euler = Euler((0, 0, math.radians((angles or {}).get(facing, FACING_DEG.get(facing, 0.0)))))
                sc.render.filepath = os.path.join(out, f'{facing}_{anim}_{f - s:02d}.png')
                bpy.ops.render.render(write_still=True)
    with open(os.path.join(out, 'meta.json'), 'w') as fh:
        json.dump({'cell': cell, 'anchor': [cell / 2, anchor_y], 'facings': list(facings),
                   'anims': {a: e - s + 1 for a, (s, e) in animator.anims.items()}}, fh, indent=1)
    print('rendered', name, '->', out)
