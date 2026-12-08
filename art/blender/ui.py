"""
Grimfall's interface pieces, rendered with the same materials and light as the game art so the
windows, buttons and orbs look carved and worn rather than drawn.

blender --background --python art/blender/ui.py
Writes packages/client/src/ui/*.png (all reduced to the shared palette, art/palette.json):

  frame.png        iron window frame with a gold line and riveted corner plates (9-slice, 15 px border)
  frame_thin.png   thin iron frame for slots, tooltips and boxes (9-slice, 6 px border)
  plaque.png       raised stone button plaque in an iron rim (9-slice, 12 px border, filled)
  plaque_red.png   the same in blood-red stone, for the main action
  trim.png         riveted iron band with gold lines (tiles horizontally)
  orb_socket.png   iron ring that holds an orb
  orb_life.png, orb_soul.png, orb_empty.png   the orbs' liquid and their empty glass
  orb_veins.png, orb_murk.png   tiling currents that drift over the liquid (CSS blends and moves them)
  orb_surface_life.png, orb_surface_soul.png   the faint crest where the fill level cuts the liquid
  stone.png, stone_dark.png   tiling stone for window backgrounds and the control bar
  cell.png         one recessed stone cell of the backpack (tiles)

Everything is built in pixel units (1 px = 0.01 m) and seen straight from above.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grim as G  # noqa: E402
from grim import Euler, Vector, box, mesh_object, sphere, torus  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.path.join(G.ROOT, 'packages', 'client', 'src', 'ui')
PALETTE = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in json.load(open(os.path.join(G.ROOT, 'art', 'palette.json')))['colors'][1:]], dtype=np.float32)
BAYER = (np.array([0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], dtype=np.float32).reshape(4, 4) + 0.5) / 16 - 0.5
U = 0.01  # one pixel in metres


# ---------------------------------------------------------------- output

def quantize(rgba, dither=8.0, alpha_cut=0.5):
    """Maps an RGBA float image (0-1, rows top to bottom) to the shared palette, with D2's hard edges."""
    h, w, _ = rgba.shape
    rgb = rgba[..., :3] * 255
    a = rgba[..., 3]
    # soft edges become solid pixels darkened by their coverage, like the sprites
    rgb = rgb * np.clip(a * 1.05, 0, 1)[..., None]
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w] * dither
    rgb = np.clip(rgb + t[..., None], 0, 255)
    flat = rgb.reshape(-1, 3)
    out = np.empty_like(flat)
    weights = np.array([2, 4, 3], dtype=np.float32)
    for i in range(0, len(flat), 4096):
        chunk = flat[i:i + 4096]
        d = (((chunk[:, None, :] - PALETTE[None, :, :]) ** 2) * weights).sum(-1)
        out[i:i + 4096] = PALETTE[d.argmin(1)]
    out = out.reshape(h, w, 3)
    alpha = (a >= alpha_cut).astype(np.float32) * 255
    return np.dstack([out, alpha]).astype(np.uint8)


SPECKS = 0.012  # the share of pixels darkened as dirt specks (items turn them off)


def grime(rgba, seed, amount=0.35):
    """Darkens a render in soft blotches and specks so no surface reads as clean."""
    h, w, _ = rgba.shape
    size = max(h, w)
    n = periodic_noise(size, 6, seed) * 0.6 + periodic_noise(size, 24, seed + 1) * 0.4
    n = n[:h, :w]
    speck = (np.random.default_rng(seed + 2).random((h, w)) < SPECKS) * 0.3
    out = rgba.copy()
    out[..., :3] *= np.clip(1 - amount * n - speck, 0.3, 1)[..., None]
    return out


def posterize(rgba, levels=24, alpha_cut=0.5):
    """For the orbs: keeps their hue (the palette has no saturated purple) but still bands and dithers."""
    h, w, _ = rgba.shape
    rgb = rgba[..., :3] * np.clip(rgba[..., 3:] * 1.05, 0, 1)
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w][..., None]
    rgb = np.floor(np.clip(rgb * (levels - 1) + t + 0.5, 0, levels - 1)) / (levels - 1)
    return np.dstack([rgb * 255, (rgba[..., 3] >= alpha_cut) * 255]).astype(np.uint8)


def save(name, rgba8):
    os.makedirs(OUT, exist_ok=True)
    h, w, _ = rgba8.shape
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels = (np.flipud(rgba8).astype(np.float32) / 255).ravel()
    img.filepath_raw = os.path.join(OUT, name + '.png')
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    print('wrote', name, w, 'x', h)


