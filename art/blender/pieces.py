"""
Layered heroes (D2-style): renders a hero figure as separate pieces, each with a depth image, so the
game can stack any combination of pieces by depth (nearest pixel wins) instead of rendering every
combination of gear as a whole figure.

blender --background --python art/blender/pieces.py -- --class=reaver [--pose=1h,2h] [--camp] [--only=torso_heavy,main_sword]
        [--skin=skin_000]
        [--anims=idle,attack,hit,death] [--samples=N] [--threads=N] [--full] [--gpu] [--redo]

What to render comes from art/pieces.json: for each class and pose (the body animation a weapon calls for, like
D2's weapon classes), which .blend gives each armour tier's body pieces, each weapon (main) and each off-hand
item (off). Writes art/renders/pieces/<class>_<pose>[_camp]/<piece>_<look>/<facing>_<anim>_<nn>.png (colour)
and ..._<nn>_d.png (depth: the colour is straight, not darkened at its soft edge; 
16-bit, red = distance from the camera mapped over DEPTH_RANGE, 0 = nearest; alpha = covered or not, one
sample at the pixel's centre).

Stacking rule (tested against whole-figure renders, tools in PROGRESS.md): a pixel takes its colour from the
piece nearest the camera at the pixel's centre, and its coverage from all pieces together; pixels on the
soft outer edge that no piece covers at the centre are layered far to near with each piece's nearest depth.
--skin=skin_NNN runs the skin's look recipe (art/blender/looks/skin_NNN.py) on each .blend first and writes to
art/renders/pieces/skin_NNN_<class>_<pose>[_camp]/ (the class comes from data/skins.json): the same pieces in the skin.
--grit[=heavy|light] puts the D2 grit on every material first (art/blender/grit.py; heavy is the game's look).
--grit also carves simple faces into the heads (art/blender/faces.py); --no-faces leaves them blank.
--gpu renders on the graphics card (OptiX on an RTX card, else CUDA, HIP or Metal; the CPU if there is none).
Resuming: a run can be stopped (or crash) and started again with the same command. Each finished piece gets a
.done file in its folder and is skipped next time (a .blend whose pieces are all done isn't even opened); in a
piece that was cut off, the frames already written whole are kept and only the rest are rendered. --redo
renders everything again (after changing a look recipe). Progress goes to art/renders/pieces/_progress.log.
--outfits [--hd=7] renders, instead of pieces, every .blend of each pose as a whole figure (and each armour tier
also bare-headed) at hd times the game's size (default 7, 3 for portraits: about 700-800 px) into art/renders/outfits/<pose>/<outfit>/, with outfits.json: the
frames the detail pass paints (tools/skins/gen/detail_pieces.py). Resumable like the pieces.
--full also renders each tier's whole figure, to compare against (<dest>/_full_<tier>/). meta.json in <dest> gives the
cell and where the feet are. --camp renders the camp version (front, idle, the camp's camera) instead.
--portrait renders the portrait version instead: one frame (the first of idle), head and shoulders from a little
above eye level, turned as art/blender/portraits.py turned the old whole portraits, PORTRAIT_SIZE square, only
the pieces that reach the bust (PORTRAIT_PIECES), to <dest>_portrait/.

How a figure is cut into pieces:
  - The skin body (one mesh skinned to the pivots) stays whole, so it shades and casts shadows exactly as
    on the whole figure. Each face belongs to the piece of the pivot that moves most of its corners, and a
    face attribute hides every other face from camera rays only (they turn transparent to the camera but
    still cast shadows). Each piece also shows one ring of faces past its edge, so neighbouring pieces
    overlap a little instead of leaving a soft seam (the depth test hides the overlap).
  - Every other object goes to the piece of the pivot it hangs from, except names matched by NAME_RULES
    (helm parts are their own piece over the bare head; belt parts are the belt). Objects that hang from a
    pivot of their own under a hand (the weapon's) are the main hand.
While one piece renders, every other object is hidden from the camera but still casts shadows and shows
in reflections, so each piece is lit as it is on the whole figure.
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
import bpy  # noqa: E402
from mathutils import Euler  # noqa: E402

args = G.script_args()
REDO = '--redo' in args
PROGRESS = os.path.join(G.ROOT, 'art', 'renders', 'pieces', '_progress.log')


def log(msg):
    """Print, and add a timestamped line to the progress log (to follow a long run, or see where it stopped)."""
    import time
    print(msg, flush=True)
    os.makedirs(os.path.dirname(PROGRESS), exist_ok=True)
    with open(PROGRESS, 'a', encoding='utf-8') as fh:
        fh.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")}  {msg}\n')


def use_gpu():
    """Cycles on the graphics card if there is one: OptiX (RTX), else CUDA, HIP or Metal."""
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            log(f'rendering on {kind}: ' + ', '.join(d.name for d in gpus))
            return True
    log('no GPU found for Cycles: rendering on the CPU')
    return False


GPU = '--gpu' in args and use_gpu()
GRIT = next((a.split('=', 1)[1] if '=' in a else 'heavy' for a in args if a.startswith('--grit')), None)
FACES = bool(GRIT) and '--no-faces' not in args   # simple carved faces (art/blender/faces.py) come with the grit look


def whole_png(path):
    """A PNG written to the end (its last chunk is IEND), so a frame cut off mid-write is rendered again."""
    try:
        if os.path.getsize(path) < 64:
            return False
        with open(path, 'rb') as fh:
            fh.seek(-12, 2)
            return fh.read()[4:8] == b'IEND'
    except OSError:
        return False


# The look a folder was rendered in. A folder made in another look (plain renders from before the grit, say) counts
# as not started: its frames are rendered again and its .done is ignored, but a run in the same look that was
# stopped still carries on where it left off.
LOOK = f'grit={GRIT or "none"} faces={int(FACES)}'
_keep = {}


def _look_of(folder):
    try:
        with open(os.path.join(folder, '.look')) as fh:
            return fh.read().strip()
    except OSError:
        return None


def keep_frames(folder):
    """Whether whole frames already in the folder may be kept; decided once per folder per run, and the folder is
    stamped with this run's look."""
    if folder not in _keep:
        _keep[folder] = not REDO and _look_of(folder) == LOOK
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, '.look'), 'w') as fh:
            fh.write(LOOK + '\n')
    return _keep[folder]


