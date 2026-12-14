"""
skin_008, Azure Flame (data/skins.json): deep sapphire robes stitched with gold sigils, pale blond hair, blue-white fire.
  light:  sapphire robes
  medium: sapphire robes with a gold-stitched corset and mantle
  heavy:  sapphire robes with gold pauldrons, a high collar and a gold crown
  weapon: the staff's crystal and the orb burning with blue-white fire
"""
import kit as K

SAPPHIRE = '#1d2f6b'
GOLD = '#c9a447'
BLUE = '#6fb2ff'
WHITE = '#e8f4ff'


def apply(fig):
    M = {}
    M['robe'] = K.studs(K.material('Sapphire robe', SAPPHIRE, rough=0.75, grit=0.35, bump=0.25, scale=70), GOLD,
                        density=9, size=0.07, metal=0.8)                             # small gold sigils scattered over it
    M['plain'] = K.material('Sapphire cloth', '#1a2a60', rough=0.8, grit=0.35, bump=0.25, scale=70)
    M['stitched'] = K.stripes(K.material('Gold-stitched sapphire', '#18275a', rough=0.6, grit=0.35, bump=0.3), GOLD,
                              scale=26, width=0.85, twist=0)
    M['gold'] = K.material('Bright gold', GOLD, rough=0.3, metal=0.95, grit=0.3, bump=0.15, scale=30)
    M['fire'] = K.material('Blue-white fire', WHITE, rough=0.2, emit=K.rgb(BLUE), emit_strength=9.0)
    M['hair'] = K.material('Pale blond hair', '#e6d49a', rough=0.6, grit=0.3, bump=0.4, scale=150)
    M['leather'] = K.material('Navy leather', '#151c33', rough=0.6, grit=0.4, bump=0.3)
    M['wood'] = K.material('White ash', '#b9ad96', rough=0.6, grit=0.35, bump=0.3, scale=40)

    fig.dress_held(M['wood'], M['gold'], M['leather'], accent=M['gold'], glow=M['fire'])
    fig.swap('Hair', M['hair'])
    fig.dress('Robe', M['robe'])
    fig.dress('Chest', M['robe'])
    fig.dress('Bell*', M['plain'])
    if fig.tier == 'medium':
        fig.dress('Corset', M['stitched'])
        fig.dress('Mantle', M['stitched'])
    elif fig.tier == 'heavy':
        fig.dress('Collar', M['plain'])
        fig.dress('Cape', M['plain'])
    fig.swap('Ember', M['fire'])
    fig.swap('Old gold', M['gold'])
    fig.swap('Crimson coat', M['plain'])
    fig.swap('Leather', M['leather'])
    fig.swap('Strap', M['leather'])
    fig.swap('Black iron', M['gold'])