def render(name, w, h, dither=8.0, alpha_cut=0.5, samples=64, palette=True, dirt=0.35, keep=False):
    """Renders the current scene from straight above, w x h px, and saves it palette-reduced."""
    sc = G.scene()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(w, h) * U
    cam.location = (w * U / 2, h * U / 2, 5)
    cam.rotation_euler = (0, 0, 0)
    sc.camera = cam
    G.render_settings(samples=samples, transparent=True)
    r = sc.render
    r.resolution_x, r.resolution_y = w, h
    r.resolution_percentage = 100
    r.filter_size = 1.0
    path = os.path.join('/tmp' if os.name != 'nt' else os.environ.get('TEMP', '.'), f'grimfall_ui_{name}.png')
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    px = grime(np.flipud(px), sum(map(ord, name)), dirt)
    if keep:
        return px
    save(name, quantize(px, dither, alpha_cut) if palette else posterize(px, alpha_cut=alpha_cut))


def setup():
    G.reset()
    G.lights()
    # light from the upper left of the screen, as on the sprites, but seen from above
    key = bpy.data.objects['Key']
    key.rotation_euler = Euler((math.radians(35), math.radians(-25), 0))
    key.data.energy = 1.6
    fill = bpy.data.objects['Fill']
    fill.rotation_euler = Euler((math.radians(-20), math.radians(20), 0))
    fill.data.energy = 0.5
    bpy.data.objects['Rim'].data.energy = 0.0
    # seen from straight above, flat metal reflects the zenith: keep that sky dim so iron stays dark
    ramp = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == 'VALTORGB')
    ramp.color_ramp.elements[1].color = (0.07, 0.055, 0.045, 1)
    G.MAT['redstone'] = G.material_mix('Blood stone', (0.16, 0.04, 0.035), (0.10, 0.03, 0.03), patch_scale=2.0, rough=0.8, scale=12, vary=0.0)
    G.MAT['liquid_life'] = G.material('Life', (0.30, 0.012, 0.01), rough=0.2, grit=0.6, bump=0.3, scale=5, emit=(0.5, 0.02, 0.015), emit_strength=0.22)
    G.MAT['liquid_soul'] = G.material('Soul', (0.10, 0.03, 0.30), rough=0.2, grit=0.6, bump=0.3, scale=5, emit=(0.18, 0.05, 0.55), emit_strength=0.22)
    G.MAT['smoke_glass'] = G.material('Smoked glass', (0.03, 0.025, 0.025), rough=0.2, grit=0.3, bump=0.1, scale=6)


def slab(x0, y0, x1, y1, h, mat, z0=0.0, bevel=2.0, H=None, name='Slab'):
    """A box covering pixels x0..x1, y0..y1 (y from the top of an image H px tall), h px high."""
    w, d = (x1 - x0) * U, (y1 - y0) * U
    cx, cy = (x0 + x1) / 2 * U, (H - (y0 + y1) / 2) * U
    return mesh_object(f'{name}.{len(bpy.data.objects)}', box((w, d, h * U)), mat, loc=(cx, cy, (z0 + h / 2) * U), smooth=False, bevel=bevel * U)


def rivet(x, y, r, mat='iron', H=None, z0=0.0):
    return mesh_object(f'Rivet.{len(bpy.data.objects)}', sphere(r * U, (1, 1, 0.7), segs=12, rings=8), mat, loc=(x * U, (H - y) * U, z0 * U), smooth=True)


def ring_frame(W, H, band, height, mat, inset_line=None, corner=None, rivet_r=0.0):
    """Four bars making a frame; an optional gold line inside it and plates with rivets at the corners."""
    slab(0, 0, W, band, height, mat, H=H)
    slab(0, H - band, W, H, height, mat, H=H)
    slab(0, band, band, H - band, height, mat, H=H)
    slab(W - band, band, W, H - band, height, mat, H=H)
    if inset_line:
        lw, off = inset_line
        for (x0, y0, x1, y1) in ((off, off, W - off, off + lw), (off, H - off - lw, W - off, H - off), (off, off, off + lw, H - off), (W - off - lw, off, W - off, H - off)):
            slab(x0, y0, x1, y1, height + 1, 'gold', H=H, bevel=0.5)
    if corner:
        for cx, cy in ((corner / 2, corner / 2), (W - corner / 2, corner / 2), (corner / 2, H - corner / 2), (W - corner / 2, H - corner / 2)):
            slab(cx - corner / 2, cy - corner / 2, cx + corner / 2, cy + corner / 2, height + 4, 'iron', H=H, bevel=3)
            if rivet_r:
                rivet(cx, cy, rivet_r, 'brass', H=H, z0=height + 4)
    elif rivet_r:
        for cx, cy in ((band / 2, band / 2), (W - band / 2, band / 2), (band / 2, H - band / 2), (W - band / 2, H - band / 2)):
            rivet(cx, cy, rivet_r, 'brass', H=H, z0=height)