def piece_done(folder):
    return not REDO and os.path.exists(os.path.join(folder, '.done')) and _look_of(folder) == LOOK


def opt(name, default):
    for a in args:
        if a.startswith(f'--{name}='):
            return a.split('=', 1)[1].split(',')
    return default


PIECE_OF_PIVOT = {'Neck': 'head', 'Spine': 'torso', 'Shoulder.L': 'arms', 'Shoulder.R': 'arms',
                  'Elbow.L': 'hands', 'Elbow.R': 'hands', 'Hand.L': 'hands', 'Hand.R': 'hands',
                  'Hips': 'legs', 'Thigh.L': 'legs', 'Thigh.R': 'legs', 'Knee.L': 'feet', 'Knee.R': 'feet'}
# helmets, crowns and circlets are the helm slot; hoods, cowls and masks belong to the body armour (head piece)
NAME_RULES = [(r'^(Helm|HelmRim|HelmCrest|Horn|NoseGuard|Coif|Visor|Slit|Gorget|Crest|Wing|Circlet|Crown|BoneCrown)', 'helm'),
              (r'^(Belt|Buckle|Pouch)', 'belt')]
# pieces that may be left off: while the piece under them renders, they cast no shadow (a bare head must not
# carry the shadow of a helm that isn't there; under a worn helm the difference is hidden)
UNLIT_BY = {'head': ('helm',)}
OFF_PIVOTS = ('Shield', 'Off', 'Orb', 'Skull', 'Quiver')
# each animation's frames are read from the .blend (grim.render_sprite and rebuild.py store them): attacks differ in
# length by pose (7 to 10 frames), so the frames after them move too
DEPTH_RANGE = (38.0, 42.0)     # metres from the camera (it sits 40 m from the figure's middle)
PORTRAIT_DEPTH_RANGE = (29.0, 31.0)   # the portrait camera sits 30 m away
DEPTH_SCALE = 1               # depth renders at this many times the size (1: one sample at each pixel's centre is enough)
HIDE = 'pc_hide'               # face attribute: 1 = this face is hidden from the camera in the piece being drawn
# the detail pass's piece map (an outfit's *_id.png): red = PIECE_IDS.index(piece) * 20 + 20, 0 = nothing
PIECE_IDS = ('head', 'helm', 'torso', 'arms', 'hands', 'legs', 'feet', 'belt', 'main', 'off')


