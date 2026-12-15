"""
The grit pass: worn, dirty, D2-style surfaces on every material of a figure, at render time (the .blends and the
look recipes stay as they are). Diablo II's sprites were 3D Studio Max renders of textured models, cut to a dark,
muted 256-colour palette: what reads at sprite size is grime in the creases, worn bright edges on metal, blotchy
dirt and scratches, and muted colour, not fine modelled detail. All in object space and seeded by nothing that
moves, so every frame of an animation gets the same marks (no flicker).

  import grit; grit.apply()                     every material in the open file
Used by art/blender/pieces.py --grit (pieces, outfits, portraits) and the previews.

What it adds to each Principled BSDF (glows, the depth and piece-map materials are left alone):
  - cavity: ambient occlusion over a few centimetres darkens creases, joins and the insides of folds
  - grime: blotchy dirt (noise in object space, about 3-6 cm), heavier towards the feet
  - wear: on metal, convex edges and thin scratches catch the light (pointiness, Voronoi edges)
  - grain: fine mottling a pixel or two across at sprite size
  - dull metal: no shinier than METAL_ROUGH
  - muting: less saturation and brightness, as D2's palettes were
"""
import bpy

CAVITY = 0.6         # how dark the deepest creases get (0-1)
GRIME = 0.45         # how dark the dirt blotches get
GRAIN = 0.22         # fine mottling (a pixel or two at sprite size): the texture D2's renders had
WEAR = 0.35          # how much brighter worn metal edges and scratches get
METAL_ROUGH = 0.5    # metal no shinier than this: dull, used steel, not chrome
MUTE_SAT = 0.75      # saturation kept
MUTE_VAL = 0.88      # brightness kept
SKIP = ('_id_', 'pc_depth', 'Depth')

LEVELS = {   # named strengths: apply(level)
    'light': dict(CAVITY=0.6, GRIME=0.45, GRAIN=0.22, WEAR=0.35, METAL_ROUGH=0.5, MUTE_SAT=0.75, MUTE_VAL=0.88),
    'heavy': dict(CAVITY=0.7, GRIME=0.55, GRAIN=0.32, WEAR=0.3, METAL_ROUGH=0.62, MUTE_SAT=0.68, MUTE_VAL=0.78),
}