# ---------------------------------------------------------------- the pieces

def frame():
    setup()
    W = H = 96
    ring_frame(W, H, 9, 6, 'blackiron', inset_line=(1, 8), corner=15, rivet_r=3.2)
    for (x0, y0, x1, y1) in ((0, 0, W, 2), (0, H - 2, W, H), (0, 0, 2, H), (W - 2, 0, W, H)):
        slab(x0, y0, x1, y1, 7, 'iron', H=H, bevel=0.6)
    render('frame', W, H, dither=6)


def frame_thin():
    setup()
    W = H = 64
    ring_frame(W, H, 6, 4, 'blackiron', rivet_r=2.2)
    render('frame_thin', W, H, dither=6)


def plaque(name, stone):
    setup()
    W, H = 96, 40
    slab(3, 3, W - 3, H - 3, 6, stone, H=H, bevel=4)
    ring_frame(W, H, 4, 8, 'iron', rivet_r=1.8)
    render(name, W, H, dither=6)


def trim():
    setup()
    W, H = 128, 20
    slab(-20, 3, W + 20, H - 3, 6, 'blackiron', H=H, bevel=2)
    for y0 in (1, H - 3):
        slab(-20, y0, W + 20, y0 + 2, 7, 'gold', H=H, bevel=0.5)
    for x in (32, 96):
        rivet(x, H / 2, 3.5, 'iron', H=H, z0=6)
    render('trim', W, H, dither=6)


def soft_save(name, rgb, alpha, levels=6):
    """Saves a texture whose alpha matters (for blending): colour and alpha banded and dithered."""
    h, w = alpha.shape
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w]
    a = np.floor(np.clip(alpha * (levels - 1) + t + 0.5, 0, levels - 1)) / (levels - 1)
    save(name, np.dstack([np.broadcast_to(np.array(rgb, dtype=np.float32) * 255, (h, w, 3)), a * 255]).astype(np.uint8))


def currents():
    """
    Two tiling textures that drift over the orb's liquid in CSS: thin bright veins (blended as screen)
    and dark murk (multiply). They move slowly in different directions, so the liquid seems to churn.
    """
    size = 128
    n = periodic_noise(size, 2, 21) * 0.6 + periodic_noise(size, 4, 22) * 0.3 + periodic_noise(size, 8, 23) * 0.1
    veins = np.clip(1 - np.abs(n - 0.5) * 2, 0, 1) ** 3  # ridges of the noise: broad, soft streaks
    soft_save('orb_veins', (1, 1, 1), veins * 0.8)
    m = periodic_noise(size, 2, 31) * 0.7 + periodic_noise(size, 4, 32) * 0.3
    soft_save('orb_murk', (0, 0, 0), np.clip((0.55 - m) * 1.6, 0, 1) * 0.6)


def surfaces():
    """The liquid's surface where the level cuts it: a faint lighter crest in the liquid's own colour."""
    W, H = 112, 6
    for name, rgb in (('orb_surface_life', (1.0, 0.45, 0.38)), ('orb_surface_soul', (0.75, 0.6, 1.0))):
        alpha = np.zeros((H, W), dtype=np.float32)
        for x in range(W):
            crest = 2 + 0.9 * math.sin(2 * math.pi * x / 56) + 0.4 * math.sin(2 * math.pi * x / 28 + 1)
            for y in range(H):
                d = y - crest
                alpha[y, x] = 0.85 if abs(d) < 0.7 else (max(0.0, 0.45 - 0.15 * d) if d > 0 else 0.0)
        soft_save(name, rgb, alpha, levels=4)