def piece_of(ob):
    if ob.get('piece'):            # cloth skinned to the rig (grim.skin_hanging_cloth) says which piece it is
        return ob['piece']
    for rx, piece in NAME_RULES:
        if re.match(rx, ob.name):
            return piece
    p = ob.parent
    while p is not None:
        if p.name in PIECE_OF_PIVOT:
            return PIECE_OF_PIVOT[p.name]
        if p.name.startswith(OFF_PIVOTS):
            return 'off'
        if p.name != 'Facing' and p.parent is not None and p.parent.name in PIECE_OF_PIVOT:
            return 'main'        # a pivot of its own under a hand: the weapon's
        p = p.parent
    return None


def body_faces(body, owners=None):
    """{piece: set of face indices it shows}: its own faces plus one ring around them. owners: a list to fill with
    each face's own piece."""
    me = body.data
    names = {g.index: g.name for g in body.vertex_groups}
    dom = []
    for v in me.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        dom.append(PIECE_OF_PIVOT.get(names.get(best.group)) if best else None)
    owner = []
    for p in me.polygons:
        counts = {}
        for vi in p.vertices:
            counts[dom[vi]] = counts.get(dom[vi], 0) + 1
        owner.append(max(counts, key=counts.get))
    if owners is not None:
        owners[:] = owner
    faces = {}
    for piece in sorted(set(o for o in owner if o)):
        owned = set()
        for p, o in zip(me.polygons, owner):
            if o == piece:
                owned.update(p.vertices)
        faces[piece] = {p.index for p in me.polygons if owned.intersection(p.vertices)}
    return faces


def camera_mask(nt, surface_socket, out_socket):
    """Between a shader and the output: transparent to camera rays where the face attribute says hidden."""
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = HIDE
    path = nt.nodes.new('ShaderNodeLightPath')
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(attr.outputs['Fac'], mul.inputs[0])
    nt.links.new(path.outputs['Is Camera Ray'], mul.inputs[1])
    nt.links.new(mul.outputs[0], mix.inputs['Fac'])
    nt.links.new(surface_socket, mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out_socket)


def mask_material(mat):
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    link = next(l for l in nt.links if l.to_socket == out.inputs['Surface'])
    src = link.from_socket
    nt.links.remove(link)
    camera_mask(nt, src, out.inputs['Surface'])


def depth_material(depth_range=DEPTH_RANGE):
    mat = bpy.data.materials.new('_Depth')
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    cam = nt.nodes.new('ShaderNodeCameraData')
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = depth_range
    em = nt.nodes.new('ShaderNodeEmission')
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(cam.outputs['View Z Depth'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], em.inputs['Color'])
    camera_mask(nt, em.outputs['Emission'], out.inputs['Surface'])
    return mat


BODY_PIECES = ('head', 'helm', 'torso', 'arms', 'hands', 'legs', 'feet', 'belt')
PORTRAIT_PIECES = ('head', 'helm', 'torso', 'arms', 'hands', 'main', 'off')
PORTRAIT_SIZE = 256          # the game shows portraits at up to 128 px: twice that, for the detail pass and HiDPI
PORTRAIT_ANGLE = -22.0       # as art/blender/portraits.py
PORTRAIT_ELEV = 6.0


HELD_PIVOTS = ('Axe', 'Mace', 'Bow', 'Javelin', 'Blade', 'Staff', 'Wand', 'Rod', 'Scepter', 'Katar.L', 'Katar.R',
               'Off', 'Orb', 'Skull', 'Shield')


def inflate_worn(amount=0.014):
    """Portraits only (the sprites are never changed): everything worn over the body (clothes and armour, not the
    head's hair or eyes, not what is held) is pushed out along its normals by `amount`, so skin that sits right at
    or just through it (a shoulder in a sleeve, an elbow in mail) stays under it in a close-up. Run after a
    skin's look is applied, so its own pieces count. Returns the number of things inflated."""
    def held(o):
        while o is not None:
            if o.name in HELD_PIVOTS:
                return True
            o = o.parent
        return False

    n = 0
    for o in bpy.data.objects:
        if (o.type != 'MESH' or o.name == 'Body' or o.hide_render or held(o)
                or o.name.startswith(('Eye', 'Brow', 'Mouth', 'Hair', 'Beard', 'Braid'))):
            continue
        m = o.modifiers.new('PortraitInflate', 'DISPLACE')
        m.direction, m.mid_level, m.strength = 'NORMAL', 0.0, amount
        n += 1
    return n


