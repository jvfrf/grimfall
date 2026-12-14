"""
skin_012, the Ashen Warlord (data/skins.json): a Hardcore legend. Charred black armour cracked with faintly
glowing ember seams, ash-grey paint over his skin, smoke-dark leathers.
  light:  soot-black furs with ember-burnt edges
  medium: charred black leather with glowing ember cracks
  heavy:  charred black plate with molten ember seams and a blackened horned helm
  weapon: the axe edge glowing a dull forge-orange
"""
import kit as K

CHAR = '#141414'
SMOKE = '#3a3530'
EMBER = '#c4561c'
GLOW = '#ff8a2a'


def apply(fig):
    M = {}
    M['fur'] = K.tip(K.material('Soot fur', '#1c1a19', rough=0.95, grit=0.55, bump=0.9, scale=120), EMBER, start=0.72, axis='Z', invert=True, glow=2.0)
    M['fur_top'] = K.material('Soot fur (top)', '#1c1a19', rough=0.95, grit=0.55, bump=0.9, scale=120)
    M['leather'] = K.material('Smoke leather', SMOKE, rough=0.75, grit=0.5, bump=0.35)
    M['charred'] = K.cracks(K.material('Charred leather', '#1a1817', rough=0.85, grit=0.55, bump=0.5, scale=60), EMBER,
                            scale=4.5, width=0.018, strength=1.6)
    M['cloth'] = K.material('Ash cloth', '#2b2826', rough=0.9, grit=0.5, bump=0.3, scale=70)
    M['iron'] = K.material('Blackened iron', '#232120', rough=0.6, metal=0.7, grit=0.5, bump=0.3, scale=30)
    M['plate'] = K.cracks(K.material('Charred plate', '#1b1a1a', rough=0.55, metal=0.7, grit=0.5, bump=0.3, scale=25), EMBER,
                          scale=3.5, width=0.016, strength=2.2)
    M['mail'] = K.material('Sooted mail', '#2a2827', rough=0.6, metal=0.7, grit=0.7, bump=1.0, scale=260)
    M['horn'] = K.tip(K.material('Burnt horn', '#151312', rough=0.5, grit=0.35, bump=0.2, scale=40), EMBER, start=0.75)
    M['wood'] = K.material('Charred haft', '#1e1b19', rough=0.85, grit=0.5, bump=0.5, scale=40)
    M['blade'] = K.tip(K.material('Forge-hot iron', '#2a2624', rough=0.55, metal=0.75, grit=0.45, bump=0.25, scale=30),
                       '#e06a22', start=0.72, axis='Y', invert=True, glow=2.5)
    M['bit'] = K.tip(K.material('Forge-hot iron (great axe)', '#2a2624', rough=0.55, metal=0.75, grit=0.45, bump=0.25, scale=30),
                     '#e06a22', start=0.72, axis='Y', glow=2.5)
    M['beard'] = K.material('Ash-grey beard', '#4a4643', rough=0.85, grit=0.45, bump=0.5, scale=150)
    M['eyes'] = K.material('Ember eyes', GLOW, rough=0.3, emit=K.rgb(GLOW), emit_strength=5.0)

    # ash-grey paint over his skin: the whole hide dusted grey, with darker soot streaks
    skin = K.patches(K.material('Ash-painted skin', '#6f6b67', rough=0.85, grit=0.45, bump=0.3, scale=60),
                     '#3e3a38', scale=9, amount=0.35)
    fig.dress([fig.objects['Body']], skin)
    if fig.has('Beard'):
        fig.dress('Beard', M['beard'])

    # the weapon first (everything hanging on the weapon's pivot), so the general swaps don't reach it
    for ob in [o for o in fig.objects if o.parent and o.parent.name in ('Axe', 'Off') and o.type == 'MESH']:
        mats = {s.material.name for s in ob.material_slots if s.material}
        if ob.name == 'Bit.1':                          # the two bits are mirrored: each edge on its own side
            fig.dress([ob], M['bit'])
        elif ob.name.startswith('Bit'):
            fig.dress([ob], M['blade'])
        elif ob.name.startswith(('AxeHead', 'OffAxeHead')):
            fig.dress([ob], M['blade'])
        elif mats & {'Wood'} and ob.name.startswith('Off'):
            fig.dress([ob], M['charred'])               # a shield's face: burnt boards
        elif mats & {'Wood'}:
            fig.dress([ob], M['wood'])
        elif mats & {'Leather', 'Strap', 'Crimson coat'}:
            fig.dress([ob], M['leather'])
        else:
            fig.dress([ob], M['iron'])

    if fig.tier == 'light':
        fig.dress('Mantle', M['fur'])
        fig.dress('Kilt', M['fur'])
        fig.dress('Boot*', M['fur_top'])
        fig.dress('Horn*', M['horn'])
    elif fig.tier == 'medium':
        fig.dress('Hauberk', M['charred'])
        fig.dress('Sleeve*', M['charred'])
        fig.dress('MailSkirt', M['charred'])
        fig.dress('Mantle', M['fur'])
        fig.dress('Pauldron*', M['charred'])
        fig.dress('Coif', M['mail'])
    elif fig.tier == 'heavy':
        fig.swap('Steel plate', M['plate'])
        fig.dress('Cape', M['cloth'])
        fig.dress('Tabard', M['cloth'])
        fig.dress('Horn*', M['horn'])
        fig.dress('Slit*', M['eyes'])

    fig.swap('Leather', M['leather'])
    fig.swap('Strap', M['leather'])
    fig.swap('Fur', M['fur'])
    fig.swap('Cloth', M['cloth'])
    fig.swap('Royal cloth', M['cloth'])
    fig.swap('Iron', M['iron'])
    fig.swap('Black iron', M['iron'])
    fig.swap('Rusted iron', M['iron'])
    fig.swap('Old gold', M['iron'])
    fig.swap('Chain mail', M['mail'])
    fig.swap('Wood', M['horn'])
