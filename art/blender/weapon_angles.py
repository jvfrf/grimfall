"""
Weapon angles: the angle between each held item and its forearm (elbow to hand), idle and every attack frame.
About 90 = held across the fist; near 180 = lying back along the forearm; near 0 = sticking straight out of it.
/root/bpyenv/bin/python art/blender/weapon_angles.py -- a.blend b.blend
"""
import bpy, sys, os, math
from mathutils import Vector
BODY = {'Facing','Hips','Spine','Neck','Shoulder.L','Elbow.L','Hand.L','Thigh.L','Knee.L','Shoulder.R','Elbow.R','Hand.R','Thigh.R','Knee.R'}
for path in sys.argv[sys.argv.index('--') + 1:]:
    bpy.ops.wm.open_mainfile(filepath=path); sc = bpy.context.scene
    name = os.path.basename(path)[:-6]
    out = []
    for p in [o for o in bpy.data.objects if o.type == 'EMPTY' and o.name not in BODY]:
        hand = p.parent
        if not hand or not hand.name.startswith('Hand'):
            continue
        side = hand.name[-1]
        angs = {}
        for anim, (s, e) in {k: tuple(v) for k, v in __import__('json').loads(sc['grimfall_anims']).items() if k in ('idle', 'attack')}.items():
            a = []
            for f in range(s, e + 1):
                sc.frame_set(f)
                el = bpy.data.objects[f'Elbow.{side}'].matrix_world.translation
                hw = hand.matrix_world.translation
                fore = (hw - el).normalized()
                ax = (p.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
                a.append(round(math.degrees(fore.angle(ax))))
            angs[anim] = a
        out.append(f"{p.name}: idle {angs['idle'][0]}  attack {angs['attack']}")
    print('##', name, ' | '.join(out), flush=True)