def portrait_camera(sc, facing, idle_start, angle):
    """Head and shoulders, framed on the neck the way art/blender/portraits.py framed the old portraits (feet
    on the floor at z = 0, so every .blend of a pose is framed the same)."""
    from mathutils import Vector
    sc.frame_set(idle_start)
    facing.rotation_euler = Euler((0, 0, math.radians(angle)))
    bpy.context.view_layer.update()
    neck = bpy.data.objects['Neck'].matrix_world.translation.copy()
    h = max(0.5, neck.z)
    old = sc.camera
    cam = bpy.data.objects.new('PortraitCamera', bpy.data.cameras.new('PortraitCamera'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 0.52 * h
    el = math.radians(PORTRAIT_ELEV)
    cam.location = Vector((neck.x, neck.y, neck.z + 0.09 * h)) + Vector((0, -math.cos(el), math.sin(el))) * 30
    cam.rotation_euler = Euler((math.radians(90 - PORTRAIT_ELEV), 0, 0))
    cam.data.clip_end = 100
    sc.camera = cam
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    sc.render.resolution_x = sc.render.resolution_y = PORTRAIT_SIZE


def frame_meta(sc):
    """Cell size and where the feet land, read back from the camera render_sprite set up."""
    cam = sc.camera
    cell = sc.render.resolution_x
    px = cell / cam.data.ortho_scale
    el = math.radians(G.ELEVATION)
    target_z = cam.location.z - math.sin(el) * 40
    return cell, [cell / 2, round(target_z * math.cos(el) * px + cell / 2)]


def render_blend(path, dest, jobs, anims, facings, camp, samples, threads, full_as=None, skin=None, portrait=False,
                 outfits=None, hd=4):
    """jobs: {piece: look} to render from this .blend into dest/<piece>_<look>/."""
    if outfits is not None:     # whole figures for the detail pass: {name: pieces hidden}, into dest/<name>/
        outfits = {n: h for n, h in outfits.items() if not piece_done(os.path.join(dest, n))}
        if not outfits:
            log(f'  {os.path.basename(dest)}: outfits from {os.path.basename(path)} already done')
            return
        jobs = {}
    left = {p: l for p, l in jobs.items() if not piece_done(os.path.join(dest, f'{p}_{l}'))}
    if not left and not full_as and not outfits:
        log(f'  {os.path.basename(dest)}: {", ".join(f"{p}_{l}" for p, l in jobs.items())} already done')
        return
    jobs = left
    if portrait:   # the portrait copy of the .blend (art/blender/portrait_blends.py), if there is one
        alt = os.path.join(os.path.dirname(path), 'portrait', os.path.basename(path))
        if os.path.exists(alt):
            path = alt
    bpy.ops.wm.open_mainfile(filepath=path)
    if skin:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'looks'))
        import kit as K
        K.apply(skin, os.path.basename(path)[:-len('.blend')])
    if FACES:   # a brow, sockets, nose, mouth and chin carved into the head (art/blender/faces.py), before grit
        import faces as F
        log(f'  face: {F.apply()} vertices carved')
    if GRIT:    # the D2 grit on every material (art/blender/grit.py): after the skin, before the camera masks
        import grit
        log(f'  grit ({GRIT}) on {grit.apply(GRIT)} materials')
    sc = bpy.context.scene
    if GPU:
        sc.cycles.device = 'GPU'
    if threads:
        sc.render.threads_mode, sc.render.threads = 'FIXED', threads
    sc.render.use_persistent_data = True        # the scene is synced once, not for every frame
    if samples:
        sc.cycles.samples = samples
    for o in bpy.data.objects:                  # off-hand .blends keep the body as a holdout: not here
        if o.type in ('MESH', 'META', 'CURVE'):
            o.is_holdout = False
    angles = dict(G.FACING_DEG)
    if camp:                                    # as heroes.py / reaver.py --camp: front, idle, the camp's scale
        cell, px, frac = 112, 42, 0.86
        el = math.radians(G.ELEVATION)
        anchor_y = round(cell * frac)
        old = sc.camera
        G.camera(cell, cell, (0, 0, (anchor_y - cell / 2) / (math.cos(el) * px)), px)
        bpy.data.objects.remove(old, do_unlink=True)
        angles['front'] = -10.0
    if 'grimfall_anims' not in sc:
        raise SystemExit(f'{path} has no animation ranges: rebuild it (art/blender/rebuild.py)')
    frames_of = {k: tuple(v) for k, v in json.loads(sc['grimfall_anims']).items()}
    facing = bpy.data.objects['Facing']
    if portrait:
        angles['portrait'] = PORTRAIT_ANGLE
        at = frames_of.get('portrait', frames_of['idle'])[0]
        portrait_camera(sc, facing, at, PORTRAIT_ANGLE)
        frames_of = {'idle': (at, at)}
        log(f'  inflated {inflate_worn()} worn things')
    cell, anchor = frame_meta(sc)
    if portrait:
        anchor = [cell / 2, cell]
    body = bpy.data.objects['Body']
    others = [o for o in bpy.data.objects if o.type in ('MESH', 'META', 'CURVE') and not o.hide_render and o is not body]
    pieces = {}
    for o in others:
        p = piece_of(o)
        if p:
            pieces.setdefault(p, []).append(o)
    owners = []
    faces = body_faces(body, owners)
    for p in faces:
        pieces.setdefault(p, [])
    obs_all = [o for obs in pieces.values() for o in obs]
    me = body.data
    hide = me.attributes.new(HIDE, 'FLOAT', 'FACE')
    for slot in body.material_slots:
        if slot.material and slot.material.use_nodes:
            mask_material(slot.material)
    color = dict(samples=sc.cycles.samples, denoise=sc.cycles.use_denoising, view=sc.view_settings.view_transform,
                 filt=sc.render.filter_size)
    dmat = depth_material(PORTRAIT_DEPTH_RANGE if portrait else DEPTH_RANGE)

    def show_body(face_set):
        hide.data.foreach_set('value', [0.0 if i in face_set else 1.0 for i in range(len(me.polygons))])
        me.update()

    def shoot(folder, depth):
        os.makedirs(folder, exist_ok=True)
        for f_name in facings:
            facing.rotation_euler = Euler((0, 0, math.radians(angles[f_name])))
            for anim in anims:
                s, e = frames_of[anim]
                for f in range(s, e + 1):
                    out = os.path.join(folder, f'{f_name}_{anim}_{f - s:02d}{"_d" if depth else ""}.png')
                    if keep_frames(folder) and whole_png(out):     # written by a stopped run in this look: keep it
                        continue
                    sc.frame_set(f)
                    sc.render.filepath = out
                    bpy.ops.render.render(write_still=True)

    def id_pass(folder, hidden):
        mats = {}
        for i, pc in enumerate(PIECE_IDS):
            m = bpy.data.materials.new(f'_id_{pc}')
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            em = nt.nodes.new('ShaderNodeEmission')
            em.inputs['Color'].default_value = ((i * 20 + 20) / 255, 0, 0, 1)
            outn = nt.nodes.new('ShaderNodeOutputMaterial')
            nt.links.new(em.outputs[0], outn.inputs['Surface'])
            mats[pc] = m
        saved = {o.name: [sl.material for sl in o.material_slots] for o in obs_all + [body]}
        saved_idx = [p.material_index for p in me.polygons]
        for o in obs_all:
            pc = piece_of(o)
            for sl in o.material_slots:
                sl.material = mats.get(pc)
        body_slots = list(PIECE_IDS)
        me.materials.clear()
        for pc in body_slots:
            me.materials.append(mats[pc])
        me.polygons.foreach_set('material_index', [body_slots.index(o) if o in body_slots else 0 for o in owners])
        sc.cycles.samples, sc.cycles.use_denoising = 1, False
        sc.render.filter_size = 0.01
        sc.view_settings.view_transform = 'Raw'
        vl = bpy.context.view_layer
        for f_name in facings:
            facing.rotation_euler = Euler((0, 0, math.radians(angles[f_name])))
            for anim in anims:
                s, e = frames_of[anim]
                for f in range(s, e + 1):
                    out = os.path.join(folder, f'{f_name}_{anim}_{f - s:02d}_id.png')
                    if keep_frames(folder) and whole_png(out):
                        continue
                    sc.frame_set(f)
                    sc.render.filepath = out
                    bpy.ops.render.render(write_still=True)
        me.materials.clear()
        for m in saved[body.name]:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', saved_idx)
        for o in obs_all:
            for sl, m in zip(o.material_slots, saved[o.name]):
                sl.material = m
        for m in mats.values():
            bpy.data.materials.remove(m)

    def set_mode(depth):
        vl = bpy.context.view_layer
        if depth:
            vl.material_override = dmat
            # depth is sampled at the pixel's centre, not averaged over it: an average of a near and a far
            # surface is a depth nothing is at, and loses the test against the piece in between
            sc.cycles.samples, sc.cycles.use_denoising = 1, False
            sc.render.filter_size = 0.01
            sc.view_settings.view_transform = 'Raw'
            sc.render.image_settings.color_depth = '16'
        else:
            vl.material_override = None
            sc.cycles.samples, sc.cycles.use_denoising = color['samples'], color['denoise']
            sc.render.filter_size = color['filt']
            sc.view_settings.view_transform = color['view']
            sc.render.image_settings.color_depth = '8'

    os.makedirs(dest, exist_ok=True)
    meta = {'cell': cell, 'anchor': anchor, 'facings': list(facings),
            'anims': {a: frames_of[a][1] - frames_of[a][0] + 1 for a in anims}}
    known = os.path.join(dest, 'meta.json')
    if os.path.exists(known):
        # a run limited to some animations or facings (--anims, --facings) keeps the others listed
        old = json.load(open(known))
        if old.get('cell') == cell:
            fs = set(old.get('facings', [])) | set(meta['facings'])
            meta['facings'] = [f for f in ('ur', 'dl', 'front', 'portrait') if f in fs] + sorted(
                fs - {'ur', 'dl', 'front', 'portrait'})
            an = {**old.get('anims', {}), **meta['anims']}
            meta['anims'] = {a: an[a] for a in ('idle', 'attack', 'hit', 'death') if a in an} | {
                a: n for a, n in an.items() if a not in ('idle', 'attack', 'hit', 'death')}
    with open(known, 'w') as fh:
        json.dump(meta, fh, indent=1)
    if outfits:
        # the whole figure as worn (nothing masked), `hd` times the game's size, for the detail pass to paint; the
        # painted frames are cut back into the pieces (tools/skins/gen/detail_pieces.py)
        sc.render.resolution_percentage = 100 * hd
        set_mode(False)
        show_body(set(range(len(me.polygons))))
        for name, hidden in outfits.items():
            for o in obs_all:
                o.visible_camera = True
                o.hide_render = piece_of(o) in hidden
            shoot(os.path.join(dest, name), False)
            # at the game's size, which piece each pixel shows (flat colours, sampled at the pixel's centre)
            sc.render.resolution_percentage = 100
            id_pass(os.path.join(dest, name), hidden)
            sc.render.resolution_percentage = 100 * hd
            set_mode(False)
            with open(os.path.join(dest, name, '.done'), 'w') as fh:
                fh.write(os.path.basename(path) + '\n')
            log(f'  {os.path.basename(dest)}/{name} (whole, x{hd}) <- {os.path.basename(path)}')
        sc.render.resolution_percentage = 100
    if full_as:
        for o in obs_all:
            o.visible_camera, o.hide_render = True, False
        show_body(set(range(len(me.polygons))))
        set_mode(False)
        shoot(os.path.join(dest, f'_full_{full_as}'), False)
    for piece, look in jobs.items():
        if piece not in pieces:
            log(f'  {os.path.basename(path)} has no {piece} piece: skipped')
            continue
        obs = pieces[piece]
        show_body(faces.get(piece, set()))
        unlit = {o for q in UNLIT_BY.get(piece, ()) for o in pieces.get(q, ())}
        for depth in (False, True):
            set_mode(depth)
            for o in obs_all:
                o.visible_camera = o in obs
                # depth: objects outside the piece are left out entirely (no shadows to draw)
                o.hide_render = (depth and o not in obs) or o in unlit
            shoot(os.path.join(dest, f'{piece}_{look}'), depth)
        for o in obs_all:
            o.hide_render = False
        with open(os.path.join(dest, f'{piece}_{look}', '.done'), 'w') as fh:
            fh.write(os.path.basename(path) + '\n')
        log(f'  {os.path.basename(dest)}/{piece}_{look} <- {os.path.basename(path)}')


