"""
Simple faces on the heroes' heads, at render time (the .blends stay as they are). The bodies are smooth metaball
figures whose eyes sit inside the head, so a close-up showed a blank egg and the detail pass painted a mask over
it. This carves what a 1999 game model had into the body mesh itself: a brow shelf over sunken eye sockets, a nose
with a bridge, cheekbones over hollow cheeks, a mouth crease and a chin. The face area is subdivided first (the
metaball mesh is ~2 cm a side), then pushed in and out along the head's forward axis; the skin, its paint and the
grit carry over untouched, and the cavity shading of the grit pass darkens the sockets. Women's faces are finer.

  import faces; faces.apply()              in an open hero .blend, after a skin's look, before grit
Used by art/blender/pieces.py for every hero figure, and by the previews.
"""
import math
import os

import bmesh
import bpy
from mathutils import Vector


FEMALE = ('huntress', 'pyromancer')   # the classes built as women (as the voices)


def _rest(ob):
    p = Vector((0, 0, 0))
    while ob is not None:
        p += Vector(ob.get('rest_loc', ob.location))
        ob = ob.parent
    return p


def _g(d2):
    return math.exp(-d2)


def _offset(x, h, k, female):
    """How far forward (+) or in (-) the face surface moves at x (across) and h (up from eye level), in metres.
    k scales to the head (1 = a 3.5 cm eye spacing)."""
    x, h = x / k, h / k
    ax = abs(x)
    s = 0.75 if female else 1.0
    d = 0.0
    # brow shelf: a ridge across both eyes, heaviest over the inner corners
    d += 0.014 * s * _g(((h - 0.019) / 0.010) ** 2) * _g((x / 0.055) ** 4)
    # eye sockets: sunk in under the brow
    d -= 0.016 * _g(((ax - 0.034) / 0.018) ** 2 + ((h + 0.001) / 0.013) ** 2)
    # the nose: a bridge between the eyes growing to a tip, then wings at its base
    t = min(1.0, max(0.0, (0.010 - h) / 0.050))           # 0 at the bridge's top, 1 at the tip
    if -0.050 < h < 0.016:
        d += (0.004 + 0.020 * t ** 1.6) * s * _g((x / (0.007 + 0.006 * t)) ** 2) * _g(((h + 0.040) / 0.012) ** 2 if h < -0.040 else 0)
    d += 0.006 * s * _g(((ax - 0.013) / 0.006) ** 2 + ((h + 0.040) / 0.006) ** 2)
    # cheekbones, and the hollows under them
    d += 0.006 * _g(((ax - 0.048) / 0.016) ** 2 + ((h + 0.022) / 0.012) ** 2)
    d -= 0.005 * s * _g(((ax - 0.042) / 0.013) ** 2 + ((h + 0.055) / 0.014) ** 2)
    # the mouth: a crease between a slight upper and lower lip
    if ax < 0.030:
        w = _g((x / 0.024) ** 4)
        d += 0.004 * w * (_g(((h + 0.064) / 0.005) ** 2) + _g(((h + 0.078) / 0.005) ** 2))
        d -= 0.005 * w * _g(((h + 0.071) / 0.0035) ** 2)
    # chin
    d += 0.007 * s * _g((x / 0.024) ** 2 + ((h + 0.100) / 0.014) ** 2)
    return d * k


def apply():
    """Carves the face into the Body mesh. Returns the number of vertices moved (0 if no face was found or it was
    done already)."""
    objs = bpy.data.objects
    body = objs.get('Body')
    if body is None or body.type != 'MESH' or 'Neck' not in objs or body.get('face_carved'):
        return 0
    eyes = [o for o in objs if o.name in ('Eye.1', 'Eye.-1')]
    if len(eyes) == 2:
        e = [_rest(o) for o in eyes]
        ex, ez = abs(e[0].x), (e[0].z + e[1].z) / 2
    else:   # a model built without eyes (the Reaver's heavy tier, always helmed): where every hero has them
        nz = _rest(objs['Neck']).z
        ex, ez, eyes = 0.035 * nz / 1.6, nz * 1.0969, []
    k = ex / 0.035
    name = os.path.basename(bpy.data.filepath)
    female = name.startswith(FEMALE)
    masked = any(o.name.startswith(('Mask', 'Veil')) for o in objs)   # covers the lower face

    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()

    def in_face(co):
        return -0.16 * k < co.z - ez < 0.06 * k and co.y < -0.02 and abs(co.x) < 0.085 * k

    # subdivide the face twice (about 7 mm a side); deform weights carry over to the new vertices
    for _ in range(2):
        edges = [ed for ed in bm.edges if all(in_face(v.co) for v in ed.verts)]
        if not edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)   # no smoothing: it opens cracks at the edge of the area
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.normal_update()

    n = 0
    for v in bm.verts:
        co = v.co
        if not in_face(co) or v.normal.y > -0.15:
            continue
        h = co.z - ez
        if masked and h < -0.01 * k:
            continue                                        # the mask covers the lower face
        d = _offset(co.x, h, k, female)
        # fade out towards the sides of the head and where the face turns away
        d *= min(1.0, -v.normal.y * 1.6) * _g(max(0.0, abs(co.x) / k - 0.055) ** 2 / 0.0003)
        if abs(d) > 1e-5:
            co.y -= d
            n += 1
    bm.to_mesh(me)
    bm.free()
    me.update()
    body['face_carved'] = True
    # plain eyes were built with the glowing 'Eye' material while they sat hidden inside the head; in the sockets
    # they are dark and wet. Eyes given another glow on purpose (soul fire, a skin's) keep it.
    dark = bpy.data.materials.get('Eye (dark)')
    if dark is None:
        import grim as G
        dark = G.material('Eye (dark)', (0.035, 0.028, 0.022), rough=0.22)
    for o in eyes:
        o.scale = (0.85, 0.85, 0.7)
        o.location.y += 0.006                               # set back under the brow
        for slot in o.material_slots:
            if slot.material is not None and slot.material.name.split('.')[0] == 'Eye':
                slot.material = dark
    return n
