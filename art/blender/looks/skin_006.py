"""
skin_006, the Frostmarch Reaver (data/skins.json): a raider of the frozen north in grey leather and frost-rimed
steel, white wolf fur at the shoulders, pale horns tipped with ice.
  light:  a white wolf-fur mantle over a grey leather kilt
  medium: grey studded leather trimmed with white fur and a frosted iron helm with curled horns
  heavy:  frost-rimed steel plate, a white fur cloak over the shoulders and a horned helm with icicle-like spikes
  weapon: faint ice-blue runes glowing along the axe blade
"""
import kit as K

FROST = '#e8ecef'
GREY = '#6b7680'
STEEL = '#c9d1d6'
ICE = '#6fb7e0'


def apply(fig):
    M = {}
    M['fur'] = K.material('Frost wolf fur', '#d8dcdf', rough=0.95, grit=0.6, bump=0.9, scale=120)
    M['leather'] = K.material('Grey leather', '#555d64', rough=0.7, grit=0.45, bump=0.35)
    M['studded'] = K.studs(K.material('Grey studded leather', '#555d64', rough=0.7, grit=0.45, bump=0.35), STEEL, density=30, size=0.22)
    M['cloth'] = K.material('Grey wool', '#4a5259', rough=0.9, grit=0.45, bump=0.3, scale=70)
    M['iron'] = K.patches(K.material('Frosted iron', '#7a848d', rough=0.45, metal=0.8, grit=0.4, bump=0.25, scale=30),
                          FROST, scale=34, amount=0.3, rough=0.85, metal=0.1)
    M['plate'] = K.patches(K.material('Frost-rimed plate', '#a4afb8', rough=0.5, metal=0.75, grit=0.4, bump=0.2, scale=20),
                           '#f2f7fa', scale=34, amount=0.36, rough=0.95, metal=0.0)
    M['mail'] = K.material('Frosted mail', '#8a949c', rough=0.55, metal=0.75, grit=0.7, bump=1.0, scale=260)
    M['horn'] = K.tip(K.material('Pale horn', '#d9d1c1', rough=0.45, grit=0.35, bump=0.2, scale=40), '#a9d6f2', start=0.6)
    M['ice'] = K.material('Ice', '#d6ecf8', rough=0.12, grit=0.2, bump=0.1, scale=20, emit=K.rgb(ICE), emit_strength=0.5)
    M['blade'] = K.material('Frost steel', '#9aa6b0', rough=0.3, metal=0.85, grit=0.35, bump=0.15, scale=30)
    M['rune'] = K.material('Frost rune', ICE, rough=0.3, emit=K.rgb(ICE), emit_strength=3.0)
    M['glare'] = K.material('Frost glare', ICE, rough=0.3, emit=K.rgb(ICE), emit_strength=6.0)
    M['wood'] = K.material('Grey ash wood', '#4c4844', rough=0.8, grit=0.45, bump=0.4, scale=40)
    M['beard'] = K.material('Frost-grey beard', '#b9b6ae', rough=0.8, grit=0.4, bump=0.5, scale=150)

    if fig.has('Beard'):
        fig.dress('Beard', M['beard'])

    # the weapon first (everything hanging on the weapon's pivot), so the general swaps don't reach it
    for pivot in ('Axe', 'Mace', 'Off'):
        for ob in [o for o in fig.objects if o.parent and o.parent.name == pivot and o.type == 'MESH']:
            mats = {s.material.name for s in ob.material_slots if s.material}
            if mats & {'Wood'} and not ob.name.startswith('Off'):
                fig.dress([ob], M['wood'])
            elif mats & {'Wood'}:                      # a shield's face: grey-painted boards
                fig.dress([ob], M['cloth'])
            elif mats & {'Leather', 'Strap', 'Crimson coat'}:
                fig.dress([ob], M['leather'])
            elif mats & {'Old gold', 'Brass'}:
                fig.dress([ob], M['iron'])
            elif ob.name.startswith(('AxeHead', 'Blade', 'Bit', 'OffAxeHead', 'OffBlade')):
                fig.dress([ob], M['blade'])
            else:
                fig.dress([ob], M['iron'])
    # faint ice-blue runes along the axe blades, both faces
    for name in ('AxeHead', 'Bit.1', 'Bit.-1', 'OffAxeHead'):
        if fig.has(name):
            fig.runes(name, M['rune'])

    if fig.tier == 'light':
        fig.dress('Mantle', M['fur'])
        fig.dress('Kilt', M['leather'])
        fig.dress('Boot*', M['fur'])
        fig.dress('Horn*', M['horn'])
    elif fig.tier == 'medium':
        fig.dress('Hauberk', M['studded'])
        fig.dress('Sleeve*', M['leather'])
        fig.dress('MailSkirt', M['leather'])
        fig.dress('Mantle', M['fur'])
        fig.dress('Pauldron*', M['studded'])
        fig.dress('Coif', M['mail'])
        fig.dress('Helm*', M['iron'])
        if not fig.has('Horn.1'):  # curled horns from the light helm, moved onto the narrower medium helm
            for ob in fig.dress(fig.borrow('reaver_light', ['Horn.1', 'Horn.-1']), M['horn']):
                ob.location.z += 0.03                  # the medium helm sits a little higher
    elif fig.tier == 'heavy':
        fig.swap('Steel plate', M['plate'])
        fig.dress('Cape', M['fur'])                # a white fur cloak over the shoulders
        fig.dress('Tabard', M['cloth'])
        fig.dress('Horn*', M['horn'])
        fig.dress('HelmCrest', M['iron'])
        fig.dress('Slit*', M['glare'])              # the eyes behind the visor burn ice blue
        if fig.has('Helm') and not fig.has('Icicle.0'):
            # icicle spikes around the crown of the great helm, leaning out
            for i, (x, y, lean) in enumerate(((-0.09, -0.05, -18), (-0.045, 0.02, -8), (0.0, -0.06, 0), (0.045, 0.02, 8), (0.09, -0.05, 18),
                                              (-0.06, 0.08, -12), (0.06, 0.08, 12))):
                fig.add(f'Icicle.{i}', K.G.cone(0.02, 0.0, 0.13 - 0.02 * (i % 2), segs=6), M['ice'], 'Neck',
                        (x, y, 1.96 - 0.01 * abs(x) * 10), rot=(0, lean, 0), smooth=False, piece='helm')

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
    fig.swap('Wood', M['horn'])                    # what wood is left on the body is horn (the heavy helm's)
