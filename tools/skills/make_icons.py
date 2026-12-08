"""Placeholder skill icons: packages/client/src/skills/<class>_<skill>.png, 64 × 64, for every class's skills.

Each icon's colour says what it deals in (fire orange, cold blue, lightning yellow, poison green, holy gold,
bleed and blood red, shields and armour steel, curses violet) and its mark says how it works (a slash for
"every few hits", a ring for "every few seconds", a burst for "at the start of the fight", a shield for
"on a block", chevrons for "on a dodge", a heart for "when wounded", a star for "on a crit", an eye for a
curse, a plain disc for a passive). They are placeholders and a guide for re-rendering: `npm run
skills:sheet -- --set=<class>` packs a class's icons for an image generator (this script also writes
art/skill-sheet/<class>/prompt.txt to go with it), `skills:import -- --set=<class>` brings the paintings back.

    python3 tools/skills/make_icons.py
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
OUT = os.path.join(ROOT, 'packages', 'client', 'src', 'skills')
S = 64
SS = 4  # drawn at 4× and scaled down

COLORS = {
    'fire': (200, 90, 30), 'cold': (70, 130, 200), 'lightning': (210, 190, 70), 'poison': (90, 160, 60),
    'holy': (215, 175, 80), 'physical': (150, 140, 125), 'bleed': (160, 30, 35), 'defense': (120, 125, 135),
    'curse': (120, 70, 160), 'speed': (190, 160, 110), 'life': (180, 50, 60), 'barrier': (90, 140, 220),
}

STAT_ELEMENT = [
    ('fire', 'fire'), ('burn', 'fire'), ('cold', 'cold'), ('lightning', 'lightning'), ('poison', 'poison'),
    ('holy', 'holy'), ('bleed', 'bleed'), ('lifeSteal', 'bleed'), ('thorns', 'defense'), ('armor', 'defense'),
    ('block', 'defense'), ('Resist', 'defense'), ('maxHp', 'life'), ('dodge', 'speed'), ('attackSpeed', 'speed'),
    ('distance', 'speed'), ('crit', 'physical'), ('elemental', 'fire'), ('damage', 'physical'),
]


def element(skill):
    t = skill.get('trigger')
    if t:
        e = t['effect']
        if e['do'] == 'damage':
            return e['type'] if e['type'] != 'physical' or not e.get('drain') else 'bleed'
        if e['do'] == 'applyStatus':
            return {'bleed': 'bleed', 'burn': 'fire', 'poison': 'poison', 'chill': 'cold', 'stun': 'physical'}[e['status']]
        if e['do'] == 'curse':
            return 'curse'
        if e['do'] == 'barrier':
            return 'barrier'
        if e['do'] in ('heal', 'cleanse'):
            return 'life'
        if e['do'] == 'buff':
            return 'speed' if e['stat'] in ('attackSpeed', 'dodgeChance') else 'fire' if e['stat'] == 'elementalBonus' else 'physical'
        return 'defense'
    keys = list(skill.get('statsPerRank', {}))
    for frag, el in STAT_ELEMENT:
        if any(frag in k for k in keys):
            return el
    return 'physical'


def mark(skill):
    t = skill.get('trigger')
    if not t:
        return 'passive'
    if t['effect']['do'] == 'curse':
        return 'curse'
    return {'hit': 'hit', 'every': 'timer', 'fightStart': 'start', 'block': 'block', 'dodge': 'dodge', 'belowHp': 'wounded',
            'crit': 'crit', 'statusStacks': 'passive'}.get(t['when']['on'], 'passive')


def draw_icon(skill, path):
    base = COLORS[element(skill)]
    W = S * SS
    img = Image.new('RGB', (W, W), (12, 10, 9))
    d = ImageDraw.Draw(img)
    # a dark ground lit from the upper left in the skill's colour
    for r in range(W, 0, -8):
        k = r / W
        c = tuple(int(10 + v * 0.55 * (1 - k) ** 1.4) for v in base)
        d.ellipse((W * 0.32 - r, W * 0.30 - r, W * 0.32 + r, W * 0.30 + r), fill=c)
    hi = tuple(min(255, int(v * 1.35 + 40)) for v in base)
    lo = tuple(int(v * 0.6) for v in base)
    c, w = W / 2, W / 2
    m = mark(skill)
    lw = int(W * 0.06)
    if m == 'passive':
        d.ellipse((c - w * 0.42, c - w * 0.42, c + w * 0.42, c + w * 0.42), outline=hi, width=lw)
        d.ellipse((c - w * 0.18, c - w * 0.18, c + w * 0.18, c + w * 0.18), fill=hi)
    elif m == 'hit':
        for k in (-0.22, 0, 0.22):
            d.line((c - w * 0.5 + k * w, c + w * 0.5, c + w * 0.5 + k * w, c - w * 0.5), fill=hi, width=lw)
    elif m == 'timer':
        d.arc((c - w * 0.5, c - w * 0.5, c + w * 0.5, c + w * 0.5), 200, 520, fill=hi, width=lw)
        d.line((c, c, c, c - w * 0.36), fill=hi, width=lw)
        d.line((c, c, c + w * 0.26, c + w * 0.1), fill=hi, width=lw)
    elif m == 'start':
        for i in range(8):
            a = i * math.pi / 4
            d.line((c + math.cos(a) * w * 0.15, c + math.sin(a) * w * 0.15, c + math.cos(a) * w * 0.55, c + math.sin(a) * w * 0.55), fill=hi, width=lw)
    elif m == 'block':
        d.polygon([(c - w * 0.42, c - w * 0.45), (c + w * 0.42, c - w * 0.45), (c + w * 0.38, c + w * 0.05), (c, c + w * 0.55), (c - w * 0.38, c + w * 0.05)], outline=hi, width=lw)
    elif m == 'dodge':
        for k in (-0.25, 0.15):
            d.line((c + k * w, c - w * 0.45, c + (k + 0.3) * w, c, c + k * w, c + w * 0.45), fill=hi, width=lw, joint='curve')
    elif m == 'wounded':
        r = w * 0.24
        d.ellipse((c - r * 2, c - r * 1.6, c, c + r * 0.4), fill=hi)
        d.ellipse((c, c - r * 1.6, c + r * 2, c + r * 0.4), fill=hi)
        d.polygon([(c - r * 1.95, c - r * 0.4), (c + r * 1.95, c - r * 0.4), (c, c + r * 2.1)], fill=hi)
    elif m == 'crit':
        pts = []
        for i in range(8):
            a = i * math.pi / 4 - math.pi / 2
            rr = w * (0.55 if i % 2 == 0 else 0.18)
            pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        d.polygon(pts, fill=hi)
    elif m == 'curse':
        d.ellipse((c - w * 0.5, c - w * 0.26, c + w * 0.5, c + w * 0.26), outline=hi, width=lw)
        d.ellipse((c - w * 0.15, c - w * 0.15, c + w * 0.15, c + w * 0.15), fill=hi)
    # a worn bevel: light top-left edge, dark bottom-right
    d.line((0, 0, W, 0), fill=hi, width=SS * 2)
    d.line((0, 0, 0, W), fill=hi, width=SS * 2)
    d.line((0, W - 1, W, W - 1), fill=lo, width=SS * 2)
    d.line((W - 1, 0, W - 1, W), fill=lo, width=SS * 2)
    img = img.filter(ImageFilter.GaussianBlur(SS * 0.6)).resize((S, S), Image.LANCZOS)
    img.save(path)


LOOK = {
    'reaver': 'a brutal barbarian berserker: blood, axes, war cries, iron and thorns',
    'huntress': 'a wilderness huntress: bows and javelins, venom, traps and the hunt',
    'pyromancer': 'an elemental sorcerer: fire, frost and lightning magic',
    'gravecaller': 'a dark necromancer without minions: bone magic, curses and plague',
    'templar': 'a holy crusader: radiant holy light, shields and auras',
    'shadowblade': 'an assassin: katars, shadows, poison and mechanical traps',
}


def prompt(data):
    """The image-generator prompt for one class's sheet: every row is a tree, every icon is named and described."""
    cls = data['classId']
    lines = [
        f"Re-render this sheet of 30 skill icons for the {cls.capitalize()}, {LOOK[cls]}, as Diablo 2-style skill icons, keeping the exact layout: "
        "every icon stays a square in the same position and at the same size, and the gaps between them stay empty. Do not add, remove, merge or move any icon.",
        '',
        "Style: hand-painted dark-fantasy skill icons like Diablo 2 (1999): one bold, readable image per square that fills the whole square, "
        "painted with gritty texture and deep shadows, lit from the upper left, with a thin worn bevel at the edges. Keep each icon's main colour "
        "from the reference (fire orange, frost blue, lightning yellow, poison green, holy gold, blood red, steel grey, curse violet). "
        "No text, letters, numbers or symbols like clocks or rings: paint what the skill does instead.",
        '',
    ]
    for r, tree in enumerate(data['trees']):
        skills = [s for s in data['skills'] if s['tree'] == tree['id']]
        items = '; '.join(f"{s['name']} ({s['description'].rstrip('.').lower()})" for s in skills)
        lines.append(f"Row {r + 1}, the {tree['name']} tree ({tree['theme'].lower()}), left to right: {items}.")
        lines.append('')
    lines.append("Background: one flat, solid magenta (#FF00FF) everywhere around the icons, and no magenta or pink inside them. "
                 "No frames, no labels, no shadows on the background. Output the same 3:2 aspect ratio as the reference.")
    return '\n'.join(lines) + '\n'


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in sorted(os.listdir(os.path.join(ROOT, 'data', 'skills'))):
        data = json.load(open(os.path.join(ROOT, 'data', 'skills', f)))
        d = os.path.join(ROOT, 'art', 'skill-sheet', data['classId'])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'prompt.txt'), 'w') as fh:
            fh.write(prompt(data))
    n = 0
    for f in sorted(os.listdir(os.path.join(ROOT, 'data', 'skills'))):
        data = json.load(open(os.path.join(ROOT, 'data', 'skills', f)))
        for skill in data['skills']:
            draw_icon(skill, os.path.join(OUT, f"{data['classId']}_{skill['id']}.png"))
            n += 1
    print(f'{n} skill icons in {OUT}')


if __name__ == '__main__':
    main()