def orbs():
    for name, mat in (('orb_life', 'liquid_life'), ('orb_soul', 'liquid_soul'), ('orb_empty', 'smoke_glass')):
        setup()
        mesh_object('Orb', sphere(56 * U, segs=48, rings=24), mat, loc=(56 * U, 56 * U, 0), smooth=True)
        render(name, 112, 112, dither=6, samples=96, palette=False, dirt=0.15 if mat != 'smoke_glass' else 0.2)
    currents()
    surfaces()
    setup()
    W = H = 132
    mesh_object('Socket', torus(60 * U, 8 * U, segs=48, ring_segs=12), 'blackiron', loc=(66 * U, 66 * U, 0))
    mesh_object('SocketLine', torus(52.5 * U, 1.6 * U, segs=48, ring_segs=6), 'gold', loc=(66 * U, 66 * U, 4 * U))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        rivet(66 + math.cos(a) * 60, 66 - math.sin(a) * 60, 5, 'brass', H=H, z0=6)
    render('orb_socket', W, H, dither=6)


# ---------------------------------------------------------------- tiling stone (no Blender needed)

def periodic_noise(size, cells, seed):
    """Smooth value noise that tiles: random values on a cells x cells lattice, wrapped, cosine-blended."""
    rng = np.random.default_rng(seed)
    lattice = rng.random((cells, cells), dtype=np.float32)
    coords = np.arange(size, dtype=np.float32) * cells / size
    i0 = np.floor(coords).astype(int)
    f = coords - i0
    f = (1 - np.cos(f * math.pi)) / 2
    i1 = (i0 + 1) % cells
    a = lattice[i0][:, i0]
    b = lattice[i0][:, i1]
    c = lattice[i1][:, i0]
    d = lattice[i1][:, i1]
    fx = f[None, :]
    fy = f[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def stone_texture(size, base, light, seed, cracks=6):
    n = (periodic_noise(size, 4, seed) * 0.45 + periodic_noise(size, 16, seed + 1) * 0.3 + periodic_noise(size, 64, seed + 2) * 0.25)
    grain = np.random.default_rng(seed + 3).random((size, size), dtype=np.float32)
    n = np.clip(n * 0.85 + grain * 0.15, 0, 1)
    base, light = np.array(base, dtype=np.float32), np.array(light, dtype=np.float32)
    rgb = base[None, None, :] + (light - base)[None, None, :] * n[..., None]
    # a few hairline cracks, wrapped so the tile still tiles
    rng = np.random.default_rng(seed + 4)
    for _ in range(cracks):
        x, y = rng.uniform(0, size, 2)
        ang = rng.uniform(0, 2 * math.pi)
        for _ in range(int(rng.uniform(size * 0.15, size * 0.4))):
            ang += rng.normal(0, 0.35)
            x, y = (x + math.cos(ang)) % size, (y + math.sin(ang)) % size
            rgb[int(y), int(x)] *= 0.65
            rgb[int(y), int(x - 1) % size] *= 0.85
    return np.dstack([rgb / 255, np.ones((size, size), dtype=np.float32)])


def stones():
    save('stone', quantize(stone_texture(256, (18, 15, 12), (44, 36, 28), 7, cracks=3), dither=6))
    save('stone_dark', quantize(stone_texture(256, (10, 8, 7), (30, 24, 19), 11, cracks=1), dither=6))
    # one recessed backpack cell: darker stone, shadowed on the top and left, lit on the bottom and right
    c = stone_texture(160, (8, 7, 6), (26, 21, 17), 13, cracks=2)[:40, :40].copy()
    ramp = np.linspace(0, 1, 40, dtype=np.float32)
    shade = np.ones((40, 40), dtype=np.float32)
    shade *= np.clip(0.55 + ramp[None, :] * 0.6, 0, 1.15)
    shade *= np.clip(0.55 + ramp[:, None] * 0.6, 0, 1.15)
    c[..., :3] *= shade[..., None]
    c[0, :, :3] = c[:, 0, :3] = (0.02, 0.016, 0.014)
    c[-1, :, :3] = c[:, -1, :3] = (0.16, 0.13, 0.10)
    save('cell', quantize(c, dither=4))


if __name__ == '__main__':
    if '--orbs' in sys.argv:  # just the orbs: blender --background --python art/blender/ui.py -- --orbs
        orbs()
        sys.exit(0)
    stones()
    frame()
    frame_thin()
    plaque('plaque', 'stone')
    plaque('plaque_red', 'redstone')
    trim()
    orbs()
