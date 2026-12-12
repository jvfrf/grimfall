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


def tip(m, color, start=0.65, axis='Z'):
    """Colour the end of a piece (a horn's tip): a blend along the object's own box, from `start` (0-1) up."""
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = start
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = min(1.0, start + 0.12)
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(sep.outputs[axis], ramp.inputs['Fac'])
    _mix_in(nt, bsdf, ramp.outputs['Color'], rgb(color))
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
