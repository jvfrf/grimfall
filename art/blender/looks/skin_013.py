"""
skin_013, the Bloodmoon Stalker (data/skins.json): a hunter of men in crimson leathers and black fur, red war
paint across the eyes, black hair.
  light:  crimson leathers, black hair
  medium: a dark red hooded leather with a black fur collar
  heavy:  black scale mail edged in crimson with a bone-winged helm
  weapon: a bow carved from pale bone, strung with black sinew
"""
import kit as K

CRIMSON = '#6e1010'
BLACK = '#1a1414'
BONE = '#d9d0bd'
BLOOD = '#b01c1c'


def apply(fig):
    M = {}
    M['leather'] = K.material('Crimson leather', CRIMSON, rough=0.65, grit=0.45, bump=0.35)
    M['hood'] = K.material('Dark red hood', '#4a0c0c', rough=0.85, grit=0.45, bump=0.3, scale=70)
    M['fur'] = K.material('Black fur', '#141010', rough=0.95, grit=0.5, bump=0.9, scale=120)
    M['scales'] = K.material('Black scale', '#151313', rough=0.45, metal=0.7, grit=0.5, bump=0.8, scale=200)
    M['steel'] = K.patches(K.material('Black steel', '#1b1818', rough=0.45, metal=0.75, grit=0.45, bump=0.2, scale=25),
                           BLOOD, scale=5, amount=0.18, rough=0.6, metal=0.3)
    M['crimson_edge'] = K.material('Crimson enamel', BLOOD, rough=0.4, metal=0.3, grit=0.35, bump=0.15, scale=25)
    M['bone'] = K.material('Pale bone', BONE, rough=0.55, grit=0.4, bump=0.3, scale=40)
    M['strap'] = K.material('Black strap', BLACK, rough=0.7, grit=0.4, bump=0.3)
    M['hair'] = K.material('Black hair', '#141212', rough=0.6, grit=0.3, bump=0.5, scale=150)
    M['sinew'] = K.material('Black sinew', '#0e0c0c', rough=0.6)
    M['iron'] = K.material('Dark iron', '#2a2626', rough=0.5, metal=0.75, grit=0.4, bump=0.25, scale=30)

    fig.dress_held(M['bone'], M['iron'], M['strap'], accent=M['crimson_edge'], string=M['sinew'])
    fig.dress('BowStave', M['bone'])
    fig.dress('BowString', M['sinew'])
    fig.dress('Fletch*', M['fur'])

    fig.swap('Red hair', M['hair'])
    fig.swap('Hair', M['hair'])

    # red war paint across the eyes
    body = fig.objects['Body']
    skin = [s.material for s in body.material_slots][0].copy()
    skin.name = 'Bloodmoon skin'
    K.body_paint(skin, body, [((0.0, -0.10, 1.755), (0.085, 0.06, 0.017)),
                              ((0.065, -0.09, 1.73), (0.012, 0.05, 0.03)), ((-0.065, -0.09, 1.73), (0.012, 0.05, 0.03))], BLOOD)
    fig.dress([body], skin)

    if fig.tier == 'light':
        fig.dress('Chest', M['leather'])
        fig.dress('Skirt', M['leather'])
        fig.dress('Mantle', M['fur'])
    elif fig.tier == 'medium':
        fig.swap('Forest cloth', M['hood'])
        fig.dress('Cowl', M['fur'])                         # the black fur collar
        fig.dress('Chest', M['leather'])
        fig.dress('Skirt', M['leather'])
        fig.swap('Brass', M['iron'])
    elif fig.tier == 'heavy':
        fig.swap('Chain mail', M['scales'])
        fig.dress('Scales*', M['scales'])
        fig.swap('Steel plate', M['steel'])
        fig.dress('Pauldron*', M['crimson_edge'])
        fig.dress('Helm*', M['steel'])
        fig.dress('Wing*', M['bone'])
        fig.swap('Forest cloth', M['hood'])
        fig.swap('Brass', M['iron'])

    fig.swap('Leather', M['strap'])
    fig.swap('Fur', M['fur'])
    fig.swap('Strap', M['strap'])
    fig.swap('Iron', M['iron'])
    fig.swap('Crimson coat', M['fur'])
