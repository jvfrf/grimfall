"""
Weapon audit: for each .blend given, per animation, how much of each held item is inside the skin body, its
lowest point, whether the edge leads the swing (1 = edge first, 0 = flat, -1 = back first; fastest attack frames),
and for two-handers how far the left hand strays from the haft.
/root/bpyenv/bin/python art/blender/weapon_audit.py -- a.blend b.blend [-v]   (rebuild.py --out=DIR makes the files)
"""
import bpy, sys, os, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BODY = {'Facing', 'Hips', 'Spine', 'Neck', 'Shoulder.L', 'Elbow.L', 'Hand.L', 'Thigh.L', 'Knee.L', 'Shoulder.R', 'Elbow.R', 'Hand.R', 'Thigh.R', 'Knee.R'}
# edge direction in the weapon pivot's own axes, and whether both sides cut
EDGE = {'AxeHead': (Vector((0, -1, 0)), False), 'OffAxeHead': (Vector((0, -1, 0)), False), 'BAxeHead': (Vector((0, -1, 0)), False),
        'Blade': (Vector((0, 1, 0)), True), 'BBlade': (Vector((0, 1, 0)), True), 'OffBlade': (Vector((0, 1, 0)), True),
        'Bit.1': (Vector((0.866, 0.5, 0)), True), 'MaulHead': (Vector((0.866, 0.5, 0)), True)}


def world_verts(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    vs = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return vs


for path in sys.argv[sys.argv.index('--') + 1:]:
    bpy.ops.wm.open_mainfile(filepath=path)
    name = os.path.basename(path)[:-6]
    sc = bpy.context.scene
    ANIMS = {k: tuple(v) for k, v in __import__('json').loads(sc['grimfall_anims']).items()}
    pivots = [o for o in bpy.data.objects if o.type == 'EMPTY' and o.name not in BODY]
    weps = {p.name: [c for c in p.children_recursive if c.type == 'MESH'] for p in pivots}
    body = bpy.data.objects['Body']
    rep = []
    prev = {}
    for anim, (s, e) in ANIMS.items():
        worst_in, worst_ground, edge_scores, two_hand, worst_who = 0.0, 9.0, [], 0.0, ''
        for f in range(s, e + 1):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            bev = body.evaluated_get(dg)
            bme = bev.to_mesh()
            bvh = BVHTree.FromPolygons([bev.matrix_world @ v.co for v in bme.vertices], [p.vertices[:] for p in bme.polygons])
            bev.to_mesh_clear()
            for pv, obs in weps.items():
                pts = [v for ob in obs for v in world_verts(ob, dg)]
                if not pts:
                    continue
                inside = 0
                for v in pts[::3]:
                    loc, nrm, i, d = bvh.find_nearest(v)
                    if loc is not None and (v - loc).dot(nrm) < -0.005:
                        inside += 1
                frac = inside / max(1, len(pts[::3]))
                if frac > worst_in:
                    worst_in, worst_who = frac, f'{pv}@{f}'
                worst_ground = min(worst_ground, min(v.z for v in pts))
                for ob in obs:
                    key = ob.name.split('.')[0] if ob.name not in EDGE else ob.name
                    if ob.name in EDGE and anim == 'attack':
                        c = sum(world_verts(ob, dg), Vector()) / len(world_verts(ob, dg))
                        if (pv, ob.name) in prev and prev[(pv, ob.name)][0] == f - 1:
                            vel = c - prev[(pv, ob.name)][1]
                            if vel.length > 0.03:
                                ed, both = EDGE[ob.name]
                                ew = (bpy.data.objects[pv].matrix_world.to_3x3() @ ed).normalized()
                                dot = vel.normalized().dot(ew)
                                edge_scores.append((round(abs(dot) if both else dot, 2), round(vel.length, 2), f))
                        prev[(pv, ob.name)] = (f, c)
                if name.endswith(('great_axe', 'maul')) and pv == 'Axe':
                    hl = bpy.data.objects['Hand.L'].matrix_world.translation
                    haft = bpy.data.objects['Haft']
                    hv = world_verts(haft, dg)
                    a = min(hv, key=lambda v: (haft.matrix_world.inverted() @ v).z); b = max(hv, key=lambda v: (haft.matrix_world.inverted() @ v).z)
                    ab = b - a; t = max(0, min(1, (hl - a).dot(ab) / ab.length_squared))
                    two_hand = max(two_hand, (hl - (a + ab * t)).length)
        line = f'{anim:6s} inside {worst_in:4.0%} ({worst_who if worst_in else "-"})  lowest {worst_ground:5.2f}'
        if edge_scores:
            fast = sorted(edge_scores, key=lambda x: -x[1])[:3]
            line += f'  edge(fastest) {[x[0] for x in fast]}'
            if '-v' in sys.argv:
                line += f'  all(frame,speed,edge) {[(x[2], x[1], x[0]) for x in edge_scores]}'
        if two_hand:
            line += f'  left hand off haft {two_hand:.2f} m'
        rep.append(line)
    print('##', name, '|', ' || '.join(rep), flush=True)
