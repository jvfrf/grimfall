"""
Tools for skin "looks": a look is a recipe that turns a class's own Blender figure into a skin, by changing
materials and adding pieces, without touching the rig, the animation or the camera. render_skin.py opens
each of the class's figures (art/blender/<class>_*.blend), runs the skin's recipe (art/blender/looks/skin_NNN.py,
a function apply(fig)) and renders it exactly like the original, so every frame keeps its pose and every
frame of every sheet gets the same look.

A recipe works on a Figure (below): which tier and weapon it is, its objects by name, and helpers to
swap materials, paint the body, and borrow pieces from another figure of the same rig.
"""
import fnmatch
import math
import os
import re
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import grim as G  # noqa: E402

TIERS = ('light', 'medium', 'heavy')


class Figure:
    """The open figure: name like reaver_medium_great_axe, its tier and weapon, and helpers."""

    def __init__(self, name):
        self.name = name
        parts = name.split('_')
        self.cls = parts[0]
        self.tier = next((p for p in parts if p in TIERS), None)
        rest = name.split(f'_{self.tier}', 1)[1].lstrip('_') if self.tier else ''
        self.weapon = rest or 'default'
        self.objects = bpy.data.objects
        self._made = {}

    # ---- finding things
    def find(self, *patterns, material=None):
        """Mesh objects whose names match any pattern (fnmatch, e.g. 'Pauldron*'), optionally only those
        using a material (by name)."""
        out = []
        for ob in self.objects:
            if ob.type not in ('MESH', 'META'):
                continue
            if patterns and not any(fnmatch.fnmatchcase(ob.name, p) for p in patterns):
                continue
            if material and not any(s.material and s.material.name == material for s in ob.material_slots):
                continue
            out.append(ob)
        return out

    def has(self, name):
        return name in self.objects

    # ---- materials
    def swap(self, old, new):
        """Every slot using material `old` (a name) gets `new` (a material). Returns how many slots changed."""
        n = 0
        for ob in self.objects:
            for s in ob.material_slots:
                if s.material and s.material.name == old:
                    s.material = new
                    n += 1
        return n

    def dress(self, obs, mat):
        """Give these objects (or patterns) this material on every slot."""
        if isinstance(obs, str):
            obs = self.find(obs)
        for ob in obs:
            if not ob.material_slots:
                ob.data.materials.append(mat)
            for s in ob.material_slots:
                s.material = mat
        return obs

    # ---- held things
    HELD = ('Axe', 'Mace', 'Off', 'Bow', 'Javelin', 'Blade', 'Orb', 'Staff', 'Skull', 'Wand', 'Shield',
            'Katar.L', 'Katar.R', 'Rod', 'Scepter')

    def held(self):
        """The weapon and off-hand meshes (everything hanging on a held thing's pivot)."""
        return [o for o in self.objects if o.type == 'MESH' and o.parent and o.parent.name in self.HELD]

    def dress_held(self, wood, metal, grip, accent=None, blade=None, glow=None, string=None):
        """Recolour every held thing by its build material: wood, metal (iron, black iron), grip (leather, strap),
        accent (gold, brass, cloth), blade (steel, the edged parts), glow (ember, soul fire), string (linen).
        Do this before the recipe's general swaps so they don't reach the weapon."""
        table = {'Wood': wood, 'Iron': metal, 'Black iron': metal, 'Rusted iron': metal, 'Bright plate': blade or metal,
                 'Steel plate': blade or metal, 'Leather': grip, 'Strap': grip, 'Old gold': accent or metal,
                 'Brass': accent or metal, 'Crimson coat': accent or grip, 'Royal cloth': accent or grip,
                 'White tabard': accent or grip, 'Ember': glow, 'Soul fire': glow, 'Linen': string or grip,
                 'Bone': None, 'Old bone': None}
        for ob in self.held():
            for sl in ob.material_slots:
                new = table.get(sl.material.name) if sl.material else None
                if new is not None:
                    sl.material = new

    # ---- adding new pieces
    def antler(self, name, mat, pivot, base, side, size=1.0, tines=2, piece=None):
        """A small antler on a head (a circlet, a hood): a curved main beam rising and leaning out from `base`
        (rest coordinates) on `side` (+1 left of the figure, -1 right), with `tines` short points off it."""
        made = []
        b = Vector(base)
        beam = [b, b + Vector((0.035 * side, 0.01, 0.05)) * size, b + Vector((0.06 * side, 0.03, 0.11)) * size,
                b + Vector((0.07 * side, 0.06, 0.16)) * size]
        made.append(self.add(f'{name}.beam', G.tube([p - b for p in beam], 0.009 * size, r_end=0.003 * size), mat, pivot, b, subsurf=1, piece=piece))
        for t in range(tines):
            p0 = beam[1 + t]
            tip = p0 + Vector((0.015 * side, -0.02, 0.05)) * size
            made.append(self.add(f'{name}.tine{t}', G.tube([Vector((0, 0, 0)), tip - p0], 0.006 * size, r_end=0.002 * size), mat, pivot, p0, subsurf=1, piece=piece))
        return made

    def rest_of(self, pivot):
        """Where a pivot sits with the figure at rest (the coordinates the build scripts use)."""
        ob = self.objects[pivot]
        p = Vector((0, 0, 0))
        while ob is not None:
            p += Vector(ob.get('rest_loc', ob.location))
            ob = ob.parent
        return p

    def rest_box(self, name):
        """(min, max) corners of an object's box with the figure at rest, in the coordinates `add` takes."""
        ob = self.objects[name]
        base = self.rest_of(ob.parent.name) if ob.parent else Vector((0, 0, 0))
        m = ob.matrix_parent_inverse @ ob.matrix_basis
        cs = [base + m @ Vector(c) for c in ob.bound_box]
        return (Vector([min(c[i] for c in cs) for i in range(3)]), Vector([max(c[i] for c in cs) for i in range(3)]))

    def add(self, name, bm, mat, pivot, loc, rot=(0, 0, 0), smooth=True, subsurf=0, bevel=0.0, scale=None, piece=None):
        """A new part made from a grim mesh (G.sphere, G.cone, G.slab, ...) with material `mat`, hung on a pivot,
        placed in rest coordinates like the build scripts' parts (loc in metres, rot in degrees). It moves with
        the pivot in every frame. piece: which layered piece it belongs to ('helm' for anything on a helmet),
        when its name and pivot would say otherwise (art/blender/pieces.py piece_of). Returns the object."""
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            for poly in me.polygons:
                poly.use_smooth = True
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(mat)
        ob.rotation_euler = [math.radians(a) for a in rot]
        if scale:
            ob.scale = scale
        ob.parent = self.objects[pivot]
        ob.location = Vector(loc) - self.rest_of(pivot)
        if bevel:
            m = ob.modifiers.new('bevel', 'BEVEL')
            m.width, m.segments = bevel, 2
        if subsurf:
            m = ob.modifiers.new('subsurf', 'SUBSURF')
            m.levels = m.render_levels = subsurf
        if piece:
            ob['piece'] = piece
        return ob

    def runes(self, target, mat, count=3, prefix='Rune'):
        """Small glowing dashes laid on both flat faces of a blade (an axe bit, a sword), stacked along its
        length. They hang on the blade itself, so they follow it however it is turned. Returns them."""
        ob = self.objects[target]
        cs = [Vector(c) for c in ob.bound_box]
        lo = Vector([min(c[i] for c in cs) for i in range(3)])
        hi = Vector([max(c[i] for c in cs) for i in range(3)])
        size = hi - lo
        thin = min(range(3), key=lambda i: size[i])
        rest = sorted((i for i in range(3) if i != thin), key=lambda i: -size[i])
        long_, wide = rest
        made = []
        for side in (0, 1):
            for k in range(count):
                dims = [0.0, 0.0, 0.0]
                dims[thin] = 0.004
                dims[wide] = size[wide] * (0.32 - 0.07 * abs(k - (count - 1) / 2))
                dims[long_] = size[long_] * 0.035
                loc = (lo + hi) / 2
                loc[thin] = hi[thin] + 0.001 if side else lo[thin] - 0.001
                loc[long_] += size[long_] * 0.16 * (k - (count - 1) / 2)
                me = bpy.data.meshes.new(f'{prefix}.{target}.{side}.{k}')
                bm = G.box(tuple(dims))
                bm.to_mesh(me)
                bm.free()
                r = bpy.data.objects.new(me.name, me)
                bpy.context.scene.collection.objects.link(r)
                me.materials.append(mat)
                r.parent = ob
                r.location = loc
                if ob.get('piece'):
                    r['piece'] = ob['piece']
                made.append(r)
        return made

    # ---- borrowing pieces from another figure with the same rig
    def borrow(self, blend, names):
        """Copy objects (by name) from another of the class's .blend files and hang them on our pivots of the
        same name, in the same place relative to the pivot (the class's figures share one rig).
        Returns the new objects."""
        path = os.path.join(G.ROOT, 'art', 'blender', f'{blend}.blend')
        before = set(bpy.data.objects)
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = [n for n in src.objects if n in names]
        made = []
        for ob in dst.objects:
            if ob is None:
                continue
            pivot = re.sub(r'\.\d{3}$', '', ob.parent.name) if ob.parent else None
            inv, basis = ob.matrix_parent_inverse.copy(), ob.matrix_basis.copy()
            bpy.context.scene.collection.objects.link(ob)
            if pivot and pivot in self.objects:
                ob.parent = self.objects[pivot]
                ob.matrix_parent_inverse = inv
                ob.matrix_basis = basis
            for mod in ob.modifiers:       # skinned cloth (a cape): bend with our rig, not the copy that came along
                if mod.type == 'ARMATURE' and mod.object is not None:
                    mod.object = self.objects.get(re.sub(r'\.\d{3}$', '', mod.object.name), mod.object)
            made.append(ob)
        # the pivot copies that came along as parents aren't wanted
        for ob in set(bpy.data.objects) - before - set(made):
            bpy.data.objects.remove(ob, do_unlink=True)
        return made


