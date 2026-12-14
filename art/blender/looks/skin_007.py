"""
skin_007, the Moonveil Huntress (data/skins.json): a night archer in midnight-blue leathers with silver filigree
and pale silver-white hair.
  light:  midnight-blue leathers, silver-white hair
  medium: a dark blue hooded leather with silver studs
  heavy:  blue-black scale mail with silver edges and a silver winged helm
  weapon: a silver longbow with a softly glowing pale-blue string
"""
import kit as K

NIGHT = '#1a2340'
SILVER = '#8d9ab0'
PALE = '#e0e6f0'
MOON = '#9fd4ff'


def apply(fig):
    M = {}
    M['leather'] = K.stripes(K.material('Midnight leather', NIGHT, rough=0.65, grit=0.4, bump=0.3), SILVER,
                             scale=30, width=0.96, twist=20)                          # thin silver filigree lines
    M['plain'] = K.material('Midnight leather (plain)', '#18203a', rough=0.65, grit=0.4, bump=0.3)
    M['hood'] = K.studs(K.material('Midnight hood', '#1c2648', rough=0.8, grit=0.4, bump=0.3, scale=70), PALE, density=34, size=0.1)
    M['studded'] = K.studs(K.material('Midnight studded leather', NIGHT, rough=0.65, grit=0.4, bump=0.3), PALE, density=30, size=0.12)
    M['scales'] = K.material('Blue-black scale', '#141a2c', rough=0.45, metal=0.75, grit=0.5, bump=0.8, scale=200)
    M['steel'] = K.material('Blue-black steel', '#1c2335', rough=0.4, metal=0.8, grit=0.4, bump=0.2, scale=25)
    M['silver'] = K.material('Silver', '#c4ccd8', rough=0.3, metal=0.9, grit=0.3, bump=0.15, scale=30)
    M['strap'] = K.material('Dark strap', '#1a1d26', rough=0.7, grit=0.4, bump=0.3)
    M['hair'] = K.material('Silver-white hair', PALE, rough=0.6, grit=0.25, bump=0.4, scale=150)
    M['fur'] = K.material('Grey fox fur', '#6c7282', rough=0.95, grit=0.5, bump=0.9, scale=120)
    M['string'] = K.material('Moonlit string', MOON, rough=0.3, emit=K.rgb(MOON), emit_strength=4.0)
    M['fletch'] = K.material('White fletching', PALE, rough=0.8, grit=0.3, bump=0.3, scale=90)

    fig.dress_held(M['silver'], M['silver'], M['strap'], accent=M['silver'], blade=M['silver'], string=M['string'])
    fig.dress('BowStave', M['silver'])
    fig.dress('BowString', M['string'])
    fig.dress('Fletch*', M['fletch'])

    fig.swap('Red hair', M['hair'])
    fig.swap('Hair', M['hair'])

    if fig.tier == 'light':
        fig.dress('Chest', M['leather'])
        fig.dress('Skirt', M['leather'])
        fig.dress('Mantle', M['fur'])
    elif fig.tier == 'medium':
        fig.swap('Forest cloth', M['hood'])
        fig.dress('Chest', M['studded'])
        fig.dress('Skirt', M['leather'])
        fig.dress('Cloak', M['plain'])
        fig.swap('Brass', M['silver'])
    elif fig.tier == 'heavy':
        fig.swap('Chain mail', M['scales'])
        fig.dress('Scales*', M['scales'])
        fig.swap('Steel plate', M['steel'])
        fig.dress('Wing*', M['silver'])
        fig.dress('Helm*', M['silver'])
        fig.dress('Pauldron*', M['silver'])                 # silver edges at the shoulders
        fig.swap('Forest cloth', M['plain'])
        fig.swap('Brass', M['silver'])

    fig.swap('Leather', M['plain'])
    fig.swap('Fur', M['fur'])
    fig.swap('Strap', M['strap'])
    fig.swap('Iron', M['silver'])
    fig.swap('Crimson coat', M['fletch'])