def _node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _mix(nt, a, b, fac, blend='MIX'):
    m = nt.nodes.new('ShaderNodeMix')
    m.data_type = 'RGBA'
    m.blend_type = blend
    for sock, v in ((m.inputs['Factor'], fac), (m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return m.outputs[2]


def _ramp(nt, src, lo, hi, lo_v=0.0, hi_v=1.0):
    r = nt.nodes.new('ShaderNodeMapRange')
    r.clamp = True
    r.inputs['From Min'].default_value = lo
    r.inputs['From Max'].default_value = hi
    r.inputs['To Min'].default_value = lo_v
    r.inputs['To Max'].default_value = hi_v
    nt.links.new(src, r.inputs['Value'])
    return r.outputs['Result']


def gritty(m):
    """Add the grit to one material, once."""
    if m is None or not m.use_nodes or m.get('grit') or any(s in m.name for s in SKIP):
        return False
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return False
    if bsdf.inputs['Emission Strength'].default_value > 0.5 and not bsdf.inputs['Emission Strength'].links:
        return False                                    # a glow: an ember, an eye, a rune
    base_in = bsdf.inputs['Base Color']
    base = base_in.links[0].from_socket if base_in.links else tuple(base_in.default_value)
    metal = bsdf.inputs['Metallic'].default_value

    tc = nt.nodes.new('ShaderNodeTexCoord')
    # cavity: ambient occlusion within a few centimetres
    ao = _node(nt, 'ShaderNodeAmbientOcclusion', Distance=0.06)
    ao.samples = 8
    ao.only_local = True
    cav = _ramp(nt, ao.outputs['AO'], 0.35, 1.0, 1.0 - CAVITY, 1.0)
    # grime: blotches in object space, heavier low down
    blot = _node(nt, 'ShaderNodeTexNoise', Scale=22.0, Detail=6.0, Roughness=0.6)
    nt.links.new(tc.outputs['Object'], blot.inputs['Vector'])
    dirt = _ramp(nt, blot.outputs['Fac'], 0.42, 0.72, 0.0, 1.0)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    nt.links.new(geo.outputs['Position'], sep.inputs['Vector'])
    low = _ramp(nt, sep.outputs['Z'], 0.0, 0.9, 1.0, 0.35)          # world height: feet dirtier
    dmul = nt.nodes.new('ShaderNodeMath')
    dmul.operation = 'MULTIPLY'
    nt.links.new(dirt, dmul.inputs[0])
    nt.links.new(low, dmul.inputs[1])
    grime = _ramp(nt, dmul.outputs[0], 0.0, 1.0, 1.0, 1.0 - GRIME)
    fine = _node(nt, 'ShaderNodeTexNoise', Scale=140.0, Detail=2.0, Roughness=0.5)
    nt.links.new(tc.outputs['Object'], fine.inputs['Vector'])
    grain = _ramp(nt, fine.outputs['Fac'], 0.3, 0.7, 1.0 - GRAIN, 1.0)
    shade0 = nt.nodes.new('ShaderNodeMath')
    shade0.operation = 'MULTIPLY'
    nt.links.new(cav, shade0.inputs[0])
    nt.links.new(grime, shade0.inputs[1])
    shade = nt.nodes.new('ShaderNodeMath')
    shade.operation = 'MULTIPLY'
    nt.links.new(shade0.outputs[0], shade.inputs[0])
    nt.links.new(grain, shade.inputs[1])
    comb = nt.nodes.new('ShaderNodeCombineColor')
    for k in ('Red', 'Green', 'Blue'):
        nt.links.new(shade.outputs[0], comb.inputs[k])
    col = _mix(nt, base, comb.outputs['Color'], 1.0, 'MULTIPLY')
    if metal > 0.3:
        # worn bright edges and scratches on metal
        pt = _ramp(nt, geo.outputs['Pointiness'], 0.52, 0.62, 0.0, 1.0)
        vor = _node(nt, 'ShaderNodeTexVoronoi', Scale=45.0)
        vor.feature = 'DISTANCE_TO_EDGE'
        nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
        scr = _ramp(nt, vor.outputs['Distance'], 0.0, 0.025, 1.0, 0.0)
        wear = nt.nodes.new('ShaderNodeMath')
        wear.operation = 'MAXIMUM'
        nt.links.new(pt, wear.inputs[0])
        nt.links.new(scr, wear.inputs[1])
        amt = nt.nodes.new('ShaderNodeMath')
        amt.operation = 'MULTIPLY'
        amt.inputs[1].default_value = WEAR
        nt.links.new(wear.outputs[0], amt.inputs[0])
        col = _mix(nt, col, (1.0, 0.97, 0.9, 1), amt.outputs[0], 'SCREEN')
        rough = bsdf.inputs['Roughness']
        if not rough.links:
            r0 = max(METAL_ROUGH, rough.default_value)
            rr = _ramp(nt, dirt, 0.0, 1.0, r0, min(1.0, r0 + 0.3))
            nt.links.new(rr, rough)
    hsv = nt.nodes.new('ShaderNodeHueSaturation')
    hsv.inputs['Saturation'].default_value = MUTE_SAT
    hsv.inputs['Value'].default_value = MUTE_VAL
    nt.links.new(col, hsv.inputs['Color'])
    nt.links.new(hsv.outputs['Color'], base_in)
    m['grit'] = 1
    return True


def apply(level='light'):
    """Grit on every material used by a mesh in the open file, at a named strength (LEVELS). Returns how many."""
    globals().update(LEVELS[level])
    n = 0
    seen = set()
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        for sl in o.material_slots:
            if sl.material and sl.material.name not in seen:
                seen.add(sl.material.name)
                n += gritty(sl.material)
    return n