def main():
    plan = json.load(open(os.path.join(G.ROOT, 'art', 'pieces.json')))
    skin = opt('skin', [None])[0]
    cls = opt('class', [None])[0]
    if skin:
        cls = json.load(open(os.path.join(G.ROOT, 'data', 'skins.json'), encoding='utf-8'))[skin]['class']
    if cls not in plan:
        raise SystemExit(f'--class= one of {[k for k in plan if not k.startswith("_")]}')
    camp = '--camp' in args
    portrait = '--portrait' in args
    anims = ['idle'] if camp or portrait else opt('anims', ['idle', 'attack', 'hit', 'death'])
    facings = ['portrait'] if portrait else ['front'] if camp else opt('facings', ['ur', 'dl', 'front'])
    only = set(opt('only', []))
    samples = int(opt('samples', ['0'])[0])
    threads = int(opt('threads', ['0'])[0])
    for pose, spec in plan[cls]['poses'].items():
        if opt('pose', None) and pose not in opt('pose', None):
            continue
        posedir = f'{skin + "_" if skin else ""}{cls}_{pose}{"_camp" if camp else "_portrait" if portrait else ""}'
        dest = os.path.join(G.ROOT, 'art', 'renders', 'pieces', posedir)
        if '--outfits' in args:
            # every .blend of the pose whole, and each armour tier's also bare-headed: the outfits the detail pass
            # paints. outfits.json says which pieces each one shows, for cutting the paint back into them.
            hd = int(opt('hd', ['3' if portrait else '7'])[0])   # about 700-800 px a frame, what SDXL paints well
            odest = os.path.join(G.ROOT, 'art', 'renders', 'outfits', posedir)
            blends = list(dict.fromkeys(list(spec['tiers'].values()) + list(spec.get('main', {}).values())
                                        + list(spec.get('off', {}).values())))
            plan_out = {}
            for blend in blends:
                outfits = {blend: ()}
                if blend in spec['tiers'].values():
                    outfits[f'{blend}_bare'] = ('helm',)
                if only:
                    outfits = {n: h for n, h in outfits.items() if n in only}
                if not outfits:
                    continue
                for n, h in outfits.items():
                    plan_out[n] = {'blend': blend, 'hidden': list(h)}
                log(f'{posedir} outfits: {blend}')
                render_blend(os.path.join(G.ROOT, 'art', 'blender', f'{blend}.blend'), odest, {}, anims, facings, camp,
                             samples, threads, None, skin, portrait, outfits=outfits, hd=hd)
            os.makedirs(odest, exist_ok=True)
            known = os.path.join(odest, 'outfits.json')
            if os.path.exists(known):                  # outfits rendered by an earlier run (--only) stay listed
                plan_out = {**json.load(open(known))['outfits'], **plan_out}
            with open(known, 'w') as fh:
                json.dump({'hd': hd, 'pose': posedir, 'outfits': plan_out}, fh, indent=1)
            continue
        work = {}                                  # blend -> {piece: look}
        for tier, blend in spec['tiers'].items():
            for piece in BODY_PIECES:
                work.setdefault(blend, {})[piece] = tier
        for weapon, blend in spec.get('main', {}).items():
            work.setdefault(blend, {})['main'] = weapon
        for item, blend in spec.get('off', {}).items():
            work.setdefault(blend, {})['off'] = item
        for blend, jobs in work.items():
            jobs = {p: l for p, l in jobs.items() if (not only or f'{p}_{l}' in only) and (not portrait or p in PORTRAIT_PIECES)}
            if not jobs:
                continue
            full_as = next((t for t, b in spec['tiers'].items() if b == blend), None) if '--full' in args else None
            log(f'{os.path.basename(dest)}: {blend}')
            render_blend(os.path.join(G.ROOT, 'art', 'blender', f'{blend}.blend'), dest, jobs, anims, facings, camp, samples, threads, full_as, skin, portrait)
    log(f'DONE {skin or cls}{" camp" if camp else " portrait" if portrait else ""}')


main()
