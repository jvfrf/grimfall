"""
skin_009, the Plaguebearer (data/skins.json): rotting green-brown robes, rusted iron fittings, bandaged hands, a
sickly yellow-green glow with drifting spores.
  light:  stained green-brown rags
  medium: a mouldy green hood with rusted iron ribs
  heavy:  rusted iron-and-bone armour hung with rotted cloth and a horned crown of rusted iron
  weapon: a rust-pitted wand and a mossy skull glowing yellow-green
"""
import kit as K
import _grave

ROT = '#4a4a2a'
MUD = '#6b5a2e'
SICK = '#9fbf3a'
DIRT = '#3a2f22'


def apply(fig):
    rust = K.patches(K.material('Rusted iron', '#5a3a22', rough=0.8, metal=0.5, grit=0.6, bump=0.6, scale=40), '#8a4a1e', scale=10, amount=0.4, rough=0.95)
    M = {
        'robe': K.patches(K.material('Rotting robe', ROT, rough=0.95, grit=0.55, bump=0.5, scale=60), MUD, scale=6, amount=0.4),
        'hood': K.patches(K.material('Mouldy hood', '#3f4a24', rough=0.95, grit=0.5, bump=0.5, scale=60), '#6d7a32', scale=12, amount=0.3),
        'rags': K.patches(K.material('Stained rags', MUD, rough=0.95, grit=0.6, bump=0.7, scale=60), DIRT, scale=7, amount=0.42),
        'bone': rust,                                           # ribs, hem, crown and wand shaft in rusted iron
        'dark_bone': K.material('Old yellowed bone', '#9c9070', rough=0.6, grit=0.5, bump=0.4, scale=40),
        'glow': K.material('Sickly glow', '#d8f070', rough=0.3, emit=K.rgb(SICK), emit_strength=6.0),
        'leather': K.material('Filthy leather', DIRT, rough=0.8, grit=0.5, bump=0.4),
        'cape': K.patches(K.material('Rotted cloth', '#3c3a22', rough=0.95, grit=0.6, bump=0.6, scale=60), DIRT, scale=7, amount=0.4),
        'hair': K.material('Lank hair', '#3a3626', rough=0.8, grit=0.4, bump=0.5, scale=150),
    }
    # the skull on the off hand: mossy bone; the heavy armour's skulls stay bone
    moss = K.patches(K.material('Mossy skull', '#a49a78', rough=0.7, grit=0.5, bump=0.4, scale=40), '#4f6a22', scale=14, amount=0.42)
    fig.dress('SkullCap', moss)
    fig.dress('SkullJaw', moss)
    fig.dress('SkullPauldron*', M['dark_bone'])
    fig.dress('Ribcage', M['dark_bone'])

    # bandaged hands
    body = fig.objects['Body']
    skin = [s.material for s in body.material_slots][0].copy()
    skin.name = 'Plaguebearer skin'
    marks = []
    for ob in fig.objects:
        if ob.type == 'EMPTY' and ob.name.startswith(('Hand', 'Wrist')):
            p = fig.rest_of(ob.name)
            marks.append(((p.x, p.y, p.z - 0.04), (0.06, 0.07, 0.075)))
    if marks:
        K.body_paint(skin, body, marks, '#b5a77e', rough=0.95)
    M['skin'] = skin
    _grave.dress(fig, M)

    # drifting spores: a few motes of sickly light hanging about him
    spore = K.material('Spore', SICK, rough=0.5, emit=K.rgb(SICK), emit_strength=5.0)
    for i, (x, y, z) in enumerate(((0.26, -0.12, 1.2), (-0.3, -0.05, 1.45), (0.18, 0.15, 0.85), (-0.22, -0.18, 0.7),
                                   (0.32, 0.05, 1.62), (-0.12, -0.24, 1.05))):
        fig.add(f'Spore.{i}', K.G.sphere(0.011 + 0.004 * (i % 2), segs=8, rings=5), spore, 'Spine', (x, y, z))