# ---------------------------------------------------------------- materials

def rgb(hex_or_tuple):
    """'#5a1414' or (r, g, b) in 0-1 sRGB -> linear (r, g, b), the way Blender's colour inputs want it."""
    if isinstance(hex_or_tuple, str):
        h = hex_or_tuple.lstrip('#')
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        c = list(hex_or_tuple)
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def material(name, color, **kw):
    """grim.material with the colour given in sRGB (hex or tuple), so recipes can use palette colours."""
    return G.material(name, rgb(color), **kw)


def _node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def studs(m, stud_color, density=55.0, size=0.18, metal=0.85):
    """Add metal studs (rivets) in a scattered grid to a material: a Voronoi pattern in object space."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = _node(nt, 'ShaderNodeTexVoronoi', Scale=density, Randomness=0.25)
    vor.feature = 'F1'
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = size * 0.8
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = size
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], ramp.inputs['Fac'])
    _mix_in(nt, bsdf, ramp.outputs['Color'], rgb(stud_color), rough=0.4, metal=metal)
    return m


def stripes(m, color, scale=18.0, width=0.5, axis='Z', twist=6.0):
    """Wrap a material in spiral cord stripes (a haft wrapped in cord): a wave texture along an axis."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    wave = _node(nt, 'ShaderNodeTexWave', Scale=scale, Distortion=0.0, Detail=0.0)
    wave.wave_type = 'BANDS'
    wave.bands_direction = axis
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    ang = nt.nodes.new('ShaderNodeMath')
    ang.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['X'], ang.inputs[0])
    nt.links.new(sep.outputs['Y'], ang.inputs[1])
    add = nt.nodes.new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    k = nt.nodes.new('ShaderNodeMath')
    k.operation = 'MULTIPLY'
    k.inputs[1].default_value = twist / (2 * math.pi) / scale
    nt.links.new(ang.outputs['Value'], k.inputs[0])
    nt.links.new(k.outputs['Value'], comb.inputs[axis])
    nt.links.new(tc.outputs['Object'], add.inputs[0])
    nt.links.new(comb.outputs['Vector'], add.inputs[1])
    nt.links.new(add.outputs['Vector'], wave.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = width - 0.08
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = width + 0.08
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    _mix_in(nt, bsdf, ramp.outputs['Color'], rgb(color))
    return m


def patches(m, color, scale=6.0, amount=0.45, rough=None, metal=None):
    """Blotches of another colour (rust, dried blood) over a material, in object space."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = _node(nt, 'ShaderNodeTexNoise', Scale=scale, Detail=6.0, Roughness=0.6)
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 1 - amount - 0.05
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 1 - amount + 0.05
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    _mix_in(nt, bsdf, ramp.outputs['Color'], rgb(color), rough=rough, metal=metal)
    return m


def _mix_in(nt, bsdf, mask, color, rough=None, metal=None):
    """Blend a flat colour (and optionally roughness and metalness) into the BSDF where mask is white."""
    base = bsdf.inputs['Base Color']
    src = base.links[0].from_socket if base.links else None
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    nt.links.new(mask, mix.inputs['Factor'])
    if src:
        nt.links.new(src, mix.inputs[6])
    else:
        mix.inputs[6].default_value = base.default_value
    mix.inputs[7].default_value = (*color, 1)
    nt.links.new(mix.outputs[2], base)
    for sock, val in (('Roughness', rough), ('Metallic', metal)):
        if val is None:
            continue
        inp = bsdf.inputs[sock]
        m2 = nt.nodes.new('ShaderNodeMix')
        m2.data_type = 'FLOAT'
        nt.links.new(mask, m2.inputs['Factor'])
        if inp.links:
            nt.links.new(inp.links[0].from_socket, m2.inputs[2])
        else:
            m2.inputs[2].default_value = inp.default_value
        m2.inputs[3].default_value = val
        nt.links.new(m2.outputs[0], inp)


def cracks(m, color, scale=14.0, width=0.035, strength=4.0):
    """Glowing seams (ember cracks, molten joins) over a material: thin lines along the edges of a Voronoi
    pattern in object space, coloured and emitting light."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    warp = _node(nt, 'ShaderNodeTexNoise', Scale=scale * 0.6, Detail=3.0)
    nt.links.new(tc.outputs['Object'], warp.inputs['Vector'])
    mixv = nt.nodes.new('ShaderNodeMix')
    mixv.data_type = 'VECTOR'
    mixv.inputs['Factor'].default_value = 0.12
    nt.links.new(tc.outputs['Object'], mixv.inputs[4])
    nt.links.new(warp.outputs['Color'], mixv.inputs[5])
    vor = _node(nt, 'ShaderNodeTexVoronoi', Scale=scale)
    vor.feature = 'DISTANCE_TO_EDGE'
    nt.links.new(mixv.outputs[1], vor.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = width * 0.4
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = width
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], ramp.inputs['Fac'])
    c = rgb(color)
    _mix_in(nt, bsdf, ramp.outputs['Color'], c, rough=0.9, metal=0.0)
    em = bsdf.inputs['Emission Color']
    mul = nt.nodes.new('ShaderNodeMix')
    mul.data_type = 'RGBA'
    nt.links.new(ramp.outputs['Color'], mul.inputs['Factor'])
    if em.links:
        nt.links.new(em.links[0].from_socket, mul.inputs[6])
    else:
        mul.inputs[6].default_value = em.default_value if bsdf.inputs['Emission Strength'].default_value > 0 else (0, 0, 0, 1)
    mul.inputs[7].default_value = (*c, 1)
    nt.links.new(mul.outputs[2], em)
    if bsdf.inputs['Emission Strength'].default_value <= 0:
        bsdf.inputs['Emission Strength'].default_value = strength
    return m


