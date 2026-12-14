"""
skin_002, the Emberveil Pyromancer (data/skins.json): charcoal-black robes with smouldering ember-orange trim, a hem
that glows like coals and a black lace veil.
  light:  charcoal robes with ember-orange trim
  medium: charcoal robes with a corset and a smouldering mantle
  heavy:  charcoal robes with blackened iron pauldrons, a high collar and a black iron crown
  weapon: the staff's crystal and the orb burning a deep orange
"""
import kit as K

CHARCOAL = '#1e1b1b'
EMBER = '#e0702a'
DEEP = '#8a2a12'
FLARE = '#ffb15a'


def apply(fig):
    M = {}
    M['robe'] = K.material('Charcoal robe', CHARCOAL, rough=0.9, grit=0.45, bump=0.3, scale=70)
    M['sleeve'] = K.tip(K.material('Charcoal sleeve', CHARCOAL, rough=0.9, grit=0.45, bump=0.3, scale=70), EMBER,
                        start=0.8, invert=True, glow=1.5)                          # ember-orange trim at the cuffs
    M['hem'] = K.cracks(K.material('Coal hem', '#2a1510', rough=0.9, grit=0.5, bump=0.6, scale=60), FLARE,
                        scale=22, width=0.06, strength=3.0)                         # glows like coals
    M['trim'] = K.material('Ember trim', EMBER, rough=0.5, emit=K.rgb(EMBER), emit_strength=1.5)
    M['mantle'] = K.cracks(K.material('Smouldering mantle', '#1a1514', rough=0.9, grit=0.55, bump=0.5, scale=60), EMBER,
                           scale=6, width=0.02, strength=2.0)
    M['leather'] = K.material('Black leather', '#191616', rough=0.6, grit=0.4, bump=0.3)
    M['iron'] = K.material('Blackened iron', '#232020', rough=0.5, metal=0.75, grit=0.45, bump=0.25, scale=30)
    M['fire'] = K.material('Deep orange fire', EMBER, rough=0.3, emit=K.rgb('#ff7a22'), emit_strength=8.0)
    M['lace'] = K.studs(K.material('Black lace', '#0e0c0c', rough=0.7), '#3a2c28', density=140, size=0.3, metal=0.0)
    M['hair'] = K.material('Black hair', '#171313', rough=0.6, grit=0.3, bump=0.5, scale=150)
    M['wood'] = K.material('Charred wood', '#231c18', rough=0.85, grit=0.5, bump=0.4, scale=40)

    fig.dress_held(M['wood'], M['iron'], M['leather'], accent=M['iron'], glow=M['fire'])
    fig.swap('Hair', M['hair'])
    # a black lace veil over the lower face, hung from the cheekbones
    fig.add('Veil', K.G.box((0.13, 0.004, 0.085), taper=(1.15, 1.0)), M['lace'], 'Neck', (0.0, -0.118, 1.665))

    fig.dress('Robe', M['robe'])
    fig.dress('Chest', M['robe'])
    fig.dress('Bell*', M['sleeve'])
    if fig.tier == 'light':
        fig.add('Hem', K.G.torus(0.2, 0.014, segs=24), M['hem'], 'Hips', (0.0, 0.0, 0.1)) if not fig.has('RobeHem') else None
    elif fig.tier == 'medium':
        fig.dress('Mantle', M['mantle'])
        fig.dress('Corset', M['leather'])
        fig.dress('Circlet*', M['iron'])
    elif fig.tier == 'heavy':
        fig.dress('Pauldron.*', M['iron'])
        fig.dress('PauldronTrim*', M['trim'])
        fig.dress('Collar', M['robe'])
        fig.dress('Cape', M['robe'])
        fig.dress('Bell*', M['sleeve'])
        fig.dress('Crown', M['iron'])
    fig.dress('RobeHem', M['hem'])

    fig.swap('Ember', M['fire'])
    fig.swap('Old gold', M['iron'])
    fig.swap('Crimson coat', M['robe'])
    fig.swap('Leather', M['leather'])
    fig.swap('Strap', M['leather'])
    fig.swap('Black iron', M['iron'])