class _Ex:
    """Tiny builder for shader math: wraps a float socket so a + b, a * b, etc. make Math nodes."""
    def __init__(self, nt, sock):
        self.nt, self.s = nt, sock

    def _op(self, op, other=None, rev=False):
        n = self.nt.nodes.new('ShaderNodeMath')
        n.operation = op
        ins = [self, other] if not rev else [other, self]
        for i, v in enumerate(ins[:2] if other is not None else ins[:1]):
            if isinstance(v, _Ex):
                self.nt.links.new(v.s, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return _Ex(self.nt, n.outputs[0])

    def __add__(self, o): return self._op('ADD', o)
    def __radd__(self, o): return self._op('ADD', o, True)
    def __sub__(self, o): return self._op('SUBTRACT', o)
    def __rsub__(self, o): return self._op('SUBTRACT', o, True)
    def __mul__(self, o): return self._op('MULTIPLY', o)
    def __rmul__(self, o): return self._op('MULTIPLY', o, True)
    def __truediv__(self, o): return self._op('DIVIDE', o)
    def lt(self, o): return self._op('LESS_THAN', o)
    def gt(self, o): return self._op('GREATER_THAN', o)
    def abs(self): return self._op('ABSOLUTE')
    def cos(self): return self._op('COSINE')
    def sqrt(self): return self._op('SQRT')
    def max(self, o): return self._op('MAXIMUM', o)
    def min(self, o): return self._op('MINIMUM', o)
    def atan2(self, o): return self._op('ARCTAN2', o)


def emblem(m, ob, kind, color, center=(0.5, 0.5), radius=0.06, plane='XY', second=None):
    """Paint a heraldic emblem on a flat piece (a tabard, a shield face) in its own undeformed coordinates:
    kind 'sunburst', 'eye' (with a `second`-coloured pupil), 'flame' or 'cross'. center is in 0-1 over the
    piece's box on `plane` (two of X, Y, Z; the first runs across, the second up), radius in metres."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    cs = [v.co for v in ob.data.vertices]            # the undeformed mesh (bound_box is the deformed one)
    size = [max(c[i] for c in cs) - min(c[i] for c in cs) for i in range(3)]
    ia, ib = 'XYZ'.index(plane[0]), 'XYZ'.index(plane[1])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    u = (_Ex(nt, sep.outputs[plane[0]]) - center[0]) * (size[ia] / radius)      # in units of the radius
    v = (_Ex(nt, sep.outputs[plane[1]]) - center[1]) * (size[ib] / radius)
    r = (u * u + v * v).sqrt()
    if kind == 'sunburst':
        ang = v.atan2(u)
        rays = ((ang * 12.0).cos() * 0.5 + 0.5)                                 # 0-1, 12 rays
        mask = r.lt(0.38).max(r.lt(rays * 0.55 + 0.45) * (rays.gt(0.35)))
    elif kind == 'eye':
        w = (1.0 - (u * u)) * 0.48
        mask = v.abs().lt(w) * u.abs().lt(1.0)
    elif kind == 'flame':
        # a teardrop: round at the bottom, drawn to a point at the top, with a lick to one side
        body = ((u * u) + ((v + 0.35) * (v + 0.35))).sqrt().lt(0.5)
        t = (v + 0.35) / 1.35
        half = (1.0 - t) * 0.5
        lick = u - (t * t * 0.25)
        upper = lick.abs().lt(half) * v.gt(-0.35) * v.lt(1.0)
        mask = body.max(upper)
    else:  # cross
        mask = (u.abs().lt(0.18) * v.abs().lt(1.0)).max(v.abs().lt(0.18) * u.abs().lt(0.65))
    _mix_in(nt, bsdf, mask.s, rgb(color), rough=0.35)
    if kind == 'eye' and second:
        pupil = r.lt(0.22)
        _mix_in(nt, bsdf, pupil.s, rgb(second))
    if kind == 'flame' and second:
        inner = ((u * u) + ((v + 0.3) * (v + 0.3))).sqrt().lt(0.22)
        _mix_in(nt, bsdf, inner.s, rgb(second))
    return m


def tip(m, color, start=0.65, axis='Z', invert=False, glow=0.0):
    """Colour the end of a piece (a horn's tip): a blend along the object's own box, from `start` (0-1) up
    (down from 1 - start with invert). glow > 0 also makes the tip emit light of that colour at that strength."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    lo, hi = (0, 0, 0, 1), (1, 1, 1, 1)
    if invert:
        start, lo, hi = 1 - start - 0.12, hi, lo
    ramp.color_ramp.elements[0].position = max(0.0, start)
    ramp.color_ramp.elements[0].color = lo
    ramp.color_ramp.elements[1].position = min(1.0, start + 0.12)
    ramp.color_ramp.elements[1].color = hi
    nt.links.new(sep.outputs[axis], ramp.inputs['Fac'])
    c = rgb(color)
    _mix_in(nt, bsdf, ramp.outputs['Color'], c)
    if glow:
        bsdf.inputs['Emission Color'].default_value = (*c, 1)
        mulnode = nt.nodes.new('ShaderNodeMath')
        mulnode.operation = 'MULTIPLY'
        mulnode.inputs[1].default_value = glow
        nt.links.new(ramp.outputs['Color'], mulnode.inputs[0])
        nt.links.new(mulnode.outputs[0], bsdf.inputs['Emission Strength'])
    return m


def body_paint(m, body, marks, color, rough=0.75):
    """War paint on the body's skin material: soft-edged ellipsoid marks placed in the body's rest pose
    (metres, the figure facing -Y), so they stay put on the skin through every pose.
    marks: [((x, y, z), (rx, ry, rz)), ...]."""
    vs = [v.co for v in body.data.vertices]
    lo = Vector([min(v[i] for v in vs) for i in range(3)])
    hi = Vector([max(v[i] for v in vs) for i in range(3)])
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    # Generated coordinates (0-1 over the undeformed body) back to metres
    to_m = nt.nodes.new('ShaderNodeVectorMath')
    to_m.operation = 'MULTIPLY_ADD'
    to_m.inputs[1].default_value = hi - lo
    to_m.inputs[2].default_value = lo
    nt.links.new(tc.outputs['Generated'], to_m.inputs[0])
    # rough edges: jitter the position a little with noise
    noise = _node(nt, 'ShaderNodeTexNoise', Scale=30.0, Detail=4.0)
    nt.links.new(to_m.outputs['Vector'], noise.inputs['Vector'])
    jit = nt.nodes.new('ShaderNodeVectorMath')
    jit.operation = 'MULTIPLY_ADD'
    jit.inputs[1].default_value = (0.03, 0.03, 0.03)
    nt.links.new(noise.outputs['Color'], jit.inputs[0])
    nt.links.new(to_m.outputs['Vector'], jit.inputs[2])
    total = None
    for centre, radii in marks:
        sub = nt.nodes.new('ShaderNodeVectorMath')
        sub.operation = 'SUBTRACT'
        nt.links.new(jit.outputs['Vector'], sub.inputs[0])
        sub.inputs[1].default_value = Vector(centre) + Vector((0.015, 0.015, 0.015))
        div = nt.nodes.new('ShaderNodeVectorMath')
        div.operation = 'DIVIDE'
        nt.links.new(sub.outputs['Vector'], div.inputs[0])
        div.inputs[1].default_value = radii
        ln = nt.nodes.new('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        nt.links.new(div.outputs['Vector'], ln.inputs[0])
        if total is None:
            total = ln.outputs['Value']
        else:
            mn = nt.nodes.new('ShaderNodeMath')
            mn.operation = 'MINIMUM'
            nt.links.new(total, mn.inputs[0])
            nt.links.new(ln.outputs['Value'], mn.inputs[1])
            total = mn.outputs['Value']
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.85
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(total, ramp.inputs['Fac'])
    _mix_in(nt, bsdf, ramp.outputs['Color'], rgb(color), rough=rough)
    return m


def load(skin):
    """The skin's recipe module (art/blender/looks/<skin>.py), or None if it has none."""
    path = os.path.join(HERE, f'{skin}.py')
    if not os.path.exists(path):
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location(f'look_{skin}', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def apply(skin, figure_name):
    """Run the skin's recipe on the open figure. Returns the Figure."""
    mod = load(skin)
    if mod is None:
        raise SystemExit(f'No look recipe art/blender/looks/{skin}.py')
    fig = Figure(figure_name)
    mod.apply(fig)
    return fig
